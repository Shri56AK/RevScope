
from flask import Flask, jsonify, request, send_from_directory, Response
import csv
import io
import os
import sqlite3
import math
from datetime import datetime

app = Flask(__name__)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB = os.environ.get("REVSCOPE_DB_PATH", os.path.join(BASE_DIR, "revscope.db"))

STAGES = ["New", "Contacted", "Qualified", "Meeting", "Proposal", "Negotiation", "Won", "Lost"]
STAGE_PROBABILITY = {
    "New": 0.10, "Contacted": 0.20, "Qualified": 0.30, "Meeting": 0.40,
    "Proposal": 0.60, "Negotiation": 0.80, "Won": 1.00, "Lost": 0.00,
}
DEFAULT_WEIGHTS = {
    "industry_fit": 25, "company_size": 15, "geography_fit": 10,
    "funding_fit": 10, "technology_fit": 10, "decision_maker": 15, "engagement": 15,
}
WEIGHT_LABELS = {
    "industry_fit": "Industry fit", "company_size": "Company size",
    "geography_fit": "Geography fit", "funding_fit": "Funding fit",
    "technology_fit": "Technology fit", "decision_maker": "Decision maker",
    "engagement": "Engagement",
}

def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    con = db()
    con.execute("""CREATE TABLE IF NOT EXISTS accounts(
        id INTEGER PRIMARY KEY AUTOINCREMENT, company TEXT NOT NULL, industry TEXT,
        employees INTEGER DEFAULT 0, geography TEXT, funding_stage TEXT,
        technology_fit INTEGER DEFAULT 0, decision_maker INTEGER DEFAULT 0,
        engagement INTEGER DEFAULT 0, deal_value REAL DEFAULT 0,
        stage TEXT DEFAULT 'New', created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
    con.execute("""CREATE TABLE IF NOT EXISTS activities(
        id INTEGER PRIMARY KEY AUTOINCREMENT, account_id INTEGER NOT NULL,
        action TEXT NOT NULL, note TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(account_id) REFERENCES accounts(id) ON DELETE CASCADE)""")
    con.execute("""CREATE TABLE IF NOT EXISTS settings(
        key TEXT PRIMARY KEY, value TEXT NOT NULL)""")
    for key, value in DEFAULT_WEIGHTS.items():
        con.execute("INSERT OR IGNORE INTO settings(key,value) VALUES (?,?)", (key, str(value)))
    con.commit()
    con.close()

def get_weights(con=None):
    own = con is None
    con = con or db()

    try:
        rows = con.execute("SELECT key,value FROM settings").fetchall()
    except sqlite3.OperationalError:
        if own:
            con.close()
        return DEFAULT_WEIGHTS.copy()

    result = DEFAULT_WEIGHTS.copy()

    for row in rows:
        try:
            result[row["key"]] = float(row["value"])
        except (ValueError, TypeError):
            pass

    if own:
        con.close()

    return result

def score_account(row, weights=None):
    weights = weights or get_weights()
    industry_base = 1 if row["industry"] in {"SaaS", "FinTech", "Healthcare", "Enterprise Tech"} else 0.4
    geography_base = 1 if row["geography"] in {"India", "US", "UK", "Singapore"} else 0.5
    funding_factor = {"Series C":1.0, "Series B":0.9, "Series A":0.7, "Seed":0.4}.get(row["funding_stage"], 0.2)
    parts = {
        "Industry fit": weights["industry_fit"] * industry_base,
        "Company size": min(max(row["employees"] or 0, 0) / 800, 1) * weights["company_size"],
        "Geography fit": geography_base * weights["geography_fit"],
        "Funding fit": funding_factor * weights["funding_fit"],
        "Technology fit": min(max(row["technology_fit"] or 0, 0), 100) / 100 * weights["technology_fit"],
        "Decision maker": weights["decision_maker"] if row["decision_maker"] else 0,
        "Engagement": min(max(row["engagement"] or 0, 0), 15) / 15 * weights["engagement"],
    }
    total_weight = sum(weights.values()) or 100
    total = round(min(sum(parts.values()) / total_weight * 100, 100), 1)
    return total, {k: round(v, 1) for k, v in parts.items()}

def priority_for(score):
    return "HIGH" if score >= 80 else "MEDIUM" if score >= 60 else "LOW"

def recommendation_for(row, score):
    stage = row["stage"]
    if stage == "Won":
        return "Begin onboarding and capture the account handoff."
    if stage == "Lost":
        return "Move to nurture and record the loss reason."
    if stage == "New":
        return "Research the account and identify the likely decision maker."
    if stage == "Contacted":
        return "Schedule a discovery conversation and validate the problem."
    if stage == "Qualified":
        return "Confirm pain, budget, timeline and buying process."
    if stage == "Meeting":
        return "Send a tailored follow-up and confirm the next meeting."
    if stage == "Proposal":
        return "Prioritize proposal follow-up and resolve objections."
    if stage == "Negotiation":
        return "Engage the decision maker and drive the commercial close."
    return "Review the account and define the next sales action."

def action_detail_for(row, score):
    stage = row["stage"]
    details = {
        "Won": "Confirm onboarding owner, capture the handoff and document expansion opportunities.",
        "Lost": "Record the loss reason, set a nurture date and preserve useful buying-context notes.",
        "New": "Research the account, identify the likely decision maker and start a targeted discovery sequence.",
        "Contacted": "Book discovery, validate the problem and confirm whether there is an active buying motion.",
        "Qualified": "Validate pain, budget, timeline, decision process and the next measurable milestone.",
        "Meeting": "Send a tailored recap, address open questions and secure the next meeting with the buying team.",
        "Proposal": "Follow up on the proposal, surface objections and confirm the commercial decision timeline.",
        "Negotiation": "Align with the decision maker, resolve commercial blockers and agree on a close plan.",
    }
    return details.get(stage, "Review the account and define the next sales action.")

def action_reason_for(row, score):
    deal = float(row["deal_value"] or 0)
    if row["stage"] == "Won":
        return f"Won opportunity worth ₹{deal:,.0f}; focus has shifted from conversion to handoff and expansion."
    if row["stage"] == "Lost":
        return "The opportunity is closed-lost, so the best next step is learning capture and controlled nurture."
    if score >= 80:
        return f"Strong ICP fit at {score:.1f}/100 with an active {row['stage']} opportunity worth ₹{deal:,.0f}."
    if score >= 60:
        return f"Moderate ICP fit at {score:.1f}/100; progress the opportunity while validating remaining fit signals."
    return f"Lower ICP fit at {score:.1f}/100; prioritize selectively and avoid over-investing before stronger intent appears."

def serialize(row, weights=None):
    score, breakdown = score_account(row, weights)
    return {
        **dict(row),
        "score": score,
        "priority": priority_for(score),
        "breakdown": breakdown,
        "weighted_value": round((row["deal_value"] or 0) * STAGE_PROBABILITY.get(row["stage"], 0), 2),
        "recommendation": recommendation_for(row, score),
        "action_detail": action_detail_for(row, score),
        "action_reason": action_reason_for(row, score),
    }

def add_activity(con, account_id, action, note=""):
    con.execute("INSERT INTO activities(account_id,action,note) VALUES (?,?,?)",
                (account_id, action, note))

def parse_bool(value):
    """Interpret common truthy/falsy representations consistently.

    Handles real JSON booleans, numbers, and string forms like "true"/"false"/
    "1"/"0"/"yes"/"no". Critically, this avoids Python's bool("false") == True
    pitfall that affects naive truthiness checks on string input.
    """
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y"}
    return False

def get_account(con, account_id):
    return con.execute("SELECT * FROM accounts WHERE id=?", (account_id,)).fetchone()

def parse_json_body():
    """Safely parse the request body as a JSON object.

    Returns (data, error_response). A missing/empty body is treated as {}
    (letting downstream validation produce a friendly, field-specific error).
    A body that parses but isn't a JSON object (e.g. an array or a bare
    string/number) returns a clean JSON 400 instead of crashing downstream
    code that assumes dict-like access.
    """
    data = request.get_json(silent=True)
    if data is None:
        return {}, None
    if not isinstance(data, dict):
        return None, (jsonify({"error": "request body must be a JSON object"}), 400)
    return data, None

@app.get("/")
def home():
    return send_from_directory("static", "index.html")

@app.get("/api/accounts")
def accounts():
    con = db()
    weights = get_weights(con)
    rows = con.execute("SELECT * FROM accounts ORDER BY deal_value DESC, id DESC").fetchall()
    con.close()
    return jsonify([serialize(r, weights) for r in rows])

@app.get("/api/accounts/<int:account_id>")
def account_detail(account_id):
    con = db()
    weights = get_weights(con)
    row = get_account(con, account_id)
    if row is None:
        con.close()
        return jsonify({"error":"account not found"}), 404
    data = serialize(row, weights)
    activities = con.execute(
        "SELECT id,action,note,created_at FROM activities WHERE account_id=? ORDER BY id DESC",
        (account_id,)
    ).fetchall()
    con.close()
    data["activities"] = [dict(x) for x in activities]
    return jsonify(data)

def parse_non_negative_number(data, key, default=0, maximum=None):
    raw = data.get(key, default)
    try:
        value = float(raw)
    except (TypeError, ValueError):
        raise ValueError(f"{key} must be a number")
    if not math.isfinite(value):
        raise ValueError(f"{key} must be finite")
    if value < 0:
        raise ValueError(f"{key} cannot be negative")
    if maximum is not None and value > maximum:
        raise ValueError(f"{key} must be between 0 and {maximum}")
    return value

def validate_account_payload(data, partial=False):
    if not partial or "company" in data:
        company = str(data.get("company", "")).strip()
        if not company:
            raise ValueError("company is required")
        if len(company) > 120:
            raise ValueError("company must be 120 characters or fewer")
    if "stage" in data and data["stage"] not in STAGES:
        raise ValueError("invalid stage")
    if not partial:
        parse_non_negative_number(data, "employees", 0)
        parse_non_negative_number(data, "technology_fit", 0, 100)
        parse_non_negative_number(data, "engagement", 0, 15)
        parse_non_negative_number(data, "deal_value", 0)
    else:
        if "engagement" in data: parse_non_negative_number(data, "engagement", 0, 15)
        if "deal_value" in data: parse_non_negative_number(data, "deal_value", 0)

@app.post("/api/accounts")
def create_account():
    data, err = parse_json_body()
    if err:
        return err
    try:
        validate_account_payload(data)
        employees = int(parse_non_negative_number(data, "employees", 0))
        technology_fit = int(parse_non_negative_number(data, "technology_fit", 0, 100))
        engagement = int(parse_non_negative_number(data, "engagement", 0, 15))
        deal_value = parse_non_negative_number(data, "deal_value", 0)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    stage = data.get("stage", "New")
    con = db()
    cur = con.execute("""INSERT INTO accounts
        (company,industry,employees,geography,funding_stage,technology_fit,
         decision_maker,engagement,deal_value,stage)
        VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (str(data["company"]).strip(), data.get("industry", ""),
         employees, data.get("geography", ""), data.get("funding_stage", ""), technology_fit,
         int(parse_bool(data.get("decision_maker"))), engagement, deal_value, stage))
    add_activity(con, cur.lastrowid, "Account created", "Added through RevScope.")
    con.commit()
    row = get_account(con, cur.lastrowid)
    result = serialize(row, get_weights(con))
    con.close()
    return jsonify(result), 201

