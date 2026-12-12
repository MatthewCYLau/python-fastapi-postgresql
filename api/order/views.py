from functools import lru_cache
from typing import Annotated, Literal
import time
import uuid
from fastapi import APIRouter, Depends, Query, status
import pandas as pd
from sqlalchemy.orm import Session

from api.auth.views import get_current_user
from api.config.constants import CLOUD_STORAGE_BUCKET_NAME
from api.config.database import SessionLocal, get_database_engine, get_session
from api.config.exception import BadRequestException, TooManyRequestsException
from api.config.logging import get_logger
from api.metrics.metrics import NEW_ORDERS_TOTAL
from api.order.repository import OrderRepository
from api.order.schemas import (
    OrderBase,
    OrderResponse,
    OrdersCountResponse,
    OrdersAnalysisResponse,
)
from api.order.service import OrderService
from api.user.schemas import UserResponse
from api.utils.cloud_storage_connector import CloudStorageConnector
from api.utils.date_util import validate_date_string
from api.utils.rate_limiter import RateLimiter

logger = get_logger(__name__)


router = APIRouter(
    prefix="/api/v1/orders",
    tags=["orders"],
    dependencies=[Depends(get_current_user)],
)
rate_limiter = RateLimiter()
query = "SELECT * FROM orders;"
DAILY_PRODUCT_SALES_QUERY = """
SELECT orders.created_at, products.name AS product_name, orders.total_cost
FROM orders
JOIN products ON products.id = orders.product_id
"""


def build_daily_top_product_sales_dataframe(orders_df: pd.DataFrame) -> pd.DataFrame:
    columns = ["date", "product_name", "total_sales"]
    if orders_df.empty:
        return pd.DataFrame(columns=columns)

    sales_df = orders_df.copy()
    sales_df["date"] = pd.to_datetime(sales_df["created_at"]).dt.date
    sales_by_product_df = (
        sales_df.groupby(["date", "product_name"], as_index=False)["total_cost"]
        .sum()
        .rename(columns={"total_cost": "total_sales"})
    )
    daily_max_sales = sales_by_product_df.groupby("date")["total_sales"].transform(
        "max"
    )
    return (
        sales_by_product_df.loc[sales_by_product_df["total_sales"] == daily_max_sales]
        .sort_values(["date", "product_name"])
        .reset_index(drop=True)
    )


def build_daily_product_sales_dataframe(
    orders_df: pd.DataFrame,
    report_type: Literal["max", "min", "mean", "combined"],
) -> pd.DataFrame:
    if report_type == "max":
        return build_daily_top_product_sales_dataframe(orders_df)

    if orders_df.empty:
        if report_type == "min":
            return pd.DataFrame(columns=["date", "product_name", "total_sales"])
        if report_type == "mean":
            return pd.DataFrame(columns=["date", "mean_sales"])
        return pd.DataFrame(
            columns=[
                "date",
                "max_sales",
                "max_product_names",
                "min_sales",
                "min_product_names",
                "mean_sales",
            ]
        )

    sales_df = orders_df.copy()
    sales_df["date"] = pd.to_datetime(sales_df["created_at"]).dt.date
    sales_by_product_df = (
        sales_df.groupby(["date", "product_name"], as_index=False)["total_cost"]
        .sum()
        .rename(columns={"total_cost": "total_sales"})
    )

    if report_type == "min":
        daily_min_sales = sales_by_product_df.groupby("date")["total_sales"].transform(
            "min"
        )
        return (
            sales_by_product_df.loc[
                sales_by_product_df["total_sales"] == daily_min_sales
            ]
            .sort_values(["date", "product_name"])
            .reset_index(drop=True)
        )

    if report_type == "mean":
        return (
            sales_by_product_df.groupby("date", as_index=False)["total_sales"]
            .mean()
            .rename(columns={"total_sales": "mean_sales"})
        )

    daily_sales_df = sales_by_product_df.groupby("date")["total_sales"].agg(
        max_sales="max",
        min_sales="min",
        mean_sales="mean",
    )
    max_products_df = (
        sales_by_product_df.loc[
            sales_by_product_df["total_sales"]
            == sales_by_product_df.groupby("date")["total_sales"].transform("max")
        ]
        .groupby("date")["product_name"]
        .agg("; ".join)
        .rename("max_product_names")
    )
    min_products_df = (
        sales_by_product_df.loc[
            sales_by_product_df["total_sales"]
            == sales_by_product_df.groupby("date")["total_sales"].transform("min")
        ]
        .groupby("date")["product_name"]
        .agg("; ".join)
        .rename("min_product_names")
    )
    return (
        daily_sales_df.join(max_products_df)
        .join(min_products_df)
        .reset_index()[
            [
                "date",
                "max_sales",
                "max_product_names",
                "min_sales",
                "min_product_names",
                "mean_sales",
            ]
        ]
    )


