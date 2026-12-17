"""Automated test suite verifying every functional requirement & extension."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from core.analytics import OccupancyPlotter
from core.exceptions import BusFullError, DoubleBookingError, RouteNotFoundError
from core.manager import TransitManager
from core.models import calculate_monthly_pass_fee, normalize_date_str, seat_number_generator


class TestCampusBusSystem(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.data_path = Path(self.tmp_dir.name)
        self.mgr = TransitManager(self.data_path, seed_if_empty=False)
        self.mgr.add_route(
            route_number="R1",
            route_name="Short Loop",
            stops=["North Hostel", "Central Library", "Main Gate"],
            distance_km=4.0,
            bus_capacity=3,
        )
        self.mgr.add_route(
            route_number="R2",
            route_name="City Express",
            stops=["City Mall", "Metro Station", "Main Gate"],
            distance_km=10.0,
            bus_capacity=10,
        )

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_route_csv_persistence(self) -> None:
        reloaded = TransitManager(self.data_path, seed_if_empty=False)
        self.assertIn("R1", reloaded.routes)
        self.assertEqual(reloaded.routes["R1"].bus_capacity, 3)
        self.assertEqual(reloaded.routes["R1"].stops, ["North Hostel", "Central Library", "Main Gate"])

    def test_monthly_pass_fee_and_concession(self) -> None:
        # 5 km -> eligible for 20% concession: (500 + 100) * 0.8 = 480
        base, dist_c, conc_amt, total, applied = calculate_monthly_pass_fee(5.0)
        self.assertTrue(applied)
        self.assertEqual((base, dist_c, conc_amt, total), (500.0, 100.0, 120.0, 480.0))

        # 5.1 km -> no concession: 500 + 102 = 602
        _, _, conc_amt2, total2, applied2 = calculate_monthly_pass_fee(5.1)
        self.assertFalse(applied2)
        self.assertEqual(conc_amt2, 0.0)
        self.assertEqual(total2, 602.0)

    def test_seat_generator_double_booking_and_cancellation(self) -> None:
        # Generator yields 1, 2, 3
        gen = seat_number_generator(3, {2})
        self.assertEqual(list(gen), [1, 3])

        b1 = self.mgr.book_seat(student_id="S1", student_name="Alice", route_number="R1", trip_date="2026-12-15")
        b2 = self.mgr.book_seat(student_id="S2", student_name="Bob", route_number="R1", trip_date="2026-12-15")
        self.assertEqual(b1.seat_number, 1)
        self.assertEqual(b2.seat_number, 2)

        # Prevent double booking for same student on same trip
        with self.assertRaises(DoubleBookingError):
            self.mgr.book_seat(student_id="S1", student_name="Alice", route_number="R1", trip_date="2026-12-15")

        # Cancel seat 1 -> next booking reuses seat 1 from generator!
        self.mgr.cancel_booking(b1.booking_id)
        b3 = self.mgr.book_seat(student_id="S3", student_name="Cara", route_number="R1", trip_date="2026-12-15")
        self.assertEqual(b3.seat_number, 1)

        # Fill seat 3 -> bus is now full (3/3)
        self.mgr.book_seat(student_id="S4", student_name="Dan", route_number="R1", trip_date="2026-12-15")
        with self.assertRaises(BusFullError):
            self.mgr.book_seat(student_id="S5", student_name="Eve", route_number="R1", trip_date="2026-12-15")

    def test_case_insensitive_stop_search(self) -> None:
        matches_lower = self.mgr.search_routes_by_stop("central library")
        matches_upper = self.mgr.search_routes_by_stop("CENTRAL LIBRARY")
        matches_shared = self.mgr.search_routes_by_stop("main gate")
        self.assertEqual([r.route_number for r in matches_lower], ["R1"])
        self.assertEqual([r.route_number for r in matches_upper], ["R1"])
        self.assertEqual([r.route_number for r in matches_shared], ["R1", "R2"])

    def test_occupancy_fully_booked_and_extra_bus_chart(self) -> None:
        for i in range(1, 4):
            self.mgr.book_seat(
                student_id=f"S{i}",
                student_name=f"Student {i}",
                route_number="R1",
                trip_date="2026-12-15",
            )
        full_trips = self.mgr.get_fully_booked_trips("2026-12-15")
        extra_bus = self.mgr.get_extra_bus_suggestions("2026-12-15")
        self.assertEqual(len(full_trips), 1)
        self.assertEqual(full_trips[0]["route_number"], "R1")
        self.assertEqual(len(extra_bus), 1)

        # Verify Matplotlib PNG generation works cleanly
        plotter = OccupancyPlotter(self.mgr)
        occ_png = plotter.render_occupancy_chart("2026-12-15")
        self.assertTrue(occ_png.startswith(b"\x89PNG"))

    def test_revenue_summary_and_route_not_found(self) -> None:
        self.mgr.issue_monthly_pass(student_id="S1", student_name="Alice", route_number="R1", distance_km=4.0, month="2026-12")
        self.mgr.issue_monthly_pass(student_id="S2", student_name="Bob", route_number="R2", distance_km=10.0, month="2026-12")
        summary = self.mgr.get_monthly_revenue_summary("2026-12")
        # R1: (500 + 80) * 0.8 = 464.0; R2: 500 + 200 = 700.0 -> total = 1164.0
        self.assertEqual(summary["total_passes"], 2)
        self.assertEqual(summary["concession_passes"], 1)
        self.assertEqual(summary["total_revenue"], 1164.0)

        with self.assertRaises(RouteNotFoundError):
            self.mgr.get_route("UNKNOWN")

    def test_date_normalization_and_default_trip_date(self) -> None:
        self.assertEqual(normalize_date_str("12|11|26"), "2026-11-12")
        self.assertEqual(normalize_date_str("12/11/26"), "2026-11-12")
        self.assertEqual(normalize_date_str("2026-12-16"), "2026-12-16")

        self.mgr.book_seat(student_id="S99", student_name="Zara", route_number="R1", trip_date="12|11|26")
        self.assertEqual(self.mgr.get_default_trip_date(), "2026-11-12")
        # Peak chart across ALL dates works even on a different calendar day
        plotter = OccupancyPlotter(self.mgr)
        self.assertTrue(plotter.render_occupancy_chart("ALL").startswith(b"\x89PNG"))


if __name__ == "__main__":
    unittest.main()
