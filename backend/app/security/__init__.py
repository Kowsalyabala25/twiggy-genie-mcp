"""Security utilities package."""

from app.security.auth import (
    authenticate_token,
    create_access_token,
    decode_access_token,
    get_current_user,
    get_optional_user,
    hash_password,
    verify_password,
)
from app.security.guardrails import (
    CITY_COORDINATES,
    HIGH_VALUE_THRESHOLD,
    SUPPORTED_DIETS,
    compute_cart_hash,
    find_allergen_conflicts,
    get_city_coords,
    is_dish_allowed_for_diet,
    normalize_allergens,
    normalize_diet,
    validate_dish_for_user,
)

__all__ = [
    "hash_password",
    "verify_password",
    "create_access_token",
    "decode_access_token",
    "authenticate_token",
    "get_current_user",
    "get_optional_user",
    "CITY_COORDINATES",
    "HIGH_VALUE_THRESHOLD",
    "SUPPORTED_DIETS",
    "normalize_diet",
    "normalize_allergens",
    "get_city_coords",
    "is_dish_allowed_for_diet",
    "find_allergen_conflicts",
    "validate_dish_for_user",
    "compute_cart_hash",
]
