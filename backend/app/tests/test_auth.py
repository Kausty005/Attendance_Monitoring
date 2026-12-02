from fastapi.testclient import TestClient


def test_login_success_and_protected_route(client: TestClient):
    # Protected route rejects unauthenticated requests
    unauth = client.get("/api/v1/classes")
    assert unauth.status_code == 401

    res = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@attendai.edu", "password": "Admin@12345"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["user"]["role"] == "admin"
    assert "access_token" in data

    authed = client.get(
        "/api/v1/classes",
        headers={"Authorization": f"Bearer {data['access_token']}"},
    )
    assert authed.status_code == 200


def test_login_invalid_password(client: TestClient):
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@attendai.edu", "password": "wrong-password"},
    )
    assert res.status_code == 401
