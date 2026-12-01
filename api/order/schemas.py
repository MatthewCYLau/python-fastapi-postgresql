from pydantic import BaseModel, ConfigDict
from datetime import datetime
import uuid
from api.product.schemas import ProductResponse


class OrderBase(BaseModel):
    product_id: uuid.UUID
    quantity: int


class OrderResponse(OrderBase):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    created_at: datetime
    product: ProductResponse
    total_cost: float
    fulfillment_date: datetime
    fulfilled: bool


class OrdersCountResponse(BaseModel):
    count: int
    product_id: uuid.UUID


class OrdersAnalysisResponse(BaseModel):
    total_cost_sum: float
    average_cost: float