@app.patch("/api/accounts/<int:account_id>")
def update_account(account_id):
    data, err = parse_json_body()
    if err:
        return err
    con = db()
    row = get_account(con, account_id)
    if row is None:
        con.close()
        return jsonify({"error":"account not found"}), 404
    allowed = {"stage","engagement","deal_value"}
    fields = {k:data[k] for k in data if k in allowed}
    try:
        validate_account_payload(fields, partial=True)
        if "engagement" in fields: fields["engagement"] = int(parse_non_negative_number(fields, "engagement", 0, 15))
        if "deal_value" in fields: fields["deal_value"] = parse_non_negative_number(fields, "deal_value", 0)
    except ValueError as exc:
        con.close()
        return jsonify({"error": str(exc)}), 400
    if "stage" in fields and fields["stage"] != row["stage"]:
        add_activity(con, account_id, f"Stage changed to {fields['stage']}",
                     f"Previous stage: {row['stage']}")
    if "engagement" in fields and int(fields["engagement"]) != row["engagement"]:
        add_activity(con, account_id, "Engagement updated", f"Engagement: {fields['engagement']}/15")
    if "deal_value" in fields and float(fields["deal_value"]) != row["deal_value"]:
        add_activity(con, account_id, "Deal value updated", f"Deal value: {fields['deal_value']}")
    if not fields:
        con.close()
        return jsonify({"error":"nothing to update"}), 400
    assignments=", ".join(f"{k}=?" for k in fields)
    con.execute(f"UPDATE accounts SET {assignments} WHERE id=?", list(fields.values())+[account_id])
    con.commit()
    row=get_account(con, account_id)
    result=serialize(row, get_weights(con))
    con.close()
    return jsonify(result)

