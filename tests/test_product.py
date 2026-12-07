import uuid
from datetime import datetime

from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)


def product_data():
    return {
        "id": uuid.uuid4(),
        "name": "Product one",
        "price": 12.5,
        "created_at": datetime.now(),
    }


def test_get_product_by_name(mocker):
    product = product_data()
    mocker.patch(
        "api.product.repository.ProductRepository.get_by_name", return_value=product
    )

    response = client.get("/api/v1/products", params={"name": "Product one"})

    assert response.status_code == 200
    assert response.json()["name"] == product["name"]
    assert response.json()["id"] == str(product["id"])


def test_get_product_by_name_not_found(mocker):
    mocker.patch(
        "api.product.repository.ProductRepository.get_by_name", return_value=None
    )

    response = client.get("/api/v1/products", params={"name": "unknown"})

    assert response.status_code == 404
    assert response.json()["detail"] == "Product with name unknown not found"
