"""Order preview, two-phase confirmation security, placement, and deterministic lifecycle simulation."""

from datetime import datetime, timedelta, timezone
from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.models.cart import Cart, CartItem
from app.models.order import Order, OrderConfirmation, OrderItem
from app.models.restaurant import Restaurant
from app.models.user import User
from app.schemas.order import (
    CancelOrderResponse,
    OrderItemResponse,
    OrderPreviewResponse,
    OrderResponse,
)
from app.security.guardrails import (
    HIGH_VALUE_THRESHOLD,
    compute_cart_hash,
    validate_dish_for_user,
)
from app.services.cart import build_cart_response, get_or_create_cart
from app.services.eta import compute_eta_minutes

CANCELLABLE_STATUSES = {"PLACED", "ACCEPTED"}


def _ensure_utc(dt: datetime) -> datetime:
    """Normalize naive datetimes (e.g. from SQLite) to UTC-aware datetimes."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _opt_utc(dt: datetime | None) -> datetime | None:
    return _ensure_utc(dt) if dt is not None else None


def _validate_cart_for_order(
    db: Session, user: User, cart: Cart
) -> tuple[Restaurant, int, int, int, int, str]:
    """Validate non-empty cart, open restaurant, dish guardrails, and compute totals + ETA."""
    if not cart.items or not cart.restaurant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Your cart is empty. Add items before previewing or placing an order.",
        )

    restaurant = db.query(Restaurant).filter(Restaurant.id == cart.restaurant_id).first()
    if not restaurant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant '{cart.restaurant_id}' not found.",
        )
    if not restaurant.is_open:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Restaurant '{restaurant.name}' ({restaurant.id}) is closed and cannot accept orders.",
        )

    total_amount = 0
    max_prep = 0
    hash_rows: list[tuple[str, int, int]] = []

    for item in cart.items:
        dish = item.dish
        allowed, reason = validate_dish_for_user(dish, restaurant, user)
        if not allowed:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=reason)
        total_amount += dish.price * item.quantity
        if dish.prep_minutes > max_prep:
            max_prep = dish.prep_minutes
        hash_rows.append((dish.id, item.quantity, dish.price))

    _, travel_minutes, eta_minutes = compute_eta_minutes(
        max_prep, restaurant.lat, restaurant.lng, user.lat, user.lng
    )
    snapshot_hash = compute_cart_hash(restaurant.id, hash_rows)
    return restaurant, total_amount, max_prep, travel_minutes, eta_minutes, snapshot_hash


def preview_order(
    db: Session, user: User, high_value_confirmed: bool = False
) -> OrderPreviewResponse:
    """Validate the user's cart and issue an expiring, single-use confirmation_id."""
    cart = get_or_create_cart(db, user)
    restaurant, total_amount, max_prep, travel_minutes, eta_minutes, snapshot_hash = (
        _validate_cart_for_order(db, user, cart)
    )

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=settings.confirmation_token_ttl_minutes)
    requires_high_value = total_amount > HIGH_VALUE_THRESHOLD

    confirmation = OrderConfirmation(
        user_id=user.id,
        restaurant_id=restaurant.id,
        cart_snapshot_hash=snapshot_hash,
        total_amount=total_amount,
        requires_high_value_confirm=requires_high_value,
        high_value_confirmed=bool(high_value_confirmed) if requires_high_value else True,
        eta_minutes=eta_minutes,
        delivery_address=user.address,
        expires_at=expires_at,
    )
    db.add(confirmation)
    db.commit()
    db.refresh(confirmation)

    budget_warning: str | None = None
    if user.default_budget is not None and total_amount > user.default_budget:
        budget_warning = (
            f"Order total ₹{total_amount} exceeds your default budget of ₹{user.default_budget}."
        )

    cart_resp = build_cart_response(user, cart)
    return OrderPreviewResponse(
        confirmation_id=confirmation.id,
        restaurant_id=restaurant.id,
        restaurant_name=restaurant.name,
        items=cart_resp.items,
        total_amount=total_amount,
        prep_minutes=max_prep,
        travel_minutes=travel_minutes,
        eta_minutes=eta_minutes,
        delivery_address=user.address,
        requires_high_value_confirm=requires_high_value,
        high_value_confirmed=confirmation.high_value_confirmed,
        budget_warning=budget_warning,
        expires_at=_ensure_utc(expires_at),
    )


def place_order(
    db: Session,
    user: User,
    confirmation_id: str,
    high_value_confirmed: bool = False,
) -> OrderResponse:
    """Place an order only after verifying a valid, unexpired, single-use confirmation_id."""
    confirmation = (
        db.query(OrderConfirmation)
        .filter(OrderConfirmation.id == confirmation_id)
        .first()
    )
    if not confirmation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invalid confirmation_id. Call preview_order before placing an order.",
        )

    if confirmation.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This confirmation_id belongs to a different user.",
        )

    if confirmation.used_at is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This confirmation_id has already been used. Generate a new preview.",
        )

    now = datetime.now(timezone.utc)
    if _ensure_utc(confirmation.expires_at) < now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Confirmation token has expired. Please call preview_order again.",
        )

    cart = get_or_create_cart(db, user)
    restaurant, total_amount, max_prep, travel_minutes, eta_minutes, current_hash = (
        _validate_cart_for_order(db, user, cart)
    )

    if current_hash != confirmation.cart_snapshot_hash:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Your cart changed after preview_order. Please call preview_order again.",
        )

    if total_amount > HIGH_VALUE_THRESHOLD and not (
        high_value_confirmed or confirmation.high_value_confirmed
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Order total ₹{total_amount} exceeds ₹{HIGH_VALUE_THRESHOLD}. "
                "Explicit confirmation (high_value_confirmed=true) is required."
            ),
        )

    confirmation.used_at = now
    order = Order(
        user_id=user.id,
        restaurant_id=restaurant.id,
        confirmation_id=confirmation.id,
        status="PLACED",
        total_amount=total_amount,
        prep_minutes=max_prep,
        travel_minutes=travel_minutes,
        eta_minutes=eta_minutes,
        delivery_address=user.address,
        placed_at=now,
    )
    db.add(order)
    db.flush()

    for item in cart.items:
        db.add(
            OrderItem(
                order_id=order.id,
                dish_id=item.dish.id,
                dish_name=item.dish.name,
                quantity=item.quantity,
                unit_price=item.dish.price,
            )
        )

    # Clear user cart atomically
    for item in list(cart.items):
        db.delete(item)
    cart.restaurant_id = None
    cart.updated_at = now

    db.commit()
    return track_order(db, user, order.id)


