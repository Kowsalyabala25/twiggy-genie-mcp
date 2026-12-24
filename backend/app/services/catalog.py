"""Restaurant search, menu retrieval, and food filtering services."""

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.dish import Dish
from app.models.restaurant import Restaurant
from app.models.user import User
from app.schemas.commerce import (
    DishResponse,
    MenuResponse,
    RestaurantDetailResponse,
    RestaurantSummaryResponse,
)
from app.security.guardrails import (
    find_allergen_conflicts,
    get_city_coords,
    is_dish_allowed_for_diet,
    normalize_allergens,
    normalize_diet,
)
from app.services.eta import compute_eta_minutes, compute_travel_minutes


def _resolve_user_coords(user: User | None, city_hint: str | None = None) -> tuple[float, float]:
    if user is not None:
        return user.lat, user.lng
    return get_city_coords(city_hint or "Bengaluru")


def _dish_matches_filters(
    dish: Dish,
    effective_diet: str | None,
    blocked_allergens: list[str],
    veg_type: str | None = None,
    jain_only: bool | None = None,
    max_price: int | None = None,
    min_rating: float | None = None,
    max_spice: int | None = None,
    query: str | None = None,
) -> bool:
    if effective_diet:
        ok, _ = is_dish_allowed_for_diet(dish, effective_diet)
        if not ok:
            return False
    if blocked_allergens and find_allergen_conflicts(dish, blocked_allergens):
        return False
    if veg_type and dish.veg_type.lower() != veg_type.strip().lower():
        return False
    if jain_only and not dish.jain_friendly:
        return False
    if max_price is not None and dish.price > max_price:
        return False
    if min_rating is not None and dish.rating < min_rating:
        return False
    if max_spice is not None and dish.spice_level > max_spice:
        return False
    if query and query.strip().lower() not in dish.name.lower():
        return False
    return True


def search_restaurants(
    db: Session,
    user: User | None = None,
    city: str | None = None,
    cuisine: str | None = None,
    query: str | None = None,
    veg_only: bool = False,
    jain_only: bool = False,
    max_price: int | None = None,
    min_rating: float | None = None,
    max_spice: int | None = None,
    exclude_allergens: list[str] | None = None,
    max_eta_minutes: int | None = None,
    open_only: bool = True,
    limit: int = 20,
) -> list[RestaurantSummaryResponse]:
    """Search restaurants with full dietary, allergen, price, spice, rating, and ETA filters."""
    q = db.query(Restaurant)

    effective_city = city or (user.city if user is not None else None)
    if effective_city:
        q = q.filter(func.lower(Restaurant.city) == effective_city.strip().lower())
    if cuisine:
        q = q.filter(func.lower(Restaurant.cuisine) == cuisine.strip().lower())
    if min_rating is not None:
        q = q.filter(Restaurant.rating >= min_rating)
    if open_only:
        q = q.filter(Restaurant.is_open.is_(True))

    restaurants = q.order_by(Restaurant.rating.desc(), Restaurant.id.asc()).all()
    user_lat, user_lng = _resolve_user_coords(user, effective_city)

    # Combine explicit allergen exclusions with the authenticated user's profile allergens
    blocked_allergens = normalize_allergens(
        list(exclude_allergens or []) + (list(user.allergens or []) if user else [])
    )

    # Determine effective dietary constraint
    effective_diet: str | None = user.diet if user is not None else None
    if jain_only:
        effective_diet = "jain"
    elif veg_only and effective_diet not in {"veg", "jain"}:
        effective_diet = "veg"

    # Preload dishes in one query for efficiency
    rest_ids = [r.id for r in restaurants]
    if not rest_ids:
        return []

    dishes_by_rest: dict[str, list[Dish]] = {rid: [] for rid in rest_ids}
    for d in db.query(Dish).filter(Dish.restaurant_id.in_(rest_ids)).all():
        dishes_by_rest[d.restaurant_id].append(d)

    query_lower = query.strip().lower() if query and query.strip() else None
    results: list[RestaurantSummaryResponse] = []

    for rest in restaurants:
        rest_dishes = dishes_by_rest.get(rest.id, [])
        rest_text_match = (
            query_lower is None
            or query_lower in rest.name.lower()
            or query_lower in rest.cuisine.lower()
        )

        # Filter dishes that satisfy dietary/allergen/price/spice constraints
        matching_dishes = [
            d
            for d in rest_dishes
            if _dish_matches_filters(
                d,
                effective_diet=effective_diet,
                blocked_allergens=blocked_allergens,
                jain_only=jain_only,
                max_price=max_price,
                max_spice=max_spice,
                query=None if rest_text_match else query_lower,
            )
        ]

        # Must have at least one safe/matching dish when any filter or text query is active
        if not matching_dishes:
            continue

        min_prep = min(d.prep_minutes for d in matching_dishes)
        distance_km, _, eta_minutes = compute_eta_minutes(
            min_prep, rest.lat, rest.lng, user_lat, user_lng
        )

        if max_eta_minutes is not None and eta_minutes > max_eta_minutes:
            continue

        results.append(
            RestaurantSummaryResponse(
                id=rest.id,
                name=rest.name,
                city=rest.city,
                cuisine=rest.cuisine,
                description=rest.description,
                lat=rest.lat,
                lng=rest.lng,
                rating=rest.rating,
                open_hours=rest.open_hours,
                is_open=rest.is_open,
                price_band=rest.price_band,
                distance_km=distance_km,
                estimated_eta_minutes=eta_minutes,
            )
        )

    results.sort(key=lambda r: (-r.rating, r.estimated_eta_minutes or 999))
    return results[: max(1, min(limit, 120))]


