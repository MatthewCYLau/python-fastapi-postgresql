import pytest
import uuid
from datetime import datetime, date
from fastapi.testclient import TestClient

from api.auth.views import get_current_user
from api.main import app

client = TestClient(app)


@pytest.fixture
def authenticated_client():
    app.dependency_overrides[get_current_user] = lambda: {"id": uuid.uuid4()}
    yield client
    app.dependency_overrides.pop(get_current_user, None)


@pytest.fixture()
def mocked_repository(mocker):
    mock_product_response = {
        "id": uuid.uuid4(),
        "created_at": datetime.now(),
        "name": "example",
        "price": 1.50,
    }
    mock_order_data = {
        "id": uuid.uuid4(),
        "user_id": uuid.uuid4(),
        "product_id": uuid.uuid4(),
        "created_at": datetime.now(),
        "quantity": 2,
        "total_cost": 3.0,
        "product": mock_product_response,
        "fulfillment_date": date.today(),
        "fulfilled": False,
    }
    mocker.patch(
        "api.order.repository.OrderRepository.get_all",
        return_value=[mock_order_data],
    )


def test_get_orders(mocked_repository, authenticated_client):
    response = authenticated_client.get("/api/v1/orders")
    assert response.status_code == 200


def test_get_orders_requires_authentication():
    response = client.get("/api/v1/orders")
    assert response.status_code == 401
