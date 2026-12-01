from datetime import date, datetime
from typing import Tuple
from sqlalchemy import and_, delete, select, func, update
from api.config.exception import NotFoundException
from api.config.logging import get_logger
from api.order.models import Order
from api.order.schemas import OrderBase

logger = get_logger(__name__)


class OrderRepository:
    """Repository for handling order database operations."""

    def __init__(self, session):
        self.session = session

    def create(
        self, order_data, user_id, total_cost: float, fulfillment_date: date
    ) -> Order:

        order = Order(
            user_id=user_id,
            product_id=order_data.product_id,
            quantity=order_data.quantity,
            total_cost=total_cost,
            fulfillment_date=fulfillment_date,
        )
        self.session.add(order)
        self.session.commit()
        self.session.refresh(order)

        logger.info(f"Created order.")
        return order

    def get_by_id(self, order_id: str) -> Order | None:
        query = select(Order).where(Order.id == order_id).join(Order.product)
        result = self.session.execute(query)
        order = result.scalar_one_or_none()
        if not order:
            raise NotFoundException(f"Order with id {order_id} not found")
        return order

    def get_all(self, startDate, endDate) -> list[Order]:

        if startDate and endDate:

            start_date_p = datetime.strptime(startDate, "%Y-%m-%d").date()
            end_date_p = datetime.strptime(endDate, "%Y-%m-%d").date()

            query = (
                select(Order)
                .filter(
                    and_(
                        Order.created_at <= end_date_p, Order.created_at >= start_date_p
                    )
                )
                .join(Order.product)
            )
        else:
            query = select(Order).join(Order.product)
        result = self.session.execute(query)
        return list(result.scalars().all())

    def delete_order_by_id(self, order_id: str) -> None:

        query = delete(Order).where(Order.id == order_id)
        result = self.session.execute(query)

        if result.rowcount == 0:
            raise NotFoundException(f"Order with id {order_id} not found")

        self.session.commit()
        logger.info(f"Deleted order with id {order_id}")

    def get_orders_by_user_id(self, user_id) -> list[Order]:
        query = select(Order).where(Order.user_id == user_id).join(Order.product)
        result = self.session.execute(query)
        return list(result.scalars().all())

    def get_orders_count_by_product_id(self, product_id: str) -> int:
        statement = (
            select(func.count())
            .select_from(Order)
            .where(Order.product_id == product_id)
        )
        count: int = self.session.execute(statement).scalar()

        if not count:
            raise NotFoundException(f"Order with product id {product_id} not found")
        return count

    def get_orders_analysis(self) -> Tuple[float, float]:
        total_cost_sum_query = select(func.sum(Order.total_cost))
        total_cost_sum = self.session.execute(total_cost_sum_query).scalar()
        logger.info(f"Sum total cost: {total_cost_sum}")

        average_cost_query = func.round(select(func.avg(Order.total_cost)), 2)
        average_cost = self.session.execute(average_cost_query).scalar()
        logger.info(f"Average cost: {average_cost}")

        return (total_cost_sum, average_cost)

    def update_by_id(
        self, order_id: str, order_data: OrderBase, updated_total_cost: float
    ) -> Order:
        update_data = order_data.model_dump(exclude_unset=True)
        if not update_data:
            raise ValueError("No fields to update")

        query = (
            update(Order)
            .where(Order.id == order_id)
            .values({"total_cost": updated_total_cost, **update_data})
        )
        result = self.session.execute(query)

        if result.rowcount == 0:
            raise NotFoundException(f"Order with id {order_id} not found")

        self.session.commit()
        return self.get_by_id(order_id)
