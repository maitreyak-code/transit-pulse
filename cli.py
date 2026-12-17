"""Interactive Terminal Interface & Report Generator for TransitPulse.

Run:
    python cli.py             # Interactive menu
    python cli.py --summary   # Print monthly revenue & occupancy report + save Matplotlib PNG
"""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

from core.analytics import OccupancyPlotter
from core.exceptions import BusSystemError
from core.manager import TransitManager


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
REPORTS_DIR = BASE_DIR / "reports"


def print_header(title: str) -> None:
    print("\n" + "=" * 72)
    print(f"  {title}")
    print("=" * 72)


def print_revenue_summary(manager: TransitManager, month: str | None = None) -> None:
    summary = manager.get_monthly_revenue_summary(month=month)
    print_header(f"MONTHLY REVENUE SUMMARY ({summary['month']})")
    print(f"  Total Passes Issued       : {summary['total_passes']}")
    print(f"  Concession Passes (<=5km) : {summary['concession_passes']}")
    print(f"  Total Concession Savings  : Rs {summary['total_concession_savings']:,.2f}")
    print(f"  Total Monthly Revenue     : Rs {summary['total_revenue']:,.2f}")
    print(f"  Average Pass Fee          : Rs {summary['average_pass_fee']:,.2f}")
    print("-" * 72)
    print(f"  {'Route':<8} {'Route Name':<26} {'Passes':>7} {'Savings (Rs)':>13} {'Revenue (Rs)':>13}")
    print("-" * 72)
    for row in summary["by_route"]:
        print(
            f"  {row['route_number']:<8} {row['route_name'][:25]:<26} "
            f"{row['passes_issued']:>7} {row['concession_savings']:>13,.2f} {row['revenue']:>13,.2f}"
        )


def print_occupancy_report(manager: TransitManager, trip_date: str | None = None) -> None:
    trips = manager.get_trip_occupancy(trip_date)
    full_trips = manager.get_fully_booked_trips(trip_date)
    extra_bus = manager.get_extra_bus_suggestions(trip_date)

    print_header(f"TRIP OCCUPANCY REPORT ({trip_date or 'All Dates'})")
    print(f"  {'Route':<8} {'Date':<12} {'Booked':>8} {'Occupancy':>10}  {'Status / Recommendation'}")
    print("-" * 72)
    for t in trips:
        print(
            f"  {t['route_number']:<8} {t['trip_date']:<12} "
            f"{t['booked']:>3}/{t['capacity']:<4} {t['occupancy_pct']:>9.1f}%  {t['suggestion']}"
        )

    print(f"\n  Fully Booked Trips (100%): {len(full_trips)}")
    for t in full_trips:
        print(f"    * {t['route_number']} ({t['route_name']}) on {t['trip_date']} [{t['booked']}/{t['capacity']}]")

    print(f"\n  Extra Bus Suggestions (>90%): {len(extra_bus)}")
    for t in extra_bus:
        print(f"    ! {t['route_number']} ({t['route_name']}) on {t['trip_date']} -> {t['occupancy_pct']}% -> Deploy Extra Bus")


def export_charts(manager: TransitManager, trip_date: str | None = None) -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    plotter = OccupancyPlotter(manager)
    occ_path = REPORTS_DIR / "route_occupancy.png"
    rev_path = REPORTS_DIR / "monthly_revenue.png"
    plotter.render_occupancy_chart(trip_date=trip_date, save_path=occ_path)
    plotter.render_revenue_chart(save_path=rev_path)
    print(f"\n  Saved Matplotlib occupancy chart : {occ_path}")
    print(f"  Saved Matplotlib revenue chart   : {rev_path}")


