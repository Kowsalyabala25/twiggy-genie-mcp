"""User-isolated shopping cart service with mandatory safety guardrails."""

from datetime import datetime, timezone
from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.models.cart import Cart, CartItem
from app.models.dish import Dish
from app.models.restaurant import Restaurant
from app.models.user import User
from app.schemas.cart import CartItemResponse, CartResponse
from app.security.guardrails import HIGH_VALUE_THRESHOLD, validate_dish_for_user
from app.services.eta import compute_eta_minutes


def get_or_create_cart(db: Session, user: User) -> Cart:
    """Return the authenticated user's single active cart, creating one if absent."""
    cart = (
        db.query(Cart)
        .options(
            joinedload(Cart.items).joinedload(CartItem.dish),
            joinedload(Cart.restaurant),
        )
        .filter(Cart.user_id == user.id)
        .first()
    )
    if cart is None:
        cart = Cart(user_id=user.id)
        db.add(cart)
        db.commit()
        db.refresh(cart)
    return cart


def build_cart_response(user: User, cart: Cart) -> CartResponse:
    """Serialize a Cart ORM object into a CartResponse."""
    if not cart.items:
        return CartResponse()

    restaurant = cart.restaurant
    items_resp: list[CartItemResponse] = []
    total_items = 0
    total_amount = 0
    max_prep = 0

    for item in cart.items:
        dish = item.dish
        line_total = item.unit_price * item.quantity
        total_items += item.quantity
        total_amount += line_total
        if dish.prep_minutes > max_prep:
            max_prep = dish.prep_minutes
        items_resp.append(
            CartItemResponse(
                dish_id=dish.id,
                dish_name=dish.name,
                veg_type=dish.veg_type,
                jain_friendly=dish.jain_friendly,
                allergens=dish.allergens or [],
                quantity=item.quantity,
                unit_price=item.unit_price,
                line_total=line_total,
            )
        )

    eta_minutes: int | None = None
    if restaurant is not None:
        _, _, eta_minutes = compute_eta_minutes(
            max_prep, restaurant.lat, restaurant.lng, user.lat, user.lng
        )

    return CartResponse(
        restaurant_id=restaurant.id if restaurant else cart.restaurant_id,
        restaurant_name=restaurant.name if restaurant else None,
        restaurant_is_open=restaurant.is_open if restaurant else None,
        items=items_resp,
        total_items=total_items,
        total_amount=total_amount,
        estimated_eta_minutes=eta_minutes,
        requires_high_value_confirm=total_amount > HIGH_VALUE_THRESHOLD,
    )


def add_to_cart(
    db: Session,
    user: User,
    dish_id: str,
    quantity: int = 1,
    replace_existing_restaurant: bool = False,
    replace_cart: bool = False,
) -> CartResponse:
    """Validate guardrails and add a dish to the authenticated user's cart."""
    if quantity < 1 or quantity > 50:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Quantity must be between 1 and 50.",
        )

    dish = db.query(Dish).filter(Dish.id == dish_id).first()
    if not dish:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dish '{dish_id}' not found.",
        )

    restaurant = db.query(Restaurant).filter(Restaurant.id == dish.restaurant_id).first()
    if not restaurant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant '{dish.restaurant_id}' not found.",
        )

    # Mandatory backend guardrails: open restaurant, diet compatibility, allergen safety
    allowed, reason = validate_dish_for_user(dish, restaurant, user)
    if not allowed:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=reason)

    cart = get_or_create_cart(db, user)

    # Clear cart before adding if replace_cart=True, or enforce single-restaurant cart rule
    if replace_cart and cart.items:
        for existing in list(cart.items):
            db.delete(existing)
        cart.items.clear()
        db.flush()
    elif cart.items and cart.restaurant_id and cart.restaurant_id != restaurant.id:
        if not replace_existing_restaurant:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Your cart already contains items from restaurant '{cart.restaurant_id}'. "
                    "Clear your cart or set replace_existing_restaurant=true to switch restaurants."
                ),
            )
        for existing in list(cart.items):
            db.delete(existing)
        cart.items.clear()
        db.flush()

    cart.restaurant_id = restaurant.id
    cart.updated_at = datetime.now(timezone.utc)

    existing_item = next((i for i in cart.items if i.dish_id == dish.id), None)
    if existing_item:
        new_qty = existing_item.quantity + quantity
        if new_qty > 50:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Maximum quantity per dish in cart is 50.",
            )
        existing_item.quantity = new_qty
        existing_item.unit_price = dish.price
    else:
        db.add(
            CartItem(
                cart_id=cart.id,
                dish_id=dish.id,
                quantity=quantity,
                unit_price=dish.price,
            )
        )

    db.commit()
    db.expire_all()
    refreshed = get_or_create_cart(db, user)
    return build_cart_response(user, refreshed)


def update_cart_item(db: Session, user: User, dish_id: str, quantity: int) -> CartResponse:
    """Update a dish's quantity in the user's cart (0 removes it)."""
    cart = get_or_create_cart(db, user)
    target = next((i for i in cart.items if i.dish_id == dish_id), None)
    if not target:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dish '{dish_id}' is not in your cart.",
        )

    if quantity <= 0:
        db.delete(target)
        db.flush()
    else:
        if quantity > 50:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Quantity must be between 1 and 50.",
            )
        restaurant = db.query(Restaurant).filter(Restaurant.id == target.dish.restaurant_id).first()
        if not restaurant:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found.")
        allowed, reason = validate_dish_for_user(target.dish, restaurant, user)
        if not allowed:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=reason)
        target.quantity = quantity
        target.unit_price = target.dish.price

    remaining = db.query(CartItem).filter(CartItem.cart_id == cart.id).count()
    if remaining == 0:
        cart.restaurant_id = None
    cart.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.expire_all()
    return build_cart_response(user, get_or_create_cart(db, user))


def clear_cart(db: Session, user: User) -> CartResponse:
    """Remove all items from the user's cart."""
    cart = get_or_create_cart(db, user)
    for item in list(cart.items):
        db.delete(item)
    cart.restaurant_id = None
    cart.updated_at = datetime.now(timezone.utc)
    db.commit()
    return CartResponse()