@app.get("/api/accounts/<int:account_id>/activities")
def activities(account_id):
    con=db()
    if get_account(con, account_id) is None:
        con.close()
        return jsonify({"error":"account not found"}),404
    rows=con.execute("SELECT * FROM activities WHERE account_id=? ORDER BY id DESC",(account_id,)).fetchall()
    con.close()
    return jsonify([dict(x) for x in rows])

@app.post("/api/accounts/<int:account_id>/activities")
def create_activity(account_id):
    data, err = parse_json_body()
    if err:
        return err
    con=db()
    if get_account(con, account_id) is None:
        con.close()
        return jsonify({"error":"account not found"}),404
    action=str(data.get("action","Activity")).strip() or "Activity"
    note=str(data.get("note","")).strip()
    add_activity(con,account_id,action,note)
    con.commit()
    row=con.execute("SELECT * FROM activities WHERE account_id=? ORDER BY id DESC LIMIT 1",(account_id,)).fetchone()
    con.close()
    return jsonify(dict(row)),201

@app.get("/api/metrics")
def metrics():
    con=db()
    rows=con.execute("SELECT * FROM accounts").fetchall()
    weights=get_weights(con)
    con.close()
    total=len(rows)
    won=sum(1 for r in rows if r["stage"]=="Won")
    open_rows=[r for r in rows if r["stage"] not in {"Won","Lost"}]
    pipeline=sum(r["deal_value"] or 0 for r in open_rows)
    weighted=sum((r["deal_value"] or 0)*STAGE_PROBABILITY.get(r["stage"],0) for r in rows)
    deal_values=[r["deal_value"] or 0 for r in rows if r["deal_value"]]
    by_stage={s:{"count":0,"value":0,"weighted":0} for s in STAGES}
    for r in rows:
        d=by_stage[r["stage"]]
        d["count"]+=1
        d["value"]+=r["deal_value"] or 0
        d["weighted"]+=(r["deal_value"] or 0)*STAGE_PROBABILITY.get(r["stage"],0)
    avg=sum(deal_values)/len(deal_values) if deal_values else 0
    avg_score=sum(score_account(r,weights)[0] for r in rows)/total if total else 0
    return jsonify(accounts=total,open_accounts=len(open_rows),won=won,
                   win_rate=round(won/total*100,1) if total else 0,
                   pipeline=round(pipeline,2),weighted_pipeline=round(weighted,2),
                   avg_deal=round(avg,2),avg_score=round(avg_score,1),by_stage=by_stage)

