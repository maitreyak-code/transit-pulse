# TransitPulse — Campus Bus Pass & Seat Booking System

A visually impressive, full-featured Python application for managing campus bus routes, issuing monthly bus passes, booking seats via a lazy seat-number generator, and plotting real-time Matplotlib occupancy charts with automatic **>90% Extra-Bus Recommendations**.

## Quick Start

```bash
# 1. Launch the interactive Web Command Center (zero extra web dependencies!)
python app.py --open
# Opens http://127.0.0.1:8080

# 2. Or run the Terminal CLI & Report Generator
python cli.py --summary
python cli.py

# 3. Run the automated test suite
python -m unittest discover -s tests -v
```

## Requirements & Python Concepts Coverage

| Requirement | Implementation |
|---|---|
| 1. Store routes in CSV | `core/storage.py` (`CSVRepository.save_routes` -> `data/routes.csv`) |
| 2. Monthly pass (`Rs 500 + Rs 20/km`, 20% off `<= 5 km`) | `core/models.py` (`calculate_monthly_pass_fee` with keyword arguments) |
| 3. Seat booking via seat-number generator | `core/models.py` (`seat_number_generator` using `yield`) |
| 4. Prevent double booking | `core/manager.py` (`set` of `(route_number, trip_date, student_id)` tuples + `DoubleBookingError`) |
| 5. Cancel booking & free seat | `core/manager.py` (`cancel_booking` frees seat for reuse by generator) |
| 6. Case-insensitive stop search | `core/manager.py` (`filter` + `lambda` + `map` normalization) |
| 7. Trip occupancy & fully booked trips | `core/manager.py` (`get_trip_occupancy`, `get_fully_booked_trips`) |
| 8. CSV persistence & monthly revenue summary | `data/passes.csv`, `data/bookings.csv`, `get_monthly_revenue_summary` |
| Extension: Matplotlib plot & >90% extra bus alert | `core/analytics.py` (`OccupancyPlotter` + 1-click Extra Bus Dispatch) |

## Project Structure

- `app.py` — Thread-safe Python web server & REST JSON / Matplotlib PNG / CSV API
- `cli.py` — Interactive terminal interface & printable report/chart exporter
- `core/models.py` — Dataclasses (`BusRoute`, `BusPass`, `SeatBooking`), fee calculator, `seat_number_generator`
- `core/exceptions.py` — Custom exception hierarchy (`DoubleBookingError`, `BusFullError`, etc.)
- `core/storage.py` — CSV persistence layer (`routes.csv`, `passes.csv`, `bookings.csv`)
- `core/manager.py` — Core `TransitManager` business logic + demo fleet seeder
- `core/analytics.py` — Dark-mode Matplotlib occupancy & revenue chart renderer
- `web/` — Responsive glassmorphic Web UI (`index.html`, `styles.css`, `app.js`)
- `tests/test_system.py` — Unit tests covering all 8 requirements + Matplotlib extension
