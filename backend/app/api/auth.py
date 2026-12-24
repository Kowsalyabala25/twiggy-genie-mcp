"""Authentication, user profile, and mandatory /api/eval/token endpoints."""

import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.schemas.auth import (
    EvalTokenRequest,
    EvalTokenResponse,
    TokenResponse,
    UserLoginRequest,
    UserProfileResponse,
    UserProfileUpdateRequest,
    UserRegisterRequest,
)
from app.security.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.security.guardrails import get_city_coords

router = APIRouter(prefix="/api", tags=["Auth & Eval"])


@router.post("/auth/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Register a new user account and return a Bearer token."""
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    default_lat, default_lng = get_city_coords(payload.city)
    user = User(
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        name=payload.name.strip(),
        address=payload.address.strip(),
        city=payload.city.strip(),
        lat=payload.lat if payload.lat is not None else default_lat,
        lng=payload.lng if payload.lng is not None else default_lng,
        diet=payload.diet,
        allergens=payload.allergens,
        default_budget=payload.default_budget,
        is_eval_user=False,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id)
    return TokenResponse(access_token=token, user=UserProfileResponse.model_validate(user))


@router.post("/auth/login", response_model=TokenResponse)
def login(payload: UserLoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Authenticate an existing user and return a Bearer token."""
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token(user.id)
    return TokenResponse(access_token=token, user=UserProfileResponse.model_validate(user))


@router.get("/auth/me", response_model=UserProfileResponse)
def get_me(current_user: User = Depends(get_current_user)) -> UserProfileResponse:
    """Return the authenticated user's profile."""
    return UserProfileResponse.model_validate(current_user)


@router.patch("/auth/me", response_model=UserProfileResponse)
def update_me(
    payload: UserProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    """Update the authenticated user's profile fields."""
    if payload.name is not None:
        current_user.name = payload.name.strip()
    if payload.address is not None:
        current_user.address = payload.address.strip()
    if payload.city is not None:
        current_user.city = payload.city.strip()
        if payload.lat is None and payload.lng is None:
            current_user.lat, current_user.lng = get_city_coords(current_user.city)
    if payload.lat is not None:
        current_user.lat = payload.lat
    if payload.lng is not None:
        current_user.lng = payload.lng
    if payload.diet is not None:
        current_user.diet = payload.diet
    if payload.allergens is not None:
        current_user.allergens = payload.allergens
    if payload.default_budget is not None:
        current_user.default_budget = payload.default_budget

    db.commit()
    db.refresh(current_user)
    return UserProfileResponse.model_validate(current_user)


@router.post("/eval/token", response_model=EvalTokenResponse, status_code=status.HTTP_201_CREATED)
def create_eval_token(payload: EvalTokenRequest, db: Session = Depends(get_db)) -> EvalTokenResponse:
    """Mandatory evaluation endpoint: creates a fresh isolated user and returns a Bearer token."""
    uid = uuid.uuid4().hex[:12]
    lat, lng = get_city_coords(payload.city)
    user = User(
        email=f"eval-{uid}@twiggy.local",
        password_hash=hash_password(uuid.uuid4().hex),
        name=f"Eval User {uid[:6]}",
        address=f"100 MG Road, {payload.city.strip()}",
        city=payload.city.strip(),
        lat=lat,
        lng=lng,
        diet=payload.diet,
        allergens=payload.allergens,
        default_budget=payload.budget,
        is_eval_user=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id)
    return EvalTokenResponse(token=token)