@app.get("/api/analytics")
def analytics():
    con=db()
    rows=con.execute("SELECT * FROM accounts").fetchall()
    weights=get_weights(con)
    con.close()
    industry={}
    geography={}
    for r in rows:
        industry.setdefault(r["industry"] or "Unknown", {"count":0,"value":0,"weighted":0})
        industry[r["industry"] or "Unknown"]["count"]+=1
        industry[r["industry"] or "Unknown"]["value"]+=r["deal_value"] or 0
        industry[r["industry"] or "Unknown"]["weighted"]+=(r["deal_value"] or 0)*STAGE_PROBABILITY.get(r["stage"],0)
        geography.setdefault(r["geography"] or "Unknown", {"count":0,"value":0})
        geography[r["geography"] or "Unknown"]["count"]+=1
        geography[r["geography"] or "Unknown"]["value"]+=r["deal_value"] or 0
    return jsonify(
        industries=industry, geographies=geography,
        high_priority=sum(1 for r in rows if priority_for(score_account(r,weights)[0])=="HIGH"),
        medium_priority=sum(1 for r in rows if priority_for(score_account(r,weights)[0])=="MEDIUM"),
        low_priority=sum(1 for r in rows if priority_for(score_account(r,weights)[0])=="LOW"),
    )

@app.get("/api/forecast")
def forecast():
    con=db()
    rows=con.execute("SELECT * FROM accounts").fetchall()
    con.close()
    weighted_open=sum((r["deal_value"] or 0)*STAGE_PROBABILITY.get(r["stage"],0) for r in rows if r["stage"] not in {"Won","Lost"})
    open_total=sum(r["deal_value"] or 0 for r in rows if r["stage"] not in {"Won","Lost"})
    won=sum(r["deal_value"] or 0 for r in rows if r["stage"]=="Won")
    conservative=won + weighted_open*0.65
    expected=won + weighted_open
    optimistic=won + open_total
    return jsonify(
        conservative=round(conservative,2),
        expected=round(expected,2),
        optimistic=round(optimistic,2),
        methodology="Conservative = won + 65% of weighted open pipeline; Expected = won + weighted open pipeline; Optimistic = won + 100% of open pipeline.",
        assumptions={"conservative_multiplier":0.65,"expected_multiplier":1.0,"optimistic_multiplier":1.0}
    )

