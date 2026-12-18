from dataclasses import dataclass
from math import asin, cos, radians, sin, sqrt

from app.models.enums import TripDirection
from app.models.route import Route

EARTH_RADIUS_METERS = 6_371_000


def distance_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle (haversine) distance between two points, in meters."""
    phi1, phi2 = radians(lat1), radians(lat2)
    d_phi = radians(lat2 - lat1)
    d_lambda = radians(lon2 - lon1)
    a = sin(d_phi / 2) ** 2 + cos(phi1) * cos(phi2) * sin(d_lambda / 2) ** 2
    return 2 * EARTH_RADIUS_METERS * asin(sqrt(a))


@dataclass(frozen=True)
class PickupPoint:
    name: str
    latitude: float
    longitude: float
    radius_meters: int


def pickup_point(route: Route, direction: str) -> PickupPoint:
    """Where the cab picks people up for this direction of travel."""
    if direction == TripDirection.OFFICE_TO_METRO:
        return PickupPoint(
            route.destination_name,
            route.destination_latitude,
            route.destination_longitude,
            route.geofence_radius_meters,
        )
    return PickupPoint(
        route.pickup_name,
        route.pickup_latitude,
        route.pickup_longitude,
        route.geofence_radius_meters,
    )
