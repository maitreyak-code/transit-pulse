"""TransitPulse Web Application Server (Zero-Dependency Python stdlib + Matplotlib).

Run:
    python app.py
Then open:
    http://127.0.0.1:8080
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict
from urllib.parse import parse_qs, urlparse

from core.analytics import OccupancyPlotter
from core.exceptions import BusSystemError
from core.manager import TransitManager
from core.models import calculate_monthly_pass_fee


BASE_DIR = Path(__file__).resolve().parent
WEB_DIR = BASE_DIR / "web"
DATA_DIR = BASE_DIR / "data"


class TransitAppState:
    """Thread-safe holder for TransitManager and OccupancyPlotter."""

    def __init__(self, data_dir: Path = DATA_DIR) -> None:
        self.lock = threading.RLock()
        self.manager = TransitManager(data_dir=data_dir, seed_if_empty=True)
        self.plotter = OccupancyPlotter(self.manager)


def create_handler(state: TransitAppState):
    """Build an HTTP request handler bound to the shared TransitAppState."""

    class TransitRequestHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:
            # Keep terminal output clean and readable
            print(f"[TransitPulse] {self.address_string()} - {format % args}")

        # --------------------------------------------------------------
        # Response Helpers
        # --------------------------------------------------------------
        def _send_json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
            body = json.dumps(payload, indent=2).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_bytes(
            self,
            content: bytes,
            content_type: str,
            *,
            status: int = HTTPStatus.OK,
            download_name: str | None = None,
        ) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            if download_name:
                self.send_header(
                    "Content-Disposition", f'attachment; filename="{download_name}"'
                )
            self.end_headers()
            self.wfile.write(content)

        def _read_json_body(self) -> Dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                return {}
            raw = self.rfile.read(length).decode("utf-8")
            return json.loads(raw) if raw.strip() else {}

        def _serve_static(self, req_path: str) -> None:
            rel = "index.html" if req_path in ("/", "") else req_path.lstrip("/")
            target = (WEB_DIR / rel).resolve()
            if not str(target).startswith(str(WEB_DIR.resolve())) or not target.is_file():
                self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)
                return
            mime, _ = mimetypes.guess_type(str(target))
            content_type = mime or "application/octet-stream"
            if content_type.startswith("text/") or content_type == "application/javascript":
                content_type += "; charset=utf-8"
            self._send_bytes(target.read_bytes(), content_type)

        # --------------------------------------------------------------
        # GET Routes
        # --------------------------------------------------------------
        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)

            try:
                if path.startswith("/api/"):
                    with state.lock:
                        state.manager.reload_if_changed()

                if path == "/api/dashboard":
                    trip_date = qs.get("date", [None])[0]
                    with state.lock:
                        data = state.manager.get_dashboard_overview(trip_date)
                    self._send_json(data)
                    return

                if path == "/api/routes":
                    stop_q = qs.get("stop", [""])[0]
                    with state.lock:
                        routes = (
                            state.manager.search_routes_by_stop(stop_q)
                            if stop_q.strip()
                            else state.manager.list_routes()
                        )
                    self._send_json(
                        {
                            "query": stop_q,
                            "count": len(routes),
                            "routes": [r.to_dict() for r in routes],
                        }
                    )
                    return

                if path == "/api/passes":
                    month = qs.get("month", [None])[0]
                    with state.lock:
                        passes = state.manager.list_passes(month=month)
                        summary = state.manager.get_monthly_revenue_summary(month=month)
                    self._send_json(
                        {
                            "passes": [p.to_dict() for p in passes],
                            "summary": summary,
                        }
                    )
                    return

                if path == "/api/fee-preview":
                    dist = float(qs.get("distance_km", ["0"])[0])
                    base, dist_c, conc_amt, final_f, conc_applied = (
                        calculate_monthly_pass_fee(dist)
                    )
                    self._send_json(
                        {
                            "distance_km": dist,
                            "base_fee": base,
                            "distance_charge": dist_c,
                            "concession_applied": conc_applied,
                            "concession_amount": conc_amt,
                            "total_fee": final_f,
                        }
                    )
                    return

                if path == "/api/seat-map":
                    route_number = qs.get("route_number", [""])[0]
                    trip_date = qs.get("trip_date", [""])[0]
                    with state.lock:
                        seat_map = state.manager.get_seat_map(route_number, trip_date)
                    self._send_json(seat_map)
                    return

                if path == "/api/bookings":
                    route_number = qs.get("route_number", [None])[0]
                    trip_date = qs.get("trip_date", [None])[0]
                    status = qs.get("status", [None])[0]
                    with state.lock:
                        bookings = state.manager.list_bookings(
                            route_number=route_number,
                            trip_date=trip_date,
                            status=status,
                        )
                    self._send_json({"bookings": [b.to_dict() for b in bookings]})
                    return

                if path == "/api/revenue":
                    month = qs.get("month", [None])[0]
                    with state.lock:
                        summary = state.manager.get_monthly_revenue_summary(month=month)
                    self._send_json(summary)
                    return

                if path == "/api/charts/occupancy.png":
                    trip_date = qs.get("date", [None])[0]
                    with state.lock:
                        if trip_date is None:
                            trip_date = state.manager.get_default_trip_date()
                        png = state.plotter.render_occupancy_chart(trip_date=trip_date)
                    self._send_bytes(png, "image/png")
                    return

                if path == "/api/charts/revenue.png":
                    month = qs.get("month", [None])[0]
                    with state.lock:
                        png = state.plotter.render_revenue_chart(month=month)
                    self._send_bytes(png, "image/png")
                    return

                if path.startswith("/api/csv/"):
                    table = path.split("/api/csv/", 1)[1].replace(".csv", "")
                    download = qs.get("download", ["0"])[0] == "1"
                    with state.lock:
                        raw_csv = state.manager.repo.read_raw_csv(table)
                    if not raw_csv and table not in ("routes", "passes", "bookings"):
                        self._send_json({"error": "Unknown CSV table"}, status=HTTPStatus.NOT_FOUND)
                        return
                    if download:
                        self._send_bytes(
                            raw_csv.encode("utf-8"),
                            "text/csv; charset=utf-8",
                            download_name=f"{table}.csv",
                        )
                    else:
                        self._send_json({"table": table, "filename": f"{table}.csv", "content": raw_csv})
                    return

                self._serve_static(path)

            except BusSystemError as exc:
                self._send_json({"error": str(exc)}, status=exc.status_code)
            except Exception as exc:
                self._send_json({"error": f"Server error: {exc}"}, status=HTTPStatus.INTERNAL_SERVER_ERROR)

        # --------------------------------------------------------------
        # POST Routes
        # --------------------------------------------------------------
        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path

            try:
                body = self._read_json_body()

                if path == "/api/routes":
                    raw_stops = body.get("stops", [])
                    if isinstance(raw_stops, str):
                        stops = [s.strip() for s in raw_stops.split(",") if s.strip()]
                    else:
                        stops = list(raw_stops)
                    with state.lock:
                        route = state.manager.add_route(
                            route_number=str(body.get("route_number", "")),
                            route_name=str(body.get("route_name", "")),
                            stops=stops,
                            distance_km=float(body.get("distance_km", 0)),
                            bus_capacity=int(body.get("bus_capacity", 0)),
                            departure_time=str(body.get("departure_time", "08:00 AM")),
                            bus_code=str(body.get("bus_code", "")),
                        )
                    self._send_json({"route": route.to_dict()}, status=HTTPStatus.CREATED)
                    return

                if path == "/api/passes":
                    dist_val = body.get("distance_km")
                    with state.lock:
                        bus_pass = state.manager.issue_monthly_pass(
                            student_id=str(body.get("student_id", "")),
                            student_name=str(body.get("student_name", "")),
                            route_number=str(body.get("route_number", "")),
                            distance_km=float(dist_val) if dist_val not in (None, "") else None,
                            month=body.get("month") or None,
                            department=str(body.get("department", "Computer Science")),
                            boarding_stop=str(body.get("boarding_stop", "")),
                        )
                    self._send_json({"pass": bus_pass.to_dict()}, status=HTTPStatus.CREATED)
                    return

                if path == "/api/bookings":
                    with state.lock:
                        booking = state.manager.book_seat(
                            student_id=str(body.get("student_id", "")),
                            student_name=str(body.get("student_name", "")),
                            route_number=str(body.get("route_number", "")),
                            trip_date=str(body.get("trip_date", "")),
                        )
                    self._send_json({"booking": booking.to_dict()}, status=HTTPStatus.CREATED)
                    return

                if path == "/api/bookings/cancel":
                    with state.lock:
                        booking = state.manager.cancel_booking(str(body.get("booking_id", "")))
                    self._send_json({"booking": booking.to_dict()})
                    return

                if path == "/api/routes/dispatch-extra":
                    with state.lock:
                        route = state.manager.dispatch_extra_bus(
                            route_number=str(body.get("route_number", "")),
                            extra_seats=int(body.get("extra_seats", 20)),
                        )
                    self._send_json({"route": route.to_dict()})
                    return

                if path == "/api/reset-demo":
                    with state.lock:
                        state.manager.reset_demo_data()
                        data = state.manager.get_dashboard_overview()
                    self._send_json({"message": "Demo data refreshed to today's date.", "dashboard": data})
                    return

                self._send_json({"error": "Endpoint not found"}, status=HTTPStatus.NOT_FOUND)

            except BusSystemError as exc:
                self._send_json({"error": str(exc)}, status=exc.status_code)
            except (ValueError, TypeError, json.JSONDecodeError) as exc:
                self._send_json({"error": f"Invalid request payload: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            except Exception as exc:
                self._send_json({"error": f"Server error: {exc}"}, status=HTTPStatus.INTERNAL_SERVER_ERROR)

    return TransitRequestHandler


def run_server(host: str = "127.0.0.1", port: int = 8080, open_browser: bool = False) -> None:
    state = TransitAppState(DATA_DIR)
    server = ThreadingHTTPServer((host, port), create_handler(state))
    url = f"http://{host}:{port}"
    print("=" * 64)
    print("  TransitPulse — Campus Bus Pass & Seat Booking System")
    print(f"  Live Dashboard : {url}")
    print(f"  CSV Data Folder: {DATA_DIR}")
    print("  Press Ctrl+C to stop the server.")
    print("=" * 64)
    if open_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down TransitPulse server...")
    finally:
        server.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run TransitPulse Campus Bus Web Server")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8080, help="Bind port (default: 8080)")
    parser.add_argument("--open", action="store_true", help="Open browser automatically")
    args = parser.parse_args()
    run_server(host=args.host, port=args.port, open_browser=args.open)
