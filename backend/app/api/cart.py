"""User-scoped shopping cart API routes."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.schemas.cart import CartItemAddRequest, CartItemUpdateRequest, CartResponse
from app.security.auth import get_current_user
from app.services import cart as cart_service

router = APIRouter(prefix="/api/cart", tags=["Cart"])


@router.get("", response_model=CartResponse)
def view_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    """View the authenticated user's cart."""
    cart = cart_service.get_or_create_cart(db, current_user)
    return cart_service.build_cart_response(current_user, cart)


@router.post("/items", response_model=CartResponse)
def add_item_to_cart(
    payload: CartItemAddRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    """Validate guardrails and add a dish to the authenticated user's cart."""
    return cart_service.add_to_cart(
        db=db,
        user=current_user,
        dish_id=payload.dish_id,
        quantity=payload.quantity,
        replace_existing_restaurant=payload.replace_existing_restaurant,
    )


@router.patch("/items/{dish_id}", response_model=CartResponse)
def update_item_in_cart(
    dish_id: str,
    payload: CartItemUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    """Update quantity of a dish in the authenticated user's cart."""
    return cart_service.update_cart_item(db=db, user=current_user, dish_id=dish_id, quantity=payload.quantity)


@router.delete("/items/{dish_id}", response_model=CartResponse)
def remove_item_from_cart(
    dish_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    """Remove a dish from the authenticated user's cart."""
    return cart_service.update_cart_item(db=db, user=current_user, dish_id=dish_id, quantity=0)


@router.delete("", response_model=CartResponse)
def clear_user_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    """Clear all items from the authenticated user's cart."""
    return cart_service.clear_cart(db=db, user=current_user)
