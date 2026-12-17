"""Business logic engine for the Campus Bus Pass & Seat Booking System.

Explicitly demonstrates:
- Strings, lists, tuples, dictionaries, sets
- Functions with keyword arguments
- Generators (`seat_number_generator` with `yield`)
- Functional tools (`lambda`, `map`, `filter`)
- CSV file handling via `CSVRepository`
- Classes and custom exception handling
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from core.exceptions import (
    BookingNotFoundError,
    BusFullError,
    DoubleBookingError,
    RouteNotFoundError,
    ValidationError,
)
from core.models import (
    EXTRA_BUS_THRESHOLD,
    BusPass,
    BusRoute,
    SeatBooking,
    calculate_monthly_pass_fee,
    normalize_date_str,
    seat_number_generator,
)
from core.storage import CSVRepository


class TransitManager:
    """Central service managing routes, monthly bus passes, seat bookings, and analytics."""

    def __init__(self, data_dir: Path | str, seed_if_empty: bool = True) -> None:
        self.repo = CSVRepository(data_dir)
        self.routes: Dict[str, BusRoute] = self.repo.load_routes()
        self.passes: List[BusPass] = self.repo.load_passes()
        self.bookings: List[SeatBooking] = self.repo.load_bookings()

        if seed_if_empty and not self.routes:
            self._seed_demo_data()
        self._csv_signature = self._get_csv_signature()

    def _get_csv_signature(self) -> Tuple[Tuple[int, int], ...]:
        sig = []
        for path in (self.repo.routes_file, self.repo.passes_file, self.repo.bookings_file):
            if path.exists():
                st = path.stat()
                sig.append((st.st_mtime_ns, st.st_size))
            else:
                sig.append((0, 0))
        return tuple(sig)

    def reload_if_changed(self) -> bool:
        """Reload routes, passes, and bookings from disk if any CSV was modified externally."""
        current = self._get_csv_signature()
        if current != self._csv_signature:
            self.routes = self.repo.load_routes()
            self.passes = self.repo.load_passes()
            self.bookings = self.repo.load_bookings()
            self._csv_signature = current
            return True
        return False

    # ------------------------------------------------------------------
    # Route Management (Req 1 & Req 6)
    # ------------------------------------------------------------------
    def add_route(
        self,
        *,
        route_number: str,
        route_name: str,
        stops: List[str],
        distance_km: float,
        bus_capacity: int,
        departure_time: str = "08:00 AM",
        bus_code: str = "",
    ) -> BusRoute:
        """Create or update a campus bus route and persist to routes.csv."""
        code = route_number.strip().upper()
        cleaned_stops = list(
            filter(lambda s: bool(s), map(lambda s: s.strip(), stops))
        )

        if not code:
            raise ValidationError("Route number is required.")
        if not cleaned_stops or len(cleaned_stops) < 2:
            raise ValidationError("A route must include at least 2 stops.")
        if distance_km <= 0:
            raise ValidationError("Distance (km) must be greater than 0.")
        if bus_capacity <= 0 or bus_capacity > 120:
            raise ValidationError("Bus capacity must be between 1 and 120 seats.")

        route = BusRoute(
            route_number=code,
            route_name=route_name.strip() or f"Route {code}",
            stops=cleaned_stops,
            distance_km=round(float(distance_km), 2),
            bus_capacity=int(bus_capacity),
            departure_time=departure_time.strip() or "08:00 AM",
            bus_code=bus_code.strip().upper() or f"CB-{code}",
        )
        self.routes[code] = route
        self.repo.save_routes(self.routes)
        return route

    def get_route(self, route_number: str) -> BusRoute:
        key = route_number.strip().upper()
        if key not in self.routes:
            raise RouteNotFoundError(f"Route '{key}' was not found.")
        return self.routes[key]

    def list_routes(self) -> List[BusRoute]:
        return sorted(self.routes.values(), key=lambda r: r.route_number)

    def get_all_unique_stops(self) -> List[str]:
        """Return sorted unique stops across all routes using a Python `set`."""
        unique_stops: Set[str] = set()
        for route in self.routes.values():
            unique_stops.update(route.stops)
        return sorted(unique_stops)

    def search_routes_by_stop(self, stop_query: str) -> List[BusRoute]:
        """Case-insensitive search for routes passing through a stop using `filter` + `lambda`."""
        query = stop_query.strip().lower()
        if not query:
            return self.list_routes()
        matched = list(
            filter(
                lambda route: any(query in stop for stop in route.normalized_stops()),
                self.routes.values(),
            )
        )
        return sorted(matched, key=lambda r: r.route_number)

    def dispatch_extra_bus(self, route_number: str, extra_seats: int = 20) -> BusRoute:
        """Increase route capacity when occupancy exceeds 90% (Extra Bus Dispatch action)."""
        route = self.get_route(route_number)
        if extra_seats <= 0:
            raise ValidationError("Extra bus capacity must be positive.")
        route.bus_capacity += extra_seats
        if "+EXTRA" not in route.bus_code:
            route.bus_code = f"{route.bus_code}+EXTRA"
        self.repo.save_routes(self.routes)
        return route

    # ------------------------------------------------------------------
    # Monthly Bus Pass Issuance (Req 2 & Req 8)
    # ------------------------------------------------------------------
    def issue_monthly_pass(
        self,
        *,
        student_id: str,
        student_name: str,
        route_number: str,
        distance_km: Optional[float] = None,
        month: Optional[str] = None,
        department: str = "Computer Science",
        boarding_stop: str = "",
    ) -> BusPass:
        """Issue a monthly bus pass with automatic 20% concession for <= 5 km."""
        sid = student_id.strip().upper()
        sname = student_name.strip()
        if not sid:
            raise ValidationError("Student ID is required.")
        if not sname:
            raise ValidationError("Student name is required.")

        route = self.get_route(route_number)
        dist = route.distance_km if distance_km is None else float(distance_km)
        if dist <= 0:
            raise ValidationError("Distance must be greater than 0 km.")

        target_month = (month or date.today().strftime("%Y-%m")).strip()
        base_fee, dist_charge, concession_amt, total_fee, concession_applied = (
            calculate_monthly_pass_fee(dist)
        )

        pass_id = f"BP-{target_month.replace('-', '')}-{len(self.passes) + 1:04d}"
        bus_pass = BusPass(
            pass_id=pass_id,
            student_id=sid,
            student_name=sname,
            department=department.strip() or "General",
            route_number=route.route_number,
            boarding_stop=boarding_stop.strip() or route.stops[0],
            distance_km=round(dist, 2),
            month=target_month,
            base_fee=base_fee,
            distance_charge=dist_charge,
            concession_applied=concession_applied,
            concession_amount=concession_amt,
            total_fee=total_fee,
            issued_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        )
        self.passes.append(bus_pass)
        self.repo.save_passes(self.passes)
        return bus_pass

    def list_passes(self, month: Optional[str] = None) -> List[BusPass]:
        if not month:
            return list(reversed(self.passes))
        return list(
            reversed(list(filter(lambda p: p.month == month.strip(), self.passes)))
        )

    # ------------------------------------------------------------------
    # Seat Booking & Cancellation (Req 3, Req 4, Req 5)
    # ------------------------------------------------------------------
    def _active_bookings(self) -> List[SeatBooking]:
        """Return confirmed bookings using `filter` + `lambda`."""
        return list(filter(lambda b: b.status == "CONFIRMED", self.bookings))

    def get_occupied_seats(self, route_number: str, trip_date: str) -> Set[int]:
        """Return a set of occupied seat numbers for a given (route_number, trip_date) trip."""
        rnum = route_number.strip().upper()
        tdate = normalize_date_str(trip_date)
        return {
            b.seat_number
            for b in self._active_bookings()
            if b.trip_key == (rnum, tdate)
        }

    def get_available_trip_dates(self) -> List[Dict[str, object]]:
        """Return all dates that have active bookings, sorted newest first."""
        counts: Dict[str, int] = {}
        for b in self._active_bookings():
            counts[b.trip_date] = counts.get(b.trip_date, 0) + 1
        return [
            {"date": d, "bookings": c}
            for d, c in sorted(counts.items(), key=lambda x: x[0], reverse=True)
        ]

    def get_default_trip_date(self) -> str:
        """Pick today's date if it has active bookings, otherwise the most recent date with bookings."""
        today_str = date.today().isoformat()
        available = self.get_available_trip_dates()
        if any(item["date"] == today_str for item in available):
            return today_str
        if available:
            # Prefer the date with the most bookings (or newest) so charts are never empty
            best = max(available, key=lambda x: (int(x["bookings"]), str(x["date"])))
            return str(best["date"])
        return today_str

    def reset_demo_data(self) -> None:
        """Clear and re-seed realistic demo routes, passes, and bookings for today's date."""
        self.routes = {}
        self.passes = []
        self.bookings = []
        self._seed_demo_data()
        self._csv_signature = self._get_csv_signature()

    def get_next_available_seat(self, route_number: str, trip_date: str) -> Optional[int]:
        """Peek at the next seat number from `seat_number_generator`."""
        route = self.get_route(route_number)
        occupied = self.get_occupied_seats(route.route_number, trip_date)
        gen = seat_number_generator(route.bus_capacity, occupied)
        return next(gen, None)

    def book_seat(
        self,
        *,
        student_id: str,
        student_name: str,
        route_number: str,
        trip_date: str,
    ) -> SeatBooking:
        """Book a seat using `seat_number_generator` while preventing double booking."""
        sid = student_id.strip().upper()
        sname = student_name.strip()
        tdate = normalize_date_str(trip_date)

        if not sid:
            raise ValidationError("Student ID is required.")
        if not sname:
            raise ValidationError("Student name is required.")
        if not tdate:
            raise ValidationError("Trip date (YYYY-MM-DD) is required.")

        route = self.get_route(route_number)

        # Build set of (route_number, trip_date, student_id) to prevent double booking (Req 4)
        active_student_trips: Set[Tuple[str, str, str]] = {
            b.student_trip_key for b in self._active_bookings()
        }
        candidate_key = (route.route_number, tdate, sid)
        if candidate_key in active_student_trips:
            raise DoubleBookingError(
                f"Student '{sid}' already holds a confirmed seat on route "
                f"{route.route_number} for {tdate}."
            )

        # Assign seat from seat_number_generator (Req 3)
        occupied_seats = self.get_occupied_seats(route.route_number, tdate)
        generator = seat_number_generator(route.bus_capacity, occupied_seats)
        try:
            assigned_seat = next(generator)
        except StopIteration as exc:
            raise BusFullError(
                f"Route {route.route_number} on {tdate} is fully booked "
                f"({route.bus_capacity}/{route.bus_capacity} seats occupied)."
            ) from exc

        booking_id = f"BK-{tdate.replace('-', '')}-{len(self.bookings) + 1:04d}"
        booking = SeatBooking(
            booking_id=booking_id,
            student_id=sid,
            student_name=sname,
            route_number=route.route_number,
            trip_date=tdate,
            seat_number=assigned_seat,
            status="CONFIRMED",
            booked_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            cancelled_at="",
        )
        self.bookings.append(booking)
        self.repo.save_bookings(self.bookings)
        return booking

    def cancel_booking(self, booking_id: str) -> SeatBooking:
        """Cancel a confirmed booking and free its seat for future bookings (Req 5)."""
        bid = booking_id.strip().upper()
        for booking in self.bookings:
            if booking.booking_id.upper() == bid:
                if booking.status == "CANCELLED":
                    raise ValidationError(f"Booking '{bid}' is already cancelled.")
                booking.status = "CANCELLED"
                booking.cancelled_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                self.repo.save_bookings(self.bookings)
                return booking
        raise BookingNotFoundError(f"Booking '{bid}' was not found.")

    def list_bookings(
        self,
        *,
        route_number: Optional[str] = None,
        trip_date: Optional[str] = None,
        status: Optional[str] = None,
    ) -> List[SeatBooking]:
        items = self.bookings
        if route_number:
            rnum = route_number.strip().upper()
            items = list(filter(lambda b: b.route_number == rnum, items))
        if trip_date:
            tdate = trip_date.strip()
            items = list(filter(lambda b: b.trip_date == tdate, items))
        if status:
            st = status.strip().upper()
            items = list(filter(lambda b: b.status == st, items))
        return list(reversed(items))

    def get_seat_map(self, route_number: str, trip_date: str) -> Dict[str, object]:
        """Return detailed seat-by-seat cabin layout for the interactive bus map."""
        route = self.get_route(route_number)
        active = list(
            filter(
                lambda b: b.status == "CONFIRMED"
                and b.route_number == route.route_number
                and b.trip_date == trip_date.strip(),
                self.bookings,
            )
        )
        by_seat: Dict[int, SeatBooking] = {b.seat_number: b for b in active}
        next_seat = self.get_next_available_seat(route.route_number, trip_date)

        seats = []
        for seat_num in range(1, route.bus_capacity + 1):
            booking = by_seat.get(seat_num)
            seats.append(
                {
                    "seat_number": seat_num,
                    "seat_label": f"S-{seat_num:02d}",
                    "occupied": booking is not None,
                    "is_next_generated": seat_num == next_seat,
                    "booking_id": booking.booking_id if booking else None,
                    "student_id": booking.student_id if booking else None,
                    "student_name": booking.student_name if booking else None,
                }
            )

        booked_count = len(active)
        occupancy_pct = round((booked_count / route.bus_capacity) * 100, 1)
        return {
            "route": route.to_dict(),
            "trip_date": trip_date,
            "booked_count": booked_count,
            "available_count": route.bus_capacity - booked_count,
            "capacity": route.bus_capacity,
            "occupancy_pct": occupancy_pct,
            "is_full": booked_count >= route.bus_capacity,
            "needs_extra_bus": occupancy_pct > EXTRA_BUS_THRESHOLD,
            "next_generated_seat": next_seat,
            "seats": seats,
        }

    # ------------------------------------------------------------------
    # Occupancy, Fully Booked Trips & Extra Bus Suggestions (Req 7 & Ext)
    # ------------------------------------------------------------------
    def get_trip_occupancy(self, trip_date: Optional[str] = None) -> List[Dict[str, object]]:
        """Compute occupancy for every trip (or every route on a given date)."""
        filter_date = None if trip_date in (None, "", "ALL") else normalize_date_str(trip_date)
        active = self._active_bookings()
        counts_by_trip: Dict[Tuple[str, str], int] = {}

        for booking in active:
            if filter_date and booking.trip_date != filter_date:
                continue
            counts_by_trip[booking.trip_key] = counts_by_trip.get(booking.trip_key, 0) + 1

        # If a specific date is requested, include routes with 0 bookings too
        if filter_date:
            for rnum in self.routes:
                counts_by_trip.setdefault((rnum, filter_date), 0)
        elif not counts_by_trip:
            today_str = date.today().isoformat()
            for rnum in self.routes:
                counts_by_trip[(rnum, today_str)] = 0

        def build_row(item: Tuple[Tuple[str, str], int]) -> Dict[str, object]:
            (rnum, tdate), booked = item
            route = self.routes.get(rnum)
            capacity = route.bus_capacity if route else 40
            pct = round((booked / capacity) * 100, 1) if capacity else 0.0
            return {
                "route_number": rnum,
                "route_name": route.route_name if route else rnum,
                "trip_date": tdate,
                "booked": booked,
                "capacity": capacity,
                "available": max(0, capacity - booked),
                "occupancy_pct": pct,
                "is_full": booked >= capacity,
                "needs_extra_bus": pct > EXTRA_BUS_THRESHOLD,
                "suggestion": (
                    "Deploy Extra Bus (>90% occupancy)"
                    if pct > EXTRA_BUS_THRESHOLD
                    else ("High Demand" if pct >= 70.0 else "Normal")
                ),
            }

        rows = list(map(build_row, counts_by_trip.items()))
        return sorted(rows, key=lambda r: (r["trip_date"], -float(r["occupancy_pct"]), r["route_number"]))

    def get_fully_booked_trips(self, trip_date: Optional[str] = None) -> List[Dict[str, object]]:
        """List all trips at 100% capacity using `filter` + `lambda` (Req 7)."""
        return list(filter(lambda t: bool(t["is_full"]), self.get_trip_occupancy(trip_date)))

    def get_extra_bus_suggestions(self, trip_date: Optional[str] = None) -> List[Dict[str, object]]:
        """List all trips exceeding 90% occupancy that need an extra bus (Extension)."""
        return list(
            filter(lambda t: bool(t["needs_extra_bus"]), self.get_trip_occupancy(trip_date))
        )

    def get_route_peak_occupancy(self, trip_date: Optional[str] = None) -> List[Dict[str, object]]:
        """Return occupancy per route (for a given date or peak across dates) for plotting."""
        trips = self.get_trip_occupancy(trip_date)
        best_by_route: Dict[str, Dict[str, object]] = {}
        for trip in trips:
            rnum = str(trip["route_number"])
            if rnum not in best_by_route or float(trip["occupancy_pct"]) > float(
                best_by_route[rnum]["occupancy_pct"]
            ):
                best_by_route[rnum] = trip

        # Ensure every route appears even if it has zero bookings
        fallback_date = trip_date or date.today().isoformat()
        for route in self.list_routes():
            if route.route_number not in best_by_route:
                best_by_route[route.route_number] = {
                    "route_number": route.route_number,
                    "route_name": route.route_name,
                    "trip_date": fallback_date,
                    "booked": 0,
                    "capacity": route.bus_capacity,
                    "available": route.bus_capacity,
                    "occupancy_pct": 0.0,
                    "is_full": False,
                    "needs_extra_bus": False,
                    "suggestion": "Normal",
                }
        return [best_by_route[r.route_number] for r in self.list_routes()]

    # ------------------------------------------------------------------
    # Monthly Revenue Summary (Req 8)
    # ------------------------------------------------------------------
    def get_monthly_revenue_summary(self, month: Optional[str] = None) -> Dict[str, object]:
        """Compute comprehensive monthly revenue summary across issued bus passes."""
        filtered_passes = (
            list(filter(lambda p: p.month == month.strip(), self.passes))
            if month
            else list(self.passes)
        )

        total_revenue = round(sum(map(lambda p: p.total_fee, filtered_passes)), 2)
        total_concessions = round(
            sum(map(lambda p: p.concession_amount, filtered_passes)), 2
        )
        concession_pass_count = len(
            list(filter(lambda p: p.concession_applied, filtered_passes))
        )

        by_route: Dict[str, Dict[str, object]] = {}
        for p in filtered_passes:
            entry = by_route.setdefault(
                p.route_number,
                {
                    "route_number": p.route_number,
                    "route_name": (
                        self.routes[p.route_number].route_name
                        if p.route_number in self.routes
                        else p.route_number
                    ),
                    "passes_issued": 0,
                    "concession_passes": 0,
                    "concession_savings": 0.0,
                    "revenue": 0.0,
                },
            )
            entry["passes_issued"] = int(entry["passes_issued"]) + 1
            if p.concession_applied:
                entry["concession_passes"] = int(entry["concession_passes"]) + 1
            entry["concession_savings"] = round(
                float(entry["concession_savings"]) + p.concession_amount, 2
            )
            entry["revenue"] = round(float(entry["revenue"]) + p.total_fee, 2)

        months_available = sorted({p.month for p in self.passes}, reverse=True)
        return {
            "month": month or "ALL",
            "months_available": months_available,
            "total_passes": len(filtered_passes),
            "concession_passes": concession_pass_count,
            "total_concession_savings": total_concessions,
            "total_revenue": total_revenue,
            "average_pass_fee": (
                round(total_revenue / len(filtered_passes), 2) if filtered_passes else 0.0
            ),
            "by_route": sorted(
                by_route.values(), key=lambda x: -float(x["revenue"])
            ),
        }

    def get_dashboard_overview(self, trip_date: Optional[str] = None) -> Dict[str, object]:
        """Aggregate all KPIs and live tables for the web dashboard."""
        if trip_date in (None, ""):
            target_date = self.get_default_trip_date()
        elif trip_date == "ALL":
            target_date = "ALL"
        else:
            target_date = normalize_date_str(trip_date)

        trips = self.get_trip_occupancy(None if target_date == "ALL" else target_date)
        fully_booked = self.get_fully_booked_trips(None if target_date == "ALL" else target_date)
        extra_bus = self.get_extra_bus_suggestions(None if target_date == "ALL" else target_date)
        revenue = self.get_monthly_revenue_summary()
        active_bookings = self._active_bookings()
        today_bookings = (
            active_bookings
            if target_date == "ALL"
            else list(filter(lambda b: b.trip_date == target_date, active_bookings))
        )

        return {
            "trip_date": target_date,
            "default_booking_date": self.get_default_trip_date(),
            "available_dates": self.get_available_trip_dates(),
            "kpis": {
                "total_routes": len(self.routes),
                "total_stops": len(self.get_all_unique_stops()),
                "total_passes": len(self.passes),
                "active_bookings": len(active_bookings),
                "today_bookings": len(today_bookings),
                "monthly_revenue": revenue["total_revenue"],
                "concession_savings": revenue["total_concession_savings"],
                "fully_booked_count": len(fully_booked),
                "extra_bus_alerts_count": len(extra_bus),
            },
            "trips": trips,
            "fully_booked_trips": fully_booked,
            "extra_bus_alerts": extra_bus,
            "revenue_summary": revenue,
            "routes": [r.to_dict() for r in self.list_routes()],
            "unique_stops": self.get_all_unique_stops(),
        }

    # ------------------------------------------------------------------
    # Demo Seed Data (Realistic Campus Fleet)
    # ------------------------------------------------------------------
    def _seed_demo_data(self) -> None:
        """Populate realistic campus routes, passes, and bookings on first launch."""
        today_str = date.today().isoformat()
        tomorrow_str = (date.today() + timedelta(days=1)).isoformat()
        current_month = date.today().strftime("%Y-%m")

        seed_routes = [
            dict(
                route_number="R101",
                route_name="North Hostel Express",
                stops=["North Hostel", "Sports Complex", "Central Library", "Main Gate", "Engineering Block"],
                distance_km=4.2,
                bus_capacity=16,
                departure_time="07:45 AM",
                bus_code="CB-101",
            ),
            dict(
                route_number="R102",
                route_name="City Center Shuttle",
                stops=["City Mall", "Metro Station", "Civic Plaza", "Main Gate", "Science Hub"],
                distance_km=12.5,
                bus_capacity=20,
                departure_time="08:00 AM",
                bus_code="CB-102",
            ),
            dict(
                route_number="R103",
                route_name="Tech Park Connector",
                stops=["Cyber Park", "Innovation Avenue", "South Gate", "Central Library", "AI Lab"],
                distance_km=16.0,
                bus_capacity=20,
                departure_time="08:15 AM",
                bus_code="CB-103",
            ),
            dict(
                route_number="R104",
                route_name="Green Valley Loop",
                stops=["Green Valley", "Botanical Park", "East Hostel", "Central Library", "Admin Block"],
                distance_km=3.8,
                bus_capacity=16,
                departure_time="08:10 AM",
                bus_code="CB-104",
            ),
            dict(
                route_number="R105",
                route_name="Railway & Downtown Line",
                stops=["Central Railway", "Clock Tower", "Hospital Junction", "Main Gate", "Auditorium"],
                distance_km=19.5,
                bus_capacity=24,
                departure_time="07:30 AM",
                bus_code="CB-105",
            ),
            dict(
                route_number="R106",
                route_name="Lakeside Residential",
                stops=["Lakeside View", "Faculty Quarters", "Sports Complex", "Engineering Block"],
                distance_km=8.5,
                bus_capacity=20,
                departure_time="08:20 AM",
                bus_code="CB-106",
            ),
        ]
        for r in seed_routes:
            self.add_route(**r)

        seed_students = [
            ("STU-1001", "Aarav Sharma", "Computer Science", "R101", 4.2, "North Hostel"),
            ("STU-1002", "Diya Patel", "Data Science", "R101", 3.5, "Sports Complex"),
            ("STU-1003", "Rohan Verma", "Mechanical Eng", "R102", 12.5, "City Mall"),
            ("STU-1004", "Ananya Iyer", "AI & Robotics", "R102", 10.0, "Metro Station"),
            ("STU-1005", "Kabir Mehta", "Electronics", "R103", 16.0, "Cyber Park"),
            ("STU-1006", "Meera Nair", "Biotechnology", "R104", 3.8, "Green Valley"),
            ("STU-1007", "Vihaan Joshi", "Computer Science", "R104", 2.9, "East Hostel"),
            ("STU-1008", "Ishita Rao", "Architecture", "R105", 19.5, "Central Railway"),
            ("STU-1009", "Arjun Reddy", "Civil Eng", "R105", 14.0, "Clock Tower"),
            ("STU-1010", "Sanya Kapoor", "Business Admin", "R106", 8.5, "Lakeside View"),
            ("STU-1011", "Devansh Gupta", "Computer Science", "R102", 12.5, "City Mall"),
            ("STU-1012", "Nisha Kulkarni", "Mathematics", "R103", 11.2, "Innovation Avenue"),
            ("STU-1013", "Pranav Deshmukh", "Physics", "R101", 4.0, "North Hostel"),
            ("STU-1014", "Tanvi Malhotra", "Design", "R106", 4.8, "Faculty Quarters"),
        ]
        for sid, sname, dept, rnum, dist, stop in seed_students:
            self.issue_monthly_pass(
                student_id=sid,
                student_name=sname,
                route_number=rnum,
                distance_km=dist,
                month=current_month,
                department=dept,
                boarding_stop=stop,
            )

        # Create realistic bookings for today:
        # - R101 (cap 16): 16/16 booked -> 100% FULLY BOOKED + >90% Extra Bus Alert!
        # - R102 (cap 20): 19/20 booked -> 95% >90% Extra Bus Alert!
        # - R103 (cap 20): 15/20 booked -> 75% High Demand
        # - R104 (cap 16): 10/16 booked -> 62.5% Normal
        # - R105 (cap 24): 19/24 booked -> 79.2% High Demand
        # - R106 (cap 20):  8/20 booked -> 40% Normal
        occupancy_targets = [
            ("R101", 16),
            ("R102", 19),
            ("R103", 15),
            ("R104", 10),
            ("R105", 19),
            ("R106", 8),
        ]
        first_names = [
            "Aarav", "Diya", "Rohan", "Ananya", "Kabir", "Meera", "Vihaan", "Ishita",
            "Arjun", "Sanya", "Devansh", "Nisha", "Pranav", "Tanvi", "Karan", "Riya",
            "Siddharth", "Aditi", "Nikhil", "Pooja", "Rahul", "Sneha", "Yash", "Kavya",
        ]
        last_names = [
            "Sharma", "Patel", "Verma", "Iyer", "Mehta", "Nair", "Joshi", "Rao",
            "Reddy", "Kapoor", "Gupta", "Kulkarni", "Deshmukh", "Malhotra", "Singh", "Bhat",
        ]
        student_counter = 2001
        for rnum, count in occupancy_targets:
            for idx in range(count):
                fname = first_names[(student_counter + idx) % len(first_names)]
                lname = last_names[(student_counter + idx * 3) % len(last_names)]
                self.book_seat(
                    student_id=f"STU-{student_counter}",
                    student_name=f"{fname} {lname}",
                    route_number=rnum,
                    trip_date=today_str,
                )
                student_counter += 1

        # Add a few bookings for tomorrow as well
        for rnum, count in [("R101", 11), ("R102", 9), ("R104", 5)]:
            for idx in range(count):
                fname = first_names[(student_counter + idx) % len(first_names)]
                lname = last_names[(student_counter + idx * 2) % len(last_names)]
                self.book_seat(
                    student_id=f"STU-{student_counter}",
                    student_name=f"{fname} {lname}",
                    route_number=rnum,
                    trip_date=tomorrow_str,
                )
                student_counter += 1