@app.get("/api/settings")
def settings():
    con=db()
    weights=get_weights(con)
    con.close()
    return jsonify(weights=weights)

@app.put("/api/settings")
def update_settings():
    payload, err = parse_json_body()
    if err:
        return err
    data = payload.get("weights", {})
    if not data:
        return jsonify({"error":"weights required"}),400
    con=db()
    current=get_weights(con)
    for key in DEFAULT_WEIGHTS:
        if key in data:
            value=float(data[key])
            if not math.isfinite(value):
                con.close()
                return jsonify({"error":"weights must be finite numbers"}),400
            if value<0:
                con.close()
                return jsonify({"error":"weights must be non-negative"}),400
            current[key]=value
            con.execute("INSERT OR REPLACE INTO settings(key,value) VALUES (?,?)",(key,str(value)))
    if sum(current.values()) <= 0:
        con.close()
        return jsonify({"error":"at least one weight must be positive"}),400
    con.commit()
    con.close()
    return jsonify(weights=current)

@app.post("/api/demo")
@app.post("/api/demo/reset")
def load_demo():
    demo=[
        ("Acme Technologies","SaaS",850,"India","Series B",92,1,14,800000,"Proposal"),
        ("Nova Systems","Enterprise Tech",1200,"US","Series C",88,1,13,650000,"Meeting"),
        ("FinEdge","FinTech",420,"Singapore","Series A",78,1,11,420000,"Qualified"),
        ("CloudPeak","SaaS",180,"UK","Seed",72,0,8,240000,"Contacted"),
        ("HealthGrid","Healthcare",620,"India","Series B",84,1,12,510000,"Negotiation"),
        ("BrightWorks","Retail",90,"India","Seed",45,0,4,120000,"New"),
    ]
    con=db()
    con.execute("DELETE FROM activities")
    con.execute("DELETE FROM accounts")
    for item in demo:
        cur=con.execute("""INSERT INTO accounts
        (company,industry,employees,geography,funding_stage,technology_fit,decision_maker,engagement,deal_value,stage)
        VALUES (?,?,?,?,?,?,?,?,?,?)""",item)
        add_activity(con,cur.lastrowid,"Demo account loaded","Synthetic portfolio data.")
    con.commit()
    con.close()
    return jsonify({"loaded":len(demo)})

