import pytest

from app.services.geo import distance_meters


def test_same_point_is_zero() -> None:
    assert distance_meters(12.91, 77.50, 12.91, 77.50) == 0


def test_known_distance() -> None:
    # One thousandth of a degree of latitude is ~111 m everywhere.
    assert distance_meters(12.910, 77.50, 12.911, 77.50) == pytest.approx(111, abs=1)


def test_long_distance() -> None:
    # Bengaluru (MG Road) to Chennai Central, roughly 290 km in a straight line.
    km = distance_meters(12.9756, 77.6067, 13.0827, 80.2707) / 1000
    assert km == pytest.approx(290, abs=10)