def get_order_service(session: Session = Depends(get_session)) -> OrderService:
    repository = OrderRepository(session)
    return OrderService(repository)


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_order(
    order_data: OrderBase,
    current_user: Annotated[any, Depends(get_current_user)],
    session=Depends(get_session),
):
    """Register a new order."""
    user_id = getattr(current_user, "id", None) or current_user.get("id")
    logger.info(
        f"Registering order for user ID {user_id} and product ID {order_data.product_id}"
    )

    NEW_ORDERS_TOTAL.labels(quantity=order_data.quantity, status="new").inc()

    if rate_limiter.is_allowed(user_id):
        started_at = time.perf_counter()
        try:
            return OrderService(session).create_order(order_data, user_id)
        finally:
            elapsed_ms = (time.perf_counter() - started_at) * 1000
            logger.info(
                "Order creation took %.2f ms for user ID %s", elapsed_ms, user_id
            )
    else:
        raise TooManyRequestsException()


@router.get("/", response_model=list[OrderResponse])
async def get_all_orders(
    session=Depends(get_session), startDate: str = None, endDate: str = None
) -> list[OrderResponse]:
    """Get all orders."""
    logger.debug("Fetching all orders")

    dates_input = [startDate, endDate]
    if all(dates_input) and not all([validate_date_string(i) for i in dates_input]):
        raise BadRequestException(
            detail="Invalid date input. Must be in format YYYY-MM-DD"
        )
    try:
        orders = OrderService(session).get_all_orders(startDate, endDate)
        logger.info(f"Retrieved {len(orders)} orders")

        if orders:
            order_costs = [i.total_cost for i in orders]

            order_stats = {
                "order_count": (n := len(order_costs)),
                "order_costs_total": (total := sum(order_costs)),
                "order_costs_mean": total / n,
            }

            logger.info(order_stats)

        return orders
    except Exception as e:
        logger.error(f"Failed to fetch orders: {str(e)}")
        raise


@router.get("/dataframe")
async def get_all_orders_dataframe():
    """Get all orders dataframe."""
    logger.debug("Fetching all orders dataframe")

    try:
        engine = get_database_engine()
        with engine.connect() as conn:
            df = pd.read_sql(query, conn.connection)

        df["created_at"] = pd.to_datetime(df["created_at"])
        df_groupby_max = (
            df.groupby(df["created_at"].dt.date)["total_cost"].max().reset_index()
        )

        df = df.set_index("created_at")
        df_groupby_mean = df.groupby(df.index.date)["total_cost"].mean().reset_index()

        df_groupby_min = (
            df.groupby(df.index.normalize())["total_cost"].min().reset_index()
        )

        daily_summary_df = df.groupby(df.index.date, as_index=False).agg(
            order_count=("total_cost", "count"),
            total_revenue=("total_cost", "sum"),
            avg_order_value=("total_cost", "mean"),
            max_order_value=("total_cost", "max"),
            min_order_value=("total_cost", "min"),
        )
        daily_summary_df["order_count"] = daily_summary_df["order_count"].astype(int)

        return {
            "status": "success",
            "data": {
                "df": df.to_dict(orient="records"),
                "df_groupby_max": df_groupby_max.to_dict(orient="records"),
                "df_groupby_min": df_groupby_min.to_dict(orient="records"),
                "df_groupby_mean": df_groupby_mean.to_dict(orient="records"),
                "daily_summary_df": daily_summary_df.to_dict(orient="records"),
            },
        }
    except Exception as e:
        logger.error(f"Failed to fetch orders dataframe: {str(e)}")
        raise


