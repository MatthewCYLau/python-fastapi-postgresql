import pytest
import uuid
from datetime import datetime, date
from fastapi.testclient import TestClient
import pandas as pd

from api.auth.views import get_current_user
from api.main import app
from api.order.views import (
    build_daily_product_sales_dataframe,
    build_daily_top_product_sales_dataframe,
)
from api.utils.cloud_storage_connector import CloudStorageConnector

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


def test_daily_top_product_sales_groups_sales_and_keeps_ties():
    orders = pd.DataFrame(
        [
            {
                "created_at": "2026-01-01T10:00:00",
                "product_name": "Alpha",
                "total_cost": 10,
            },
            {
                "created_at": "2026-01-01T11:00:00",
                "product_name": "Beta",
                "total_cost": 5,
            },
            {
                "created_at": "2026-01-01T12:00:00",
                "product_name": "Beta",
                "total_cost": 7,
            },
            {
                "created_at": "2026-01-02T10:00:00",
                "product_name": "X",
                "total_cost": 10,
            },
            {
                "created_at": "2026-01-02T11:00:00",
                "product_name": "Y",
                "total_cost": 10,
            },
        ]
    )

    report = build_daily_top_product_sales_dataframe(orders)

    assert report.to_dict(orient="records") == [
        {"date": date(2026, 1, 1), "product_name": "Beta", "total_sales": 12},
        {"date": date(2026, 1, 2), "product_name": "X", "total_sales": 10},
        {"date": date(2026, 1, 2), "product_name": "Y", "total_sales": 10},
    ]


def test_daily_top_product_sales_returns_columns_for_no_orders():
    report = build_daily_top_product_sales_dataframe(pd.DataFrame())

    assert report.empty
    assert report.columns.tolist() == ["date", "product_name", "total_sales"]


def test_daily_product_sales_reports_support_min_mean_and_combined():
    orders = pd.DataFrame(
        [
            {
                "created_at": "2026-01-01T10:00:00",
                "product_name": "Alpha",
                "total_cost": 10,
            },
            {
                "created_at": "2026-01-01T11:00:00",
                "product_name": "Beta",
                "total_cost": 5,
            },
            {
                "created_at": "2026-01-01T12:00:00",
                "product_name": "Beta",
                "total_cost": 7,
            },
            {
                "created_at": "2026-01-02T10:00:00",
                "product_name": "X",
                "total_cost": 10,
            },
            {
                "created_at": "2026-01-02T11:00:00",
                "product_name": "Y",
                "total_cost": 10,
            },
        ]
    )

    assert build_daily_product_sales_dataframe(orders, "min").to_dict(
        orient="records"
    ) == [
        {"date": date(2026, 1, 1), "product_name": "Alpha", "total_sales": 10},
        {"date": date(2026, 1, 2), "product_name": "X", "total_sales": 10},
        {"date": date(2026, 1, 2), "product_name": "Y", "total_sales": 10},
    ]
    assert build_daily_product_sales_dataframe(orders, "mean").to_dict(
        orient="records"
    ) == [
        {"date": date(2026, 1, 1), "mean_sales": 11.0},
        {"date": date(2026, 1, 2), "mean_sales": 10.0},
    ]
    assert build_daily_product_sales_dataframe(orders, "combined").to_dict(
        orient="records"
    ) == [
        {
            "date": date(2026, 1, 1),
            "max_sales": 12,
            "max_product_names": "Beta",
            "min_sales": 10,
            "min_product_names": "Alpha",
            "mean_sales": 11.0,
        },
        {
            "date": date(2026, 1, 2),
            "max_sales": 10,
            "max_product_names": "X; Y",
            "min_sales": 10,
            "min_product_names": "X; Y",
            "mean_sales": 10.0,
        },
    ]


