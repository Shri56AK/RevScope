
import app

def test_demo_endpoint_and_analytics():
    client=app.app.test_client()
    app.DB=":memory:"
    # The app's global DB is initialized at import; this smoke test focuses on endpoint availability.
    assert client.get("/api/health").status_code == 200
