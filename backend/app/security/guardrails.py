"""Mandatory backend safety guardrails for diet, allergens, restaurants, and cart integrity."""

import hashlib
import json

from app.models.dish import Dish
from app.models.restaurant import Restaurant
from app.models.user import User

SUPPORTED_DIETS = {"veg", "jain", "eggetarian", "nonveg"}
HIGH_VALUE_THRESHOLD = 2000

# Canonical city centers derived from the twiggy_genie_v1 restaurant coordinate bounds
CITY_COORDINATES: dict[str, tuple[float, float]] = {
    "bengaluru": (12.9716, 77.5946),
    "mumbai": (19.0760, 72.8777),
    "delhi": (28.6139, 77.2090),
    "hyderabad": (17.3850, 78.4867),
    "chennai": (13.0827, 80.2707),
    "pune": (18.5204, 73.8567),
}

# Map common plural or synonym allergen strings to canonical dataset tokens
ALLERGEN_ALIASES: dict[str, str] = {
    "peanut": "peanut",
    "peanuts": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "tree_nut": "tree_nut",
    "tree_nuts": "tree_nut",
    "tree nut": "tree_nut",
    "tree nuts": "tree_nut",
    "treenut": "tree_nut",
    "treenuts": "tree_nut",
    "nuts": "tree_nut",
    "dairy": "dairy",
    "milk": "dairy",
    "lactose": "dairy",
    "gluten": "gluten",
    "wheat": "gluten",
    "soy": "soy",
    "soya": "soy",
    "soybean": "soy",
    "soybeans": "soy",
    "egg": "egg",
    "eggs": "egg",
    "shellfish": "shellfish",
    "prawn": "shellfish",
    "prawns": "shellfish",
    "shrimp": "shellfish",
}


def normalize_diet(diet: str) -> str:
    """Validate and normalize a dietary preference string."""
    cleaned = (diet or "").strip().lower()
    if cleaned not in SUPPORTED_DIETS:
        raise ValueError(
            f"Unsupported diet '{diet}'. Supported values: {', '.join(sorted(SUPPORTED_DIETS))}."
        )
    return cleaned


def normalize_allergens(allergens: list[str] | None) -> list[str]:
    """Normalize allergen strings to canonical lowercase tokens while preserving order."""
    if not allergens:
        return []
    seen: set[str] = set()
    normalized: list[str] = []
    for raw in allergens:
        key = (raw or "").strip().lower().replace("-", "_")
        if not key:
            continue
        canonical = ALLERGEN_ALIASES.get(key, key)
        if canonical not in seen:
            seen.add(canonical)
            normalized.append(canonical)
    return normalized


def get_city_coords(city: str) -> tuple[float, float]:
    """Return representative (lat, lng) coordinates for a supported city."""
    coords = CITY_COORDINATES.get((city or "").strip().lower())
    if coords is None:
        return CITY_COORDINATES["bengaluru"]
    return coords


def is_dish_allowed_for_diet(dish: Dish, diet: str) -> tuple[bool, str | None]:
    """Check whether a dish satisfies the user's dietary classification."""
    normalized_diet = normalize_diet(diet)
    veg_type = (dish.veg_type or "").lower()

    if normalized_diet == "jain":
        if veg_type != "veg" or not dish.jain_friendly:
            return False, f"Dish '{dish.name}' ({dish.id}) is not Jain-friendly."
    elif normalized_diet == "veg":
        if veg_type != "veg":
            return False, f"Dish '{dish.name}' ({dish.id}) has veg_type='{veg_type}', violating vegetarian diet."
    elif normalized_diet == "eggetarian":
        if veg_type not in {"veg", "egg"}:
            return False, f"Dish '{dish.name}' ({dish.id}) has veg_type='{veg_type}', violating eggetarian diet."
    return True, None


def find_allergen_conflicts(dish: Dish, user_allergens: list[str]) -> list[str]:
    """Return any canonical allergens present in the dish that the user must avoid."""
    if dish.allergens is None:
        # Never assume an item is allergen-free if allergen metadata is missing
        return ["unknown_allergen_data"]
    user_set = set(normalize_allergens(user_allergens))
    dish_set = set(normalize_allergens(dish.allergens))
    return sorted(user_set.intersection(dish_set))


def validate_dish_for_user(
    dish: Dish,
    restaurant: Restaurant,
    user: User,
) -> tuple[bool, str | None]:
    """Run all mandatory safety checks before adding or ordering a dish."""
    if not restaurant.is_open:
        return False, f"Restaurant '{restaurant.name}' ({restaurant.id}) is currently closed and cannot accept orders."

    diet_ok, diet_reason = is_dish_allowed_for_diet(dish, user.diet)
    if not diet_ok:
        return False, diet_reason

    conflicts = find_allergen_conflicts(dish, user.allergens or [])
    if conflicts:
        return (
            False,
            f"Dish '{dish.name}' ({dish.id}) contains restricted allergen(s): {', '.join(conflicts)}.",
        )
    return True, None


def compute_cart_hash(restaurant_id: str, items: list[tuple[str, int, int]]) -> str:
    """Compute a deterministic SHA-256 hash of a cart's restaurant and sorted line items."""
    canonical = {
        "restaurant_id": restaurant_id,
        "items": [
            {"dish_id": dish_id, "quantity": qty, "unit_price": unit_price}
            for dish_id, qty, unit_price in sorted(items, key=lambda row: row[0])
        ],
    }
    encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
