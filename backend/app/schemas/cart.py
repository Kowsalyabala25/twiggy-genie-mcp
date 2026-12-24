"""Shopping cart schemas."""

from pydantic import BaseModel, Field


class CartItemAddRequest(BaseModel):
    """Payload to add a dish to the authenticated user's cart."""

    dish_id: str = Field(min_length=1, max_length=16)
    quantity: int = Field(default=1, ge=1, le=50)
    replace_existing_restaurant: bool = False


class CartItemUpdateRequest(BaseModel):
    """Payload to update quantity (0 removes item)."""

    quantity: int = Field(ge=0, le=50)


class CartItemResponse(BaseModel):
    """Single item inside the user's cart."""

    dish_id: str
    dish_name: str
    veg_type: str
    jain_friendly: bool
    allergens: list[str]
    quantity: int
    unit_price: int
    line_total: int


class CartResponse(BaseModel):
    """Full cart state for the authenticated user."""

    restaurant_id: str | None = None
    restaurant_name: str | None = None
    restaurant_is_open: bool | None = None
    items: list[CartItemResponse] = Field(default_factory=list)
    total_items: int = 0
    total_amount: int = 0
    estimated_eta_minutes: int | None = None
    requires_high_value_confirm: bool = False