@router.post("/reports/daily-product-sales")
def export_daily_product_sales(
    report_type: Literal["max", "min", "mean", "combined"] = Query("max"),
):
    """Upload a selected daily product-sales summary CSV."""
    logger.info("Generating daily product-sales report of type %s", report_type)
    try:
        engine = get_database_engine()
        with engine.connect() as conn:
            orders_df = pd.read_sql(DAILY_PRODUCT_SALES_QUERY, conn.connection)

        report_df = build_daily_product_sales_dataframe(orders_df, report_type)
        file_name_prefix = (
            "daily-product-sales"
            if report_type == "max"
            else f"daily-product-sales-{report_type}"
        )
        blob_name = CloudStorageConnector(
            bucket_name=CLOUD_STORAGE_BUCKET_NAME
        ).upload_csv_content(
            report_df.to_csv(index=False),
            file_name_prefix=file_name_prefix,
        )

        return {
            "status": "success",
            "report_type": report_type,
            "row_count": len(report_df),
            "blob_name": blob_name,
            "gcs_uri": f"gs://{CLOUD_STORAGE_BUCKET_NAME}/{blob_name}",
            "data": report_df.to_dict(orient="records"),
        }
    except Exception as e:
        logger.error(f"Failed to export daily product-sales report: {e}")
        raise


@router.get("/me", response_model=list[OrderResponse])
def get_current_user_orders(
    current_user: Annotated[UserResponse, Depends(get_current_user)],
    session=Depends(get_session),
) -> OrderResponse:
    user_id = current_user.id
    logger.info(f"Getting orders by user ID {user_id}")
    try:
        orders = OrderService(session).get_orders_by_user_id(user_id)
        return orders
    except Exception as e:
        logger.error(f"Failed to fetch orders by current user ID {e}")
        raise


@router.get("/analysis")
def get_orders_analysis(
    session=Depends(get_session),
) -> OrdersAnalysisResponse:
    logger.info(f"Getting orders analysis")
    try:
        result = OrderService(session).get_orders_analysis()
        return result
    except Exception as e:
        logger.error(f"Failed to fetch orders analysis {e}")
        raise


@router.get("/count/{product_id}", response_model=OrdersCountResponse)
def get_orders_count_by_product_id(
    product_id: uuid.UUID,
    session=Depends(get_session),
) -> OrdersCountResponse:
    logger.info(f"Getting orders count by product ID {product_id}")
    try:
        count = OrderService(session).get_orders_count_by_product_id(product_id)
        return count
    except Exception as e:
        logger.error(f"Failed to fetch orders count product ID {e}")
        raise


@lru_cache(maxsize=10)
def _fetch_order_cached(order_id: uuid.UUID) -> OrderResponse:
    with SessionLocal() as session:
        return OrderService(session).get_order_by_id(order_id)


@router.get("/{order_id}", response_model=OrderResponse)
def get_order_by_id(
    order_id: uuid.UUID,
) -> OrderResponse:
    logger.info(f"Getting order {order_id}")
    try:
        order = _fetch_order_cached(order_id)
        logger.info(f"Retrieved order {order_id}")
        info = _fetch_order_cached.cache_info()
        logger.info(
            f"Order cache stats: hits={info.hits}, misses={info.misses}, size={info.currsize}"
        )
        return order
    except Exception as e:
        logger.error(f"Failed to fetch order {order_id}: {e}")
        raise


@router.delete("/{order_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_order(
    order_id: uuid.UUID,
    session=Depends(get_session),
):
    logger.info(f"Deleting order: {order_id}")
    OrderService(session).delete_order_by_id(order_id)


@router.patch("/{order_id}", response_model=OrderResponse)
def update_order_by_id(
    order_id: uuid.UUID,
    order_data: OrderBase,
    session=Depends(get_session),
) -> OrderResponse:
    logger.debug(f"Updating order {order_id}")
    try:
        order = OrderService(session).update_order_by_id(order_id, order_data)
        logger.info(f"Updated order {order_id}")
        return order
    except Exception as e:
        logger.error(f"Failed to update order {order_id}: {str(e)}")
        raise
