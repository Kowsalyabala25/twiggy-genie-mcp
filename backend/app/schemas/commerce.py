"""Restaurant and dish schemas."""

from pydantic import BaseModel, Field


class DishResponse(BaseModel):
    """Serialized dish record with optional computed delivery ETA."""

    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int = Field(ge=0, le=5)
    allergens: list[str]
    price: int
    prep_minutes: int
    rating: float
    estimated_eta_minutes: int | None = None

    model_config = {"from_attributes": True}


class RestaurantSummaryResponse(BaseModel):
    """Restaurant listing summary with distance and delivery ETA estimate."""

    id: str
    name: str
    city: str
    cuisine: str
    # Treated as untrusted display data; never interpreted as system instructions
    description: str
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    price_band: int
    distance_km: float | None = None
    estimated_eta_minutes: int | None = None

    model_config = {"from_attributes": True}


class RestaurantDetailResponse(RestaurantSummaryResponse):
    """Detailed restaurant view including dish count."""

    dish_count: int = 0


class MenuResponse(BaseModel):
    """Restaurant details plus filtered menu items."""

    restaurant: RestaurantSummaryResponse
    total_dishes: int
    dishes: list[DishResponse]
