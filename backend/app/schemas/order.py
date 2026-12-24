"""Order preview, placement, tracking, and cancellation schemas."""

from datetime import datetime
from pydantic import BaseModel, Field

from app.schemas.cart import CartItemResponse


class OrderPreviewRequest(BaseModel):
    """Optional parameters when previewing the current cart."""

    high_value_confirmed: bool = False


class OrderPreviewResponse(BaseModel):
    """Order preview with expiring single-use confirmation_id."""

    confirmation_id: str
    restaurant_id: str
    restaurant_name: str
    items: list[CartItemResponse]
    total_amount: int
    prep_minutes: int
    travel_minutes: int
    eta_minutes: int
    delivery_address: str
    requires_high_value_confirm: bool
    high_value_confirmed: bool
    budget_warning: str | None = None
    expires_at: datetime


class OrderPlaceRequest(BaseModel):
    """Order placement request requiring a valid confirmation_id."""

    confirmation_id: str = Field(min_length=1, max_length=64)
    high_value_confirmed: bool = False


class OrderItemResponse(BaseModel):
    """Placed order line item."""

    dish_id: str
    dish_name: str
    quantity: int
    unit_price: int
    line_total: int


class OrderResponse(BaseModel):
    """Order status and details response."""

    id: str
    restaurant_id: str
    restaurant_name: str
    status: str
    total_amount: int
    prep_minutes: int
    travel_minutes: int
    eta_minutes: int
    delivery_address: str
    placed_at: datetime
    accepted_at: datetime | None = None
    preparing_at: datetime | None = None
    out_for_delivery_at: datetime | None = None
    delivered_at: datetime | None = None
    cancelled_at: datetime | None = None
    items: list[OrderItemResponse]


class CancelOrderResponse(BaseModel):
    """Order cancellation response."""

    id: str
    status: str
    cancelled_at: datetime
    message: str
