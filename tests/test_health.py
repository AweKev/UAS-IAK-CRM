from app import create_app


def test_health_tanpa_token():
    app = create_app({"port": 5101})
    r = app.test_client().get("/v1/health")
    assert r.status_code == 200
    assert r.get_json()["sistem"] == "crm"