def get_restaurant_detail(
    db: Session,
    restaurant_id: str,
    user: User | None = None,
) -> RestaurantDetailResponse:
    """Fetch a single restaurant by ID with ETA relative to the user."""
    rest = db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()
    if not rest:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant '{restaurant_id}' not found.",
        )

    dish_rows = db.query(Dish).filter(Dish.restaurant_id == rest.id).all()
    min_prep = min((d.prep_minutes for d in dish_rows), default=15)
    user_lat, user_lng = _resolve_user_coords(user, rest.city)
    distance_km, _, eta_minutes = compute_eta_minutes(
        min_prep, rest.lat, rest.lng, user_lat, user_lng
    )

    return RestaurantDetailResponse(
        id=rest.id,
        name=rest.name,
        city=rest.city,
        cuisine=rest.cuisine,
        description=rest.description,
        lat=rest.lat,
        lng=rest.lng,
        rating=rest.rating,
        open_hours=rest.open_hours,
        is_open=rest.is_open,
        price_band=rest.price_band,
        distance_km=distance_km,
        estimated_eta_minutes=eta_minutes,
        dish_count=len(dish_rows),
    )


def get_restaurant_menu(
    db: Session,
    restaurant_id: str,
    user: User | None = None,
    veg_type: str | None = None,
    jain_only: bool = False,
    max_price: int | None = None,
    min_rating: float | None = None,
    max_spice: int | None = None,
    exclude_allergens: list[str] | None = None,
    max_eta_minutes: int | None = None,
    query: str | None = None,
    respect_user_guardrails: bool = True,
) -> MenuResponse:
    """Fetch a restaurant's menu filtered by dietary, allergen, price, spice, and ETA constraints."""
    rest = db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()
    if not rest:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant '{restaurant_id}' not found.",
        )

    user_lat, user_lng = _resolve_user_coords(user, rest.city)
    distance_km, travel_minutes = compute_travel_minutes(rest.lat, rest.lng, user_lat, user_lng)

    effective_diet: str | None = None
    blocked_allergens = normalize_allergens(exclude_allergens)
    if user is not None and respect_user_guardrails:
        effective_diet = normalize_diet(user.diet)
        blocked_allergens = normalize_allergens(blocked_allergens + list(user.allergens or []))
    if jain_only:
        effective_diet = "jain"

    dishes = (
        db.query(Dish)
        .filter(Dish.restaurant_id == rest.id)
        .order_by(Dish.rating.desc(), Dish.price.asc(), Dish.id.asc())
        .all()
    )

    filtered_dishes: list[DishResponse] = []
    for dish in dishes:
        if not _dish_matches_filters(
            dish,
            effective_diet=effective_diet,
            blocked_allergens=blocked_allergens,
            veg_type=veg_type,
            jain_only=jain_only,
            max_price=max_price,
            min_rating=min_rating,
            max_spice=max_spice,
            query=query,
        ):
            continue
        eta = dish.prep_minutes + travel_minutes
        if max_eta_minutes is not None and eta > max_eta_minutes:
            continue
        filtered_dishes.append(
            DishResponse(
                id=dish.id,
                restaurant_id=dish.restaurant_id,
                name=dish.name,
                veg_type=dish.veg_type,
                jain_friendly=dish.jain_friendly,
                spice_level=dish.spice_level,
                allergens=dish.allergens or [],
                price=dish.price,
                prep_minutes=dish.prep_minutes,
                rating=dish.rating,
                estimated_eta_minutes=eta,
            )
        )

    min_prep = min((d.prep_minutes for d in dishes), default=15)
    summary = RestaurantSummaryResponse(
        id=rest.id,
        name=rest.name,
        city=rest.city,
        cuisine=rest.cuisine,
        description=rest.description,
        lat=rest.lat,
        lng=rest.lng,
        rating=rest.rating,
        open_hours=rest.open_hours,
        is_open=rest.is_open,
        price_band=rest.price_band,
        distance_km=distance_km,
        estimated_eta_minutes=min_prep + travel_minutes,
    )

    return MenuResponse(
        restaurant=summary,
        total_dishes=len(filtered_dishes),
        dishes=filtered_dishes,
    )
