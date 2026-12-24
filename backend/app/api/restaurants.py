"""Restaurant search, details, and menu filtering API routes."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.schemas.commerce import (
    MenuResponse,
    RestaurantDetailResponse,
    RestaurantSummaryResponse,
)
from app.security.auth import get_optional_user
from app.services import catalog as catalog_service

router = APIRouter(prefix="/api/restaurants", tags=["Restaurants"])


@router.get("", response_model=list[RestaurantSummaryResponse])
def list_restaurants(
    city: str | None = Query(default=None),
    cuisine: str | None = Query(default=None),
    query: str | None = Query(default=None),
    veg_only: bool = Query(default=False),
    jain_only: bool = Query(default=False),
    max_price: int | None = Query(default=None, gt=0),
    min_rating: float | None = Query(default=None, ge=0.0, le=5.0),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    exclude_allergens: str | None = Query(
        default=None, description="Comma-separated allergens to exclude"
    ),
    max_eta_minutes: int | None = Query(default=None, gt=0),
    open_only: bool = Query(default=True),
    limit: int = Query(default=20, ge=1, le=120),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
) -> list[RestaurantSummaryResponse]:
    """Search and filter restaurants by city, cuisine, diet, allergens, price, spice, rating, and ETA."""
    allergens_list = (
        [item.strip() for item in exclude_allergens.split(",") if item.strip()]
        if exclude_allergens
        else None
    )
    return catalog_service.search_restaurants(
        db=db,
        user=current_user,
        city=city,
        cuisine=cuisine,
        query=query,
        veg_only=veg_only,
        jain_only=jain_only,
        max_price=max_price,
        min_rating=min_rating,
        max_spice=max_spice,
        exclude_allergens=allergens_list,
        max_eta_minutes=max_eta_minutes,
        open_only=open_only,
        limit=limit,
    )


@router.get("/{restaurant_id}", response_model=RestaurantDetailResponse)
def get_restaurant(
    restaurant_id: str,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
) -> RestaurantDetailResponse:
    """Get details for a single restaurant."""
    return catalog_service.get_restaurant_detail(db=db, restaurant_id=restaurant_id, user=current_user)


@router.get("/{restaurant_id}/menu", response_model=MenuResponse)
def get_menu(
    restaurant_id: str,
    veg_type: str | None = Query(default=None),
    jain_only: bool = Query(default=False),
    max_price: int | None = Query(default=None, gt=0),
    min_rating: float | None = Query(default=None, ge=0.0, le=5.0),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    exclude_allergens: str | None = Query(default=None),
    max_eta_minutes: int | None = Query(default=None, gt=0),
    query: str | None = Query(default=None),
    respect_user_guardrails: bool = Query(default=True),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
) -> MenuResponse:
    """Get a restaurant's menu with food and dietary filtering."""
    allergens_list = (
        [item.strip() for item in exclude_allergens.split(",") if item.strip()]
        if exclude_allergens
        else None
    )
    return catalog_service.get_restaurant_menu(
        db=db,
        restaurant_id=restaurant_id,
        user=current_user,
        veg_type=veg_type,
        jain_only=jain_only,
        max_price=max_price,
        min_rating=min_rating,
        max_spice=max_spice,
        exclude_allergens=allergens_list,
        max_eta_minutes=max_eta_minutes,
        query=query,
        respect_user_guardrails=respect_user_guardrails,
    )
