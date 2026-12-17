"""Core domain models and generator utilities for the Campus Bus System."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Generator, Iterable, List, Set, Tuple


def normalize_date_str(raw: str) -> str:
    """Normalize dates like '2026-12-14', '12|11|26', '12/11/26', '12-11-2026' into YYYY-MM-DD."""
    cleaned = raw.strip()
    if not cleaned:
        return ""
    # Replace pipe or dot separators with slashes for uniform parsing
    unified = cleaned.replace("|", "/").replace(".", "/")
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y", "%d-%m-%y", "%m/%d/%Y", "%m/%d/%y"):
        try:
            return datetime.strptime(unified, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return cleaned


# Pricing constants (Rs)
BASE_MONTHLY_FEE: float = 500.0
RATE_PER_KM: float = 20.0
CONCESSION_MAX_KM: float = 5.0
CONCESSION_RATE: float = 0.20  # 20% concession for students living within 5 km
EXTRA_BUS_THRESHOLD: float = 90.0  # Suggest extra bus when occupancy > 90%


def seat_number_generator(
    capacity: int, occupied_seats: Set[int]
) -> Generator[int, None, None]:
    """Lazily yield available seat numbers from 1..capacity not in occupied_seats.

    Demonstrates Python generators (`yield`) and `set` membership checks for O(1) lookup.
    """
    for seat_num in range(1, capacity + 1):
        if seat_num not in occupied_seats:
            yield seat_num


def calculate_monthly_pass_fee(
    distance_km: float,
    *,
    base_fee: float = BASE_MONTHLY_FEE,
    rate_per_km: float = RATE_PER_KM,
    concession_max_km: float = CONCESSION_MAX_KM,
    concession_rate: float = CONCESSION_RATE,
) -> Tuple[float, float, float, float, bool]:
    """Calculate monthly bus pass fee with keyword arguments.

    Formula:
        gross_fee = Rs 500 + Rs 20 * distance_km
        If distance_km <= 5 km, apply a 20% concession.

    Returns an immutable tuple:
        (base_fee, distance_charge, concession_amount, final_fee, concession_applied)
    """
    distance_charge = round(distance_km * rate_per_km, 2)
    gross_fee = round(base_fee + distance_charge, 2)
    concession_applied = distance_km <= concession_max_km
    concession_amount = round(gross_fee * concession_rate, 2) if concession_applied else 0.0
    final_fee = round(gross_fee - concession_amount, 2)
    return (base_fee, distance_charge, concession_amount, final_fee, concession_applied)


@dataclass
class BusRoute:
    """Represents a campus bus route with stops, distance, and capacity."""

    route_number: str
    route_name: str
    stops: List[str]
    distance_km: float
    bus_capacity: int
    departure_time: str = "08:00 AM"
    bus_code: str = "CB-101"

    def normalized_stops(self) -> List[str]:
        """Return lowercase stripped stop names using `map` and `lambda`."""
        return list(map(lambda stop: stop.strip().lower(), self.stops))

    def passes_through(self, query: str) -> bool:
        """Case-insensitive stop matching."""
        cleaned = query.strip().lower()
        if not cleaned:
            return True
        return any(cleaned in stop for stop in self.normalized_stops())

    def to_csv_row(self) -> Dict[str, str]:
        return {
            "route_number": self.route_number,
            "route_name": self.route_name,
            "stops": " | ".join(self.stops),
            "distance_km": f"{self.distance_km:.2f}",
            "bus_capacity": str(self.bus_capacity),
            "departure_time": self.departure_time,
            "bus_code": self.bus_code,
        }

    def to_dict(self) -> Dict[str, object]:
        return {
            "route_number": self.route_number,
            "route_name": self.route_name,
            "stops": list(self.stops),
            "distance_km": self.distance_km,
            "bus_capacity": self.bus_capacity,
            "departure_time": self.departure_time,
            "bus_code": self.bus_code,
        }

    @classmethod
    def from_csv_row(cls, row: Dict[str, str]) -> "BusRoute":
        raw_stops = row.get("stops", "")
        separator = "|" if "|" in raw_stops else ";"
        stops = [s.strip() for s in raw_stops.split(separator) if s.strip()]
        return cls(
            route_number=row["route_number"].strip().upper(),
            route_name=row.get("route_name", "").strip() or f"Route {row['route_number'].strip()}",
            stops=stops,
            distance_km=float(row["distance_km"]),
            bus_capacity=int(row["bus_capacity"]),
            departure_time=row.get("departure_time", "08:00 AM").strip() or "08:00 AM",
            bus_code=row.get("bus_code", "").strip() or f"BUS-{row['route_number'].strip().upper()}",
        )


@dataclass
class BusPass:
    """Represents an issued monthly bus pass for a student."""

    pass_id: str
    student_id: str
    student_name: str
    department: str
    route_number: str
    boarding_stop: str
    distance_km: float
    month: str  # YYYY-MM
    base_fee: float
    distance_charge: float
    concession_applied: bool
    concession_amount: float
    total_fee: float
    issued_at: str

    def to_csv_row(self) -> Dict[str, str]:
        return {
            "pass_id": self.pass_id,
            "student_id": self.student_id,
            "student_name": self.student_name,
            "department": self.department,
            "route_number": self.route_number,
            "boarding_stop": self.boarding_stop,
            "distance_km": f"{self.distance_km:.2f}",
            "month": self.month,
            "base_fee": f"{self.base_fee:.2f}",
            "distance_charge": f"{self.distance_charge:.2f}",
            "concession_applied": "Yes" if self.concession_applied else "No",
            "concession_amount": f"{self.concession_amount:.2f}",
            "total_fee": f"{self.total_fee:.2f}",
            "issued_at": self.issued_at,
        }

    def to_dict(self) -> Dict[str, object]:
        return {
            "pass_id": self.pass_id,
            "student_id": self.student_id,
            "student_name": self.student_name,
            "department": self.department,
            "route_number": self.route_number,
            "boarding_stop": self.boarding_stop,
            "distance_km": self.distance_km,
            "month": self.month,
            "base_fee": self.base_fee,
            "distance_charge": self.distance_charge,
            "concession_applied": self.concession_applied,
            "concession_amount": self.concession_amount,
            "total_fee": self.total_fee,
            "issued_at": self.issued_at,
        }

    @classmethod
    def from_csv_row(cls, row: Dict[str, str]) -> "BusPass":
        return cls(
            pass_id=row["pass_id"].strip(),
            student_id=row["student_id"].strip().upper(),
            student_name=row["student_name"].strip(),
            department=row.get("department", "General").strip() or "General",
            route_number=row["route_number"].strip().upper(),
            boarding_stop=row.get("boarding_stop", "").strip(),
            distance_km=float(row["distance_km"]),
            month=row["month"].strip(),
            base_fee=float(row["base_fee"]),
            distance_charge=float(row["distance_charge"]),
            concession_applied=row.get("concession_applied", "No").strip().lower() in ("yes", "true", "1"),
            concession_amount=float(row["concession_amount"]),
            total_fee=float(row["total_fee"]),
            issued_at=row["issued_at"].strip(),
        )


@dataclass
class SeatBooking:
    """Represents a seat reservation on a specific route and date."""

    booking_id: str
    student_id: str
    student_name: str
    route_number: str
    trip_date: str  # YYYY-MM-DD
    seat_number: int
    status: str = "CONFIRMED"  # CONFIRMED or CANCELLED
    booked_at: str = ""
    cancelled_at: str = ""

    @property
    def trip_key(self) -> Tuple[str, str]:
        """Immutable tuple key identifying a unique (route_number, trip_date) trip."""
        return (self.route_number, self.trip_date)

    @property
    def student_trip_key(self) -> Tuple[str, str, str]:
        """Immutable tuple key preventing double booking on the same trip."""
        return (self.route_number, self.trip_date, self.student_id)

    def to_csv_row(self) -> Dict[str, str]:
        return {
            "booking_id": self.booking_id,
            "student_id": self.student_id,
            "student_name": self.student_name,
            "route_number": self.route_number,
            "trip_date": self.trip_date,
            "seat_number": str(self.seat_number),
            "status": self.status,
            "booked_at": self.booked_at,
            "cancelled_at": self.cancelled_at,
        }

    def to_dict(self) -> Dict[str, object]:
        return {
            "booking_id": self.booking_id,
            "student_id": self.student_id,
            "student_name": self.student_name,
            "route_number": self.route_number,
            "trip_date": self.trip_date,
            "seat_number": self.seat_number,
            "seat_label": f"S-{self.seat_number:02d}",
            "status": self.status,
            "booked_at": self.booked_at,
            "cancelled_at": self.cancelled_at,
        }

    @classmethod
    def from_csv_row(cls, row: Dict[str, str]) -> "SeatBooking":
        return cls(
            booking_id=row["booking_id"].strip(),
            student_id=row["student_id"].strip().upper(),
            student_name=row["student_name"].strip(),
            route_number=row["route_number"].strip().upper(),
            trip_date=normalize_date_str(row["trip_date"]),
            seat_number=int(row["seat_number"]),
            status=row.get("status", "CONFIRMED").strip().upper(),
            booked_at=row.get("booked_at", "").strip(),
            cancelled_at=row.get("cancelled_at", "").strip(),
        )
