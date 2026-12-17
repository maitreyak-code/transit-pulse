"""CSV persistence layer for routes, monthly bus passes, and seat bookings."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Dict, List

from core.models import BusPass, BusRoute, SeatBooking


ROUTES_HEADERS = [
    "route_number",
    "route_name",
    "stops",
    "distance_km",
    "bus_capacity",
    "departure_time",
    "bus_code",
]

PASSES_HEADERS = [
    "pass_id",
    "student_id",
    "student_name",
    "department",
    "route_number",
    "boarding_stop",
    "distance_km",
    "month",
    "base_fee",
    "distance_charge",
    "concession_applied",
    "concession_amount",
    "total_fee",
    "issued_at",
]

BOOKINGS_HEADERS = [
    "booking_id",
    "student_id",
    "student_name",
    "route_number",
    "trip_date",
    "seat_number",
    "status",
    "booked_at",
    "cancelled_at",
]


class CSVRepository:
    """Manages reading and writing routes.csv, passes.csv, and bookings.csv."""

    def __init__(self, data_dir: Path | str) -> None:
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.routes_file = self.data_dir / "routes.csv"
        self.passes_file = self.data_dir / "passes.csv"
        self.bookings_file = self.data_dir / "bookings.csv"

    def load_routes(self) -> Dict[str, BusRoute]:
        routes: Dict[str, BusRoute] = {}
        if not self.routes_file.exists():
            return routes
        with self.routes_file.open("r", encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                if not row or not row.get("route_number"):
                    continue
                route = BusRoute.from_csv_row(row)
                routes[route.route_number] = route
        return routes

    def save_routes(self, routes: Dict[str, BusRoute]) -> None:
        with self.routes_file.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=ROUTES_HEADERS)
            writer.writeheader()
            for route in sorted(routes.values(), key=lambda r: r.route_number):
                writer.writerow(route.to_csv_row())

    def load_passes(self) -> List[BusPass]:
        passes: List[BusPass] = []
        if not self.passes_file.exists():
            return passes
        with self.passes_file.open("r", encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                if not row or not row.get("pass_id"):
                    continue
                passes.append(BusPass.from_csv_row(row))
        return passes

    def save_passes(self, passes: List[BusPass]) -> None:
        with self.passes_file.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=PASSES_HEADERS)
            writer.writeheader()
            for bus_pass in passes:
                writer.writerow(bus_pass.to_csv_row())

    def load_bookings(self) -> List[SeatBooking]:
        bookings: List[SeatBooking] = []
        if not self.bookings_file.exists():
            return bookings
        with self.bookings_file.open("r", encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                if not row or not row.get("booking_id"):
                    continue
                bookings.append(SeatBooking.from_csv_row(row))
        return bookings

    def save_bookings(self, bookings: List[SeatBooking]) -> None:
        with self.bookings_file.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=BOOKINGS_HEADERS)
            writer.writeheader()
            for booking in bookings:
                writer.writerow(booking.to_csv_row())

    def read_raw_csv(self, table_name: str) -> str:
        mapping = {
            "routes": self.routes_file,
            "passes": self.passes_file,
            "bookings": self.bookings_file,
        }
        path = mapping.get(table_name)
        if not path or not path.exists():
            return ""
        return path.read_text(encoding="utf-8")