@app.post("/api/import")
def import_csv():
    if "file" not in request.files:
        return jsonify({"error":"CSV file is required"}),400
    file=request.files["file"]
    con=None
    try:
        text=file.read().decode("utf-8-sig")
        reader=csv.DictReader(io.StringIO(text))
        required={"company"}
        if not required.issubset(set(reader.fieldnames or [])):
            return jsonify({"error":"CSV must include a company column"}),400
        con=db()
        count=0
        for line_no, r in enumerate(reader, start=2):
            if not str(r.get("company","")).strip():
                continue
            stage=r.get("stage","New") or "New"
            if stage not in STAGES:
                raise ValueError(f"Row {line_no}: invalid stage")
            payload={
                "company":r.get("company",""),
                "employees":r.get("employees") or 0,
                "technology_fit":r.get("technology_fit") or 0,
                "engagement":r.get("engagement") or 0,
                "deal_value":r.get("deal_value") or 0,
            }
            validate_account_payload(payload)
            cur=con.execute("""INSERT INTO accounts
                (company,industry,employees,geography,funding_stage,technology_fit,
                 decision_maker,engagement,deal_value,stage)
                VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (str(payload["company"]).strip(),r.get("industry",""),int(float(payload["employees"])),
                 r.get("geography",""),r.get("funding_stage",""),int(float(payload["technology_fit"])),
                 int(parse_bool(r.get("decision_maker", "0"))),
                 int(float(payload["engagement"])),float(payload["deal_value"]),stage))
            add_activity(con,cur.lastrowid,"CSV import","Imported through RevScope.")
            count+=1
        con.commit()
        return jsonify({"imported":count})
    except (UnicodeDecodeError, ValueError, TypeError) as exc:
        if con is not None:
            con.rollback()
        return jsonify({"error":f"Could not import CSV: {exc}"}),400
    finally:
        if con is not None:
            con.close()

@app.get("/api/export")
def export_csv():
    con=db()
    rows=con.execute("SELECT * FROM accounts ORDER BY id").fetchall()
    weights=get_weights(con)
    con.close()
    output=io.StringIO()
    fields=["company","industry","employees","geography","funding_stage","technology_fit",
            "decision_maker","engagement","deal_value","stage","score","priority","weighted_value"]
    writer=csv.DictWriter(output,fieldnames=fields)
    writer.writeheader()
    for r in rows:
        s=serialize(r,weights)
        writer.writerow({k:s.get(k,"") for k in fields})
    return Response(output.getvalue(),mimetype="text/csv",
                    headers={"Content-Disposition":"attachment; filename=revscope_accounts.csv"})

@app.get("/api/health")
def health():
    return jsonify(status="ok",service="RevScope")

init_db()

if __name__=="__main__":
    app.run(host="0.0.0.0", port=int(__import__("os").environ.get("PORT", 5000)), debug=__import__("os").environ.get("FLASK_DEBUG") == "1")
