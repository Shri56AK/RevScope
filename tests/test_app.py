
import os
import tempfile
import app

def setup():
    fd, path = tempfile.mkstemp()
    os.close(fd)
    old = app.DB
    app.DB = path
    app.init_db()
    return path, old

def teardown(path, old):
    app.DB = old
    try: os.remove(path)
    except OSError: pass

def test_score_is_bounded():
    row={"industry":"SaaS","employees":800,"geography":"India","funding_stage":"Series B",
         "technology_fit":90,"decision_maker":1,"engagement":15}
    score, parts=app.score_account(row)
    assert 0 <= score <= 100
    assert parts["Industry fit"] == 25

def test_stage_probabilities():
    assert app.STAGE_PROBABILITY["Won"] == 1
    assert app.STAGE_PROBABILITY["Lost"] == 0
    assert all(0 <= x <= 1 for x in app.STAGE_PROBABILITY.values())

def test_priority_thresholds():
    assert app.priority_for(90)=="HIGH"
    assert app.priority_for(70)=="MEDIUM"
    assert app.priority_for(40)=="LOW"

def test_recommendations_cover_stages():
    for stage in app.STAGES:
        row={"stage":stage}
        text=app.recommendation_for(row,80)
        assert isinstance(text,str) and len(text)>10

def test_api_create_and_get():
    path,old=setup()
    try:
        client=app.app.test_client()
        response=client.post("/api/accounts",json={"company":"Test Co","industry":"SaaS","employees":500,
            "geography":"India","funding_stage":"Series B","technology_fit":80,"decision_maker":True,
            "engagement":10,"deal_value":500000,"stage":"Proposal"})
        assert response.status_code==201
        data=response.get_json()
        assert data["priority"]=="HIGH"
        got=client.get("/api/accounts")
        assert got.status_code==200
        assert len(got.get_json())==1
    finally:
        teardown(path,old)

def test_metrics_weighted_value():
    path,old=setup()
    try:
        client=app.app.test_client()
        client.post("/api/accounts",json={"company":"A","deal_value":100000,"stage":"Proposal"})
        client.post("/api/accounts",json={"company":"B","deal_value":200000,"stage":"Meeting"})
        m=client.get("/api/metrics").get_json()
        assert m["pipeline"]==300000
        assert m["weighted_pipeline"]==140000
    finally:
        teardown(path,old)

def test_stage_update_creates_activity():
    path,old=setup()
    try:
        client=app.app.test_client()
        r=client.post("/api/accounts",json={"company":"A","deal_value":100000})
        account_id=r.get_json()["id"]
        r=client.patch(f"/api/accounts/{account_id}",json={"stage":"Won"})
        assert r.status_code==200
        activities=client.get(f"/api/accounts/{account_id}/activities").get_json()
        assert any("Stage changed to Won" in x["action"] for x in activities)
    finally:
        teardown(path,old)

def test_forecast_endpoint():
    path,old=setup()
    try:
        client=app.app.test_client()
        client.post("/api/accounts",json={"company":"A","deal_value":100000,"stage":"Proposal"})
        f=client.get("/api/forecast").get_json()
        assert f["expected"]==60000
        assert f["optimistic"]==100000
        assert f["conservative"]==39000
        assert f["conservative"] <= f["expected"] <= f["optimistic"]
    finally:
        teardown(path,old)

def test_settings_update_changes_weight():
    path,old=setup()
    try:
        client=app.app.test_client()
        r=client.put("/api/settings",json={"weights":{"industry_fit":40}})
        assert r.status_code==200
        assert r.get_json()["weights"]["industry_fit"]==40
    finally:
        teardown(path,old)

def test_csv_export():
    path,old=setup()
    try:
        client=app.app.test_client()
        client.post("/api/accounts",json={"company":"CSV Co","deal_value":123})
        r=client.get("/api/export")
        assert r.status_code==200
        assert "company" in r.text
        assert "CSV Co" in r.text
    finally:
        teardown(path,old)

def test_health():
    client=app.app.test_client()
    assert client.get("/api/health").get_json()["status"]=="ok"


def test_account_validation_rejects_invalid_values():
    path,old=setup()
    try:
        client=app.app.test_client()
        assert client.post("/api/accounts",json={"company":"Bad","technology_fit":101}).status_code==400
        assert client.post("/api/accounts",json={"company":"Bad","deal_value":-1}).status_code==400
        assert client.post("/api/accounts",json={"company":"Bad","stage":"Unknown"}).status_code==400
    finally:
        teardown(path,old)

def test_demo_reset_restores_synthetic_dataset():
    path,old=setup()
    try:
        client=app.app.test_client()
        client.post("/api/accounts",json={"company":"Temporary"})
        r=client.post("/api/demo/reset")
        assert r.status_code==200
        assert r.get_json()["loaded"]==6
        assert len(client.get("/api/accounts").get_json())==6
    finally:
        teardown(path,old)