def interactive_menu(manager: TransitManager) -> None:
    while True:
        print_header("TRANSITPULSE — CAMPUS BUS PASS & SEAT BOOKING CLI")
        print("  1. List all routes")
        print("  2. Add a new route")
        print("  3. Search routes by stop (case-insensitive)")
        print("  4. Issue a monthly bus pass")
        print("  5. Book a seat (generator assigned)")
        print("  6. Cancel a booking and free seat")
        print("  7. Show trip occupancy & fully booked trips")
        print("  8. Print monthly revenue summary")
        print("  9. Plot occupancy & revenue charts (Matplotlib PNG)")
        print("  0. Exit")

        choice = input("\n  Choose an option [0-9]: ").strip()
        try:
            if choice == "1":
                for r in manager.list_routes():
                    print(
                        f"  {r.route_number} | {r.route_name} | {r.distance_km} km | "
                        f"Cap: {r.bus_capacity} | Stops: {' -> '.join(r.stops)}"
                    )
            elif choice == "2":
                rnum = input("  Route number (e.g. R107): ")
                rname = input("  Route name: ")
                stops = input("  Stops (comma-separated): ").split(",")
                dist = float(input("  Distance (km): "))
                cap = int(input("  Bus capacity: "))
                route = manager.add_route(
                    route_number=rnum,
                    route_name=rname,
                    stops=stops,
                    distance_km=dist,
                    bus_capacity=cap,
                )
                print(f"  Saved route {route.route_number} to routes.csv.")
            elif choice == "3":
                q = input("  Enter stop name to search: ")
                matches = manager.search_routes_by_stop(q)
                if not matches:
                    print(f"  No routes found passing through '{q}'.")
                for r in matches:
                    print(f"  {r.route_number} ({r.route_name}): {' -> '.join(r.stops)}")
            elif choice == "4":
                sid = input("  Student ID: ")
                sname = input("  Student Name: ")
                rnum = input("  Route number: ")
                dist_in = input("  Distance in km (leave blank for route distance): ").strip()
                bp = manager.issue_monthly_pass(
                    student_id=sid,
                    student_name=sname,
                    route_number=rnum,
                    distance_km=float(dist_in) if dist_in else None,
                )
                print(
                    f"  Issued {bp.pass_id} | Fee: Rs {bp.total_fee:.2f} "
                    f"(Concession: {'20% applied' if bp.concession_applied else 'None'})"
                )
            elif choice == "5":
                sid = input("  Student ID: ")
                sname = input("  Student Name: ")
                rnum = input("  Route number: ")
                tdate = input(f"  Trip date [default {date.today().isoformat()}]: ").strip() or date.today().isoformat()
                bk = manager.book_seat(
                    student_id=sid,
                    student_name=sname,
                    route_number=rnum,
                    trip_date=tdate,
                )
                print(f"  Confirmed {bk.booking_id} | Assigned Seat: S-{bk.seat_number:02d}")
            elif choice == "6":
                bid = input("  Booking ID to cancel: ")
                bk = manager.cancel_booking(bid)
                print(f"  Cancelled {bk.booking_id}. Seat S-{bk.seat_number:02d} is now free.")
            elif choice == "7":
                tdate = input("  Filter date (YYYY-MM-DD, blank for all): ").strip() or None
                print_occupancy_report(manager, tdate)
            elif choice == "8":
                print_revenue_summary(manager)
            elif choice == "9":
                export_charts(manager, date.today().isoformat())
            elif choice == "0":
                print("  Goodbye!")
                break
            else:
                print("  Invalid choice.")
        except (BusSystemError, ValueError) as exc:
            print(f"  [ERROR] {exc}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="TransitPulse Campus Bus CLI")
    parser.add_argument("--summary", action="store_true", help="Print occupancy + revenue summary and export charts")
    parser.add_argument("--reseed", action="store_true", help="Reset demo CSV data to today's date")
    args = parser.parse_args()

    mgr = TransitManager(DATA_DIR, seed_if_empty=True)
    if args.reseed:
        mgr.reset_demo_data()
        print(f"  Re-seeded demo CSV data to today ({date.today().isoformat()}).")
    if args.summary:
        active_date = mgr.get_default_trip_date()
        print_occupancy_report(mgr, active_date)
        print_revenue_summary(mgr)
        export_charts(mgr, active_date)
    elif not args.reseed:
        interactive_menu(mgr)