def refresh_order_status(db: Session, order: Order) -> Order:
    """Deterministically advance order status along PLACED->ACCEPTED->PREPARING->OUT_FOR_DELIVERY->DELIVERED."""
    if order.status in {"DELIVERED", "CANCELLED"}:
        return order

    placed = _ensure_utc(order.placed_at)
    now = datetime.now(timezone.utc)
    speed = max(0.1, float(settings.order_sim_speed_multiplier))
    elapsed_sim_minutes = ((now - placed).total_seconds() / 60.0) * speed

    t_accept = 1.0
    t_prepare = 2.0
    t_out = float(max(3, order.prep_minutes))
    t_deliver = float(max(4, order.eta_minutes))

    changed = False
    if elapsed_sim_minutes >= t_accept and order.accepted_at is None:
        order.accepted_at = placed + timedelta(minutes=t_accept / speed)
        order.status = "ACCEPTED"
        changed = True
    if elapsed_sim_minutes >= t_prepare and order.preparing_at is None:
        order.preparing_at = placed + timedelta(minutes=t_prepare / speed)
        order.status = "PREPARING"
        changed = True
    if elapsed_sim_minutes >= t_out and order.out_for_delivery_at is None:
        order.out_for_delivery_at = placed + timedelta(minutes=t_out / speed)
        order.status = "OUT_FOR_DELIVERY"
        changed = True
    if elapsed_sim_minutes >= t_deliver and order.delivered_at is None:
        order.delivered_at = placed + timedelta(minutes=t_deliver / speed)
        order.status = "DELIVERED"
        changed = True

    if changed:
        db.commit()
        db.refresh(order)
    return order


def _serialize_order(order: Order) -> OrderResponse:
    return OrderResponse(
        id=order.id,
        restaurant_id=order.restaurant_id,
        restaurant_name=order.restaurant.name if order.restaurant else order.restaurant_id,
        status=order.status,
        total_amount=order.total_amount,
        prep_minutes=order.prep_minutes,
        travel_minutes=order.travel_minutes,
        eta_minutes=order.eta_minutes,
        delivery_address=order.delivery_address,
        placed_at=_ensure_utc(order.placed_at),
        accepted_at=_opt_utc(order.accepted_at),
        preparing_at=_opt_utc(order.preparing_at),
        out_for_delivery_at=_opt_utc(order.out_for_delivery_at),
        delivered_at=_opt_utc(order.delivered_at),
        cancelled_at=_opt_utc(order.cancelled_at),
        items=[
            OrderItemResponse(
                dish_id=item.dish_id,
                dish_name=item.dish_name,
                quantity=item.quantity,
                unit_price=item.unit_price,
                line_total=item.quantity * item.unit_price,
            )
            for item in order.items
        ],
    )


def track_order(db: Session, user: User, order_id: str) -> OrderResponse:
    """Retrieve and deterministically refresh one order owned by the authenticated user."""
    order = (
        db.query(Order)
        .options(joinedload(Order.items), joinedload(Order.restaurant))
        .filter(Order.id == order_id)
        .first()
    )
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order '{order_id}' not found.",
        )
    if order.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this order.",
        )
    refresh_order_status(db, order)
    return _serialize_order(order)


def list_orders(db: Session, user: User) -> list[OrderResponse]:
    """List all orders belonging to the authenticated user."""
    orders = (
        db.query(Order)
        .options(joinedload(Order.items), joinedload(Order.restaurant))
        .filter(Order.user_id == user.id)
        .order_by(Order.placed_at.desc())
        .all()
    )
    for order in orders:
        refresh_order_status(db, order)
    return [_serialize_order(order) for order in orders]


def cancel_order(db: Session, user: User, order_id: str) -> CancelOrderResponse:
    """Cancel an order owned by the authenticated user if still in PLACED or ACCEPTED stage."""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order '{order_id}' not found.",
        )
    if order.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to cancel this order.",
        )

    refresh_order_status(db, order)
    if order.status == "CANCELLED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Order is already cancelled.",
        )
    if order.status not in CANCELLABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Order cannot be cancelled once it is in '{order.status}' status.",
        )

    now = datetime.now(timezone.utc)
    order.status = "CANCELLED"
    order.cancelled_at = now
    db.commit()

    return CancelOrderResponse(
        id=order.id,
        status=order.status,
        cancelled_at=_ensure_utc(now),
        message=f"Order {order.id} has been cancelled.",
    )
