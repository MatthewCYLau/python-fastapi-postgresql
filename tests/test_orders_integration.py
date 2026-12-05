import pytest
import requests

BASE_URL = "https://python-fastapi-postgresql-620656388728.europe-west1.run.app"
AUTH_URL = f"{BASE_URL}/api/v1/auth"
ORDERS_URL = f"{BASE_URL}/api/v1/orders"


@pytest.fixture
def authed_session():
    with requests.Session() as session:
        session.headers.update({"Accept": "application/json"})

        auth_response = session.post(
            AUTH_URL,
            data={
                "username": "1@example.com",
                "password": "password",
            },
            timeout=15,
        )
        auth_response.raise_for_status()

        payload = auth_response.json()
        access_token = payload.get("json", payload).get("access_token")
        assert access_token, f"Expected access_token in auth response: {payload}"

        session.headers["Authorization"] = f"Bearer {access_token}"
        yield session


@pytest.mark.integration
def test_auth_returns_access_token():
    with requests.Session() as session:
        response = session.post(
            AUTH_URL,
            data={
                "username": "1@example.com",
                "password": "password",
            },
            timeout=15,
        )
        response.raise_for_status()
        data = response.json()
        token = data.get("json", data).get("access_token")
        assert isinstance(token, str) and len(token) > 0


@pytest.mark.integration
def test_get_orders_with_bearer_token(authed_session):
    response = authed_session.get(ORDERS_URL, timeout=15)
    response.raise_for_status()

    orders = response.json()
    assert orders is not None


@pytest.mark.integration
def test_subsequent_requests_reuse_session_and_token(authed_session):
    first = authed_session.get(ORDERS_URL, timeout=15)
    second = authed_session.get(ORDERS_URL, timeout=15)

    first.raise_for_status()
    second.raise_for_status()

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json() == second.json()


# @pytest.mark.integration
# def test_unauthenticated_request_to_orders_is_rejected():
#     with requests.Session() as session:
#         response = session.get(ORDERS_URL, timeout=15)
#         assert response.status_code == 401
