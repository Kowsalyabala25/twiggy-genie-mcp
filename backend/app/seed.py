"""Idempotent dataset seeding utility for restaurants, dishes, and evaluation intents."""

import json
import logging
from pathlib import Path
from sqlalchemy.orm import Session

from app.config import settings
from app.models.dish import Dish
from app.models.restaurant import Restaurant
from app.security.guardrails import normalize_allergens

logger = logging.getLogger(__name__)


def load_intents(dataset_dir: Path | None = None) -> list[dict]:
    """Load the 40 evaluation intents from twiggy_genie_v1/intents.json."""
    base = dataset_dir or settings.resolved_dataset_dir
    intents_path = base / "intents.json"
    with intents_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def seed_database(db: Session, dataset_dir: Path | None = None) -> dict[str, int]:
    """Seed 120 restaurants and 3,000 dishes idempotently, preserving original IDs.

    Returns counts of inserted and total records.
    """
    base = dataset_dir or settings.resolved_dataset_dir
    restaurants_path = base / "restaurants.json"
    dishes_path = base / "dishes.json"

    existing_rest_count = db.query(Restaurant).count()
    existing_dish_count = db.query(Dish).count()

    # Check DB counts before requiring local JSON files so pre-seeded production DBs
    # (e.g., Neon PostgreSQL) boot cleanly even when twiggy_genie_v1/ is not in the deploy image.
    if existing_rest_count == 120 and existing_dish_count == 3000:
        return {
            "restaurants_inserted": 0,
            "dishes_inserted": 0,
            "restaurants_total": existing_rest_count,
            "dishes_total": existing_dish_count,
        }

    if not restaurants_path.exists() or not dishes_path.exists():
        raise FileNotFoundError(
            f"Dataset files not found in {base}. Expected restaurants.json and dishes.json."
        )

    with restaurants_path.open("r", encoding="utf-8") as f:
        restaurants_data = json.load(f)
    with dishes_path.open("r", encoding="utf-8") as f:
        dishes_data = json.load(f)

    existing_rest_ids = {row[0] for row in db.query(Restaurant.id).all()}
    restaurants_inserted = 0
    for item in restaurants_data:
        if item["id"] in existing_rest_ids:
            continue
        db.add(
            Restaurant(
                id=item["id"],
                name=item["name"],
                city=item["city"],
                cuisine=item["cuisine"],
                description=item["description"],
                lat=float(item["lat"]),
                lng=float(item["lng"]),
                rating=float(item["rating"]),
                open_hours=item["open_hours"],
                is_open=bool(item["is_open"]),
                price_band=int(item["price_band"]),
            )
        )
        restaurants_inserted += 1

    db.flush()

    existing_dish_ids = {row[0] for row in db.query(Dish.id).all()}
    dishes_inserted = 0
    for item in dishes_data:
        if item["id"] in existing_dish_ids:
            continue
        db.add(
            Dish(
                id=item["id"],
                restaurant_id=item["restaurant_id"],
                name=item["name"],
                veg_type=item["veg_type"],
                jain_friendly=bool(item["jain_friendly"]),
                spice_level=int(item["spice_level"]),
                allergens=normalize_allergens(item.get("allergens", [])),
                price=int(item["price"]),
                prep_minutes=int(item["prep_minutes"]),
                rating=float(item["rating"]),
            )
        )
        dishes_inserted += 1

    db.commit()

    total_r = db.query(Restaurant).count()
    total_d = db.query(Dish).count()
    logger.info(
        "Database seed complete: inserted %d restaurants, %d dishes (totals: %d restaurants, %d dishes).",
        restaurants_inserted,
        dishes_inserted,
        total_r,
        total_d,
    )
    return {
        "restaurants_inserted": restaurants_inserted,
        "dishes_inserted": dishes_inserted,
        "restaurants_total": total_r,
        "dishes_total": total_d,
    }


if __name__ == "__main__":
    from app.database import Base, SessionLocal, engine

    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    try:
        result = seed_database(session)
        print(json.dumps(result))
    finally:
        session.close()
