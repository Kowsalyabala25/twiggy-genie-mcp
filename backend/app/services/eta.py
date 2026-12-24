"""Distance and delivery ETA calculation utilities."""

import math


EARTH_RADIUS_KM = 6371.0
# Urban delivery average speed ~15 km/h => 4 minutes per km, minimum 5 min travel buffer
MINUTES_PER_KM = 4.0
MIN_TRAVEL_MINUTES = 5


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Calculate great-circle distance in kilometers between two coordinates."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)

    a = math.sin(d_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return round(EARTH_RADIUS_KM * c, 2)


def compute_travel_minutes(
    rest_lat: float,
    rest_lng: float,
    user_lat: float,
    user_lng: float,
) -> tuple[float, int]:
    """Return (distance_km, travel_minutes) from restaurant to user location."""
    distance_km = haversine_km(rest_lat, rest_lng, user_lat, user_lng)
    travel_minutes = max(MIN_TRAVEL_MINUTES, round(distance_km * MINUTES_PER_KM))
    return distance_km, travel_minutes


def compute_eta_minutes(
    prep_minutes: int,
    rest_lat: float,
    rest_lng: float,
    user_lat: float,
    user_lng: float,
) -> tuple[float, int, int]:
    """Return (distance_km, travel_minutes, total_eta_minutes)."""
    distance_km, travel_minutes = compute_travel_minutes(rest_lat, rest_lng, user_lat, user_lng)
    return distance_km, travel_minutes, prep_minutes + travel_minutes