def test_export_daily_top_product_sales_uploads_csv(authenticated_client, mocker):
    orders = pd.DataFrame(
        [
            {
                "created_at": "2026-01-01T10:00:00",
                "product_name": "Alpha",
                "total_cost": 10,
            },
            {
                "created_at": "2026-01-01T11:00:00",
                "product_name": "Beta",
                "total_cost": 12,
            },
        ]
    )
    mocker.patch("api.order.views.pd.read_sql", return_value=orders)
    engine = mocker.patch("api.order.views.get_database_engine").return_value
    engine.connect.return_value.__enter__.return_value = mocker.Mock()
    connector = mocker.patch("api.order.views.CloudStorageConnector")
    connector.return_value.upload_csv_content.return_value = (
        "uploads/20260101200000-daily-product-sales.csv"
    )

    response = authenticated_client.post("/api/v1/orders/reports/daily-product-sales")

    assert response.status_code == 200
    assert response.json() == {
        "status": "success",
        "report_type": "max",
        "row_count": 1,
        "blob_name": "uploads/20260101200000-daily-product-sales.csv",
        "gcs_uri": (
            "gs://python-fastapi-assets-uniform-access/"
            "uploads/20260101200000-daily-product-sales.csv"
        ),
        "data": [{"date": "2026-01-01", "product_name": "Beta", "total_sales": 12}],
    }
    connector.return_value.upload_csv_content.assert_called_once_with(
        "date,product_name,total_sales\n2026-01-01,Beta,12\n",
        file_name_prefix="daily-product-sales",
    )


def test_export_daily_product_sales_accepts_report_type(authenticated_client, mocker):
    orders = pd.DataFrame(
        [
            {
                "created_at": "2026-01-01T10:00:00",
                "product_name": "Alpha",
                "total_cost": 10,
            },
            {
                "created_at": "2026-01-01T11:00:00",
                "product_name": "Beta",
                "total_cost": 12,
            },
        ]
    )
    mocker.patch("api.order.views.pd.read_sql", return_value=orders)
    engine = mocker.patch("api.order.views.get_database_engine").return_value
    engine.connect.return_value.__enter__.return_value = mocker.Mock()
    connector = mocker.patch("api.order.views.CloudStorageConnector")
    connector.return_value.upload_csv_content.return_value = (
        "uploads/20260101200000-daily-product-sales-mean.csv"
    )

    response = authenticated_client.post(
        "/api/v1/orders/reports/daily-product-sales?report_type=mean"
    )

    assert response.status_code == 200
    assert response.json()["report_type"] == "mean"
    assert response.json()["data"] == [
        {"date": "2026-01-01", "mean_sales": 11.0}
    ]
    connector.return_value.upload_csv_content.assert_called_once_with(
        "date,mean_sales\n2026-01-01,11.0\n",
        file_name_prefix="daily-product-sales-mean",
    )


def test_export_daily_product_sales_rejects_unknown_report_type(authenticated_client):
    response = authenticated_client.post(
        "/api/v1/orders/reports/daily-product-sales?report_type=median"
    )

    assert response.status_code == 422


def test_cloud_storage_connector_uploads_csv_content(mocker):
    storage_client = mocker.patch("api.utils.cloud_storage_connector.storage.Client")
    connector = CloudStorageConnector("example-bucket")

    blob_name = connector.upload_csv_content(
        "date,product_name,total_sales\n2026-01-01,Beta,12\n",
        file_name_prefix="daily-product-sales",
    )

    assert blob_name.startswith("uploads/")
    assert blob_name.endswith("-daily-product-sales.csv")
    storage_client.return_value.bucket.assert_called_once_with("example-bucket")
    storage_client.return_value.bucket.return_value.blob.assert_called_once_with(
        blob_name
    )
    uploaded_blob = storage_client.return_value.bucket.return_value.blob.return_value
    uploaded_blob.upload_from_string.assert_called_once_with(
        "date,product_name,total_sales\n2026-01-01,Beta,12\n",
        content_type="text/csv",
    )
