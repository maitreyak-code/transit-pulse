# TransitPulse — Presentation, Live Demo & Individual Viva Master Guide

Share this guide with **every team member** before judging. Because the viva tests each member individually on the **entire program**, this guide explains the whole system in plain English, gives you an exact 2-minute demo script, and prepares you for the top 20 viva questions judges love to ask.

---

## 1. How to Present (Slide Deck + Live App)

1. Start the server once before your turn:
   ```powershell
   cd C:\Users\Main-M\.gemini\antigravity\scratch\campus-bus-system
   python app.py --open
   ```
2. Open the built-in **Interactive Presentation Deck** in another tab:
   `http://127.0.0.1:8080/presentation.html` (or click **Open Pitch Deck** in the bottom-left sidebar).
3. Press **`F`** for fullscreen and use **`←` / `→`** arrow keys to move through the 8 slides (takes ~2 minutes):
   - **Slide 1–2**: State the problem & all 8 requirements + Matplotlib extension.
   - **Slide 3**: Explain the 4-layer architecture (`models` -> `manager` -> `storage` -> `UI/Matplotlib`).
   - **Slide 4–5**: Highlight data structures (`dict`, `set`, `tuple`, `list`, `str`) and Python concepts (`yield` generator, `lambda`/`map`/`filter`, keyword args, custom exceptions, CSV).
   - **Slide 6**: Show the **live Matplotlib chart** right on the slide (R101 at 100%, R102 at 95%, red 90% threshold, `EXTRA BUS!` badges).
   - **Slide 7**: Click **Open Live App** and run the 90-second live demo below.

---

## 2. Exact 90-Second Live Demo Script (Hits 100% of Rubric)

Follow these 6 steps in order during the demo:

1. **Command Dashboard (Req 7 + Matplotlib Extension)**
   - Point to the KPIs, the **Fully Booked Trips** card (`R101` at `16/16 = 100%`), the **Extra Bus Alert Banner** (`R101` & `R102` > 90%), and the **live Matplotlib occupancy chart**.
2. **Seat Booking & Double-Booking Prevention (Req 3 + Req 4)**
   - Open **Seat Booking & Cabin** -> select `R102` (19/20 booked, next generator seat = `S-20`).
   - Enter `STU-9001` / `Alex Kumar` -> click **Assign Seat via Generator** -> `S-20` turns occupied!
   - Now try booking `STU-9001` again on `R102` for the same date -> triggers **`DoubleBookingError`** (red toast: *"Student 'STU-9001' already holds a confirmed seat..."*).
3. **Cancel Booking & Free Seat (Req 5)**
   - Click any occupied seat (e.g., `S-03`) in the 2D bus cabin -> click **Cancel Booking & Free Seat S-03**.
   - Show the **Next Generator Seat** immediately change to `S-03` (proving the generator reuses freed seats!).
4. **Monthly Bus Pass & 20% Concession (Req 2)**
   - Open **Monthly Bus Passes**.
   - Select `R101` (4.2 km) -> show live formula: `Rs 500 + Rs 84 = Rs 584`, minus **20% concession (`-Rs 116.80`)** = **`Rs 467.20`**.
   - Change distance to `8.0` km to show concession turns off (`Rs 660.00`), then switch back to `4.2` km and click **Issue Pass** -> holographic QR card updates live!
5. **Case-Insensitive Stop Search & Add Route (Req 1 + Req 6)**
   - Open **Routes & Stop Search** -> type `LIBRARY` (all caps) or `main gate` (lowercase) -> show instant filtered routes with highlighted stops on the timeline.
   - Optionally click **+ Add New Route** to show live persistence to `routes.csv`.
6. **Revenue Summary, CSV Vault & Extra Bus Dispatch (Req 8 + Extension)**
   - Open **Matplotlib & Revenue** -> show both Matplotlib PNG charts + Monthly Revenue Summary table.
   - Open **CSV Vault & Rubric** -> click `routes.csv`, `passes.csv`, `bookings.csv` to prove real CSV persistence.
   - Return to Dashboard and click **Deploy Extra Bus on R101 (+20 Seats)** -> watch occupancy drop from 100% to 44.4% and the alert disappear in real time!

*(Bonus: if a judge asks to see the terminal version or tests, run `python cli.py --summary` and `python -m unittest discover -s tests -v`.)*

---

## 3. Whole-Program Architecture (Every Team Member Must Know This!)

Think of the program as **4 clean layers**:

| Layer | Files | Responsibility |
|---|---|---|
| **1. Data Models & Utilities** | `core/models.py`, `core/exceptions.py` | Defines classes (`BusRoute`, `BusPass`, `SeatBooking`), `seat_number_generator()`, `calculate_monthly_pass_fee()`, and custom exceptions. |
| **2. Business Logic Engine** | `core/manager.py` | `TransitManager` holds routes/passes/bookings in memory, validates rules (no double booking, bus capacity), runs search/occupancy/revenue calculations, and calls `CSVRepository` to save. |
| **3. CSV Storage Layer** | `core/storage.py`, `data/*.csv` | `CSVRepository` reads/writes `routes.csv`, `passes.csv`, and `bookings.csv` using Python's built-in `csv.DictReader` and `csv.DictWriter`. |
| **4. Interfaces & Plots** | `app.py`, `cli.py`, `core/analytics.py`, `web/` | `app.py` serves JSON API + Matplotlib PNGs + Web UI via `ThreadingHTTPServer`. `cli.py` offers a terminal menu. `core/analytics.py` renders dark-mode Matplotlib charts. |

**Data flow when a user books a seat:**
`Browser (web/app.js)` -> `POST /api/bookings` -> `app.py` (acquires `threading.RLock`) -> `TransitManager.book_seat()` -> checks `set` for double booking -> calls `next(seat_number_generator())` -> appends `SeatBooking` -> `CSVRepository.save_bookings()` writes `data/bookings.csv` -> returns JSON -> UI updates 2D cabin & Matplotlib chart!

---

## 4. Python Concepts Cheat Sheet (Where Each Concept Lives)

- **Strings**: Route/pass/booking IDs (`f"BP-{month}-{n:04d}"`, `f"S-{seat:02d}"`), `.strip().upper()` / `.lower()`, `" | ".join(stops)`.
- **Lists**: `route.stops` (ordered stops), `self.passes`, `self.bookings`.
- **Tuples**:
  - `booking.trip_key` = `(route_number, trip_date)` (immutable, hashable key for dicts)
  - `booking.student_trip_key` = `(route_number, trip_date, student_id)` (for double-booking set)
  - `calculate_monthly_pass_fee()` returns a 5-tuple `(base_fee, distance_charge, concession_amount, final_fee, concession_applied)`.
- **Dictionaries**: `self.routes` (`route_number -> BusRoute` for O(1) lookup), `counts_by_trip`, `by_route` revenue breakdown, CSV rows (`DictReader`/`DictWriter`).
- **Sets**: `occupied_seats: Set[int]` (O(1) lookup in generator), `active_student_trips: Set[Tuple[str, str, str]]` (O(1) double-booking check), `unique_stops: Set[str]`.
- **Functions with Keyword Arguments**: `add_route(*, route_number, ...)`, `issue_monthly_pass(*, student_id, ...)`, `book_seat(*, student_id, ...)`, `calculate_monthly_pass_fee(distance_km, *, base_fee=500.0, ...)`.
- **Generators**: `seat_number_generator(capacity, occupied_seats)` in `core/models.py` using `yield`.
- **Lambda, Map, Filter**:
  - `map(lambda s: s.strip().lower(), self.stops)` in `BusRoute.normalized_stops()`
  - `filter(lambda route: ..., self.routes.values())` in `search_routes_by_stop()`
  - `filter(lambda b: b.status == "CONFIRMED", self.bookings)` in `_active_bookings()`
  - `filter(lambda t: bool(t["is_full"]), ...)` in `get_fully_booked_trips()`
  - `sum(map(lambda p: p.total_fee, filtered_passes))` in `get_monthly_revenue_summary()`
- **CSV File Handling**: `csv.DictReader` & `csv.DictWriter` with `newline=""` and `encoding="utf-8"` in `core/storage.py`.
- **Classes (OOP)**: `BusRoute`, `BusPass`, `SeatBooking` (using `@dataclass`), `CSVRepository`, `TransitManager`, `OccupancyPlotter`, `BusSystemError` hierarchy.
- **Exception Handling**: Custom exceptions inheriting from `BusSystemError` (`ValidationError`, `RouteNotFoundError`, `DoubleBookingError`, `BusFullError`, `BookingNotFoundError`), raised in `TransitManager` and caught in `app.py` (mapped to HTTP 400/404/409 JSON) and `cli.py`.
- **Matplotlib**: `OccupancyPlotter` in `core/analytics.py` using `matplotlib.use("Agg")` to render PNG bytes directly into memory (`io.BytesIO`) or disk (`reports/*.png`).

---

## 5. Top 20 Viva Questions & Crisp Winning Answers

**Q1. Why did you use a generator (`yield`) for seat numbers instead of returning a list?**
> A generator computes available seat numbers lazily on demand using O(1) memory instead of allocating a full list of free seats. Calling `next(generator)` gives the lowest available seat immediately, and raises `StopIteration` when the bus is full, which we catch and convert into a `BusFullError`.

**Q2. What happens when a student cancels seat #3 and someone else books next?**
> Cancelling changes that booking's `status` to `"CANCELLED"` and saves `bookings.csv`. Because `get_occupied_seats()` only collects `"CONFIRMED"` bookings, seat `3` is no longer in `occupied_seats`. On the next booking, `seat_number_generator()` loops from `1..capacity` and immediately yields `3` — automatically reusing the freed seat.

**Q3. How do you prevent double booking? Why use a `set` of `tuples`?**
> We build a Python `set` of immutable 3-tuples `(route_number, trip_date, student_id)` for all confirmed bookings. Tuples are immutable and hashable (unlike lists), so they can live in a `set`, giving **O(1)** membership lookup. If the candidate tuple is already in the set, we raise `DoubleBookingError`.

**Q4. Can the same student book a seat on a different date or a different route?**
> Yes! Because the uniqueness key is `(route_number, trip_date, student_id)`, the same student can book the same route on tomorrow's date, or a different route on the same date, without conflict.

**Q5. Explain the bus pass fee formula and the 5 km boundary case.**
> `gross_fee = 500 + 20 * distance_km`. We check `distance_km <= 5.0` ("within 5 km" is inclusive). At exactly `5.0 km`, gross = `500 + 100 = Rs 600`, 20% concession = `Rs 120`, final fee = `Rs 480`. At `5.1 km`, no concession applies (`Rs 602`). This exact boundary is verified in `tests/test_system.py`.

**Q6. Why did you use `*` in function definitions like `def book_seat(self, *, student_id, ...)`?**
> The `*` enforces **keyword-only arguments**. That prevents bugs from accidentally swapping positional arguments (like mixing up `student_id` and `route_number`) and makes every call self-documenting.

**Q7. How does case-insensitive stop search work?**
> `BusRoute.normalized_stops()` uses `map(lambda s: s.strip().lower(), self.stops)` to normalize stop names. `search_routes_by_stop(query)` lowercases the query and uses `filter(lambda route: any(q in s for s in route.normalized_stops()), self.routes.values())`, so `"LIBRARY"`, `"library"`, or `"Lib"` all match `"Central Library"`.

**Q8. Why did you store stops as `" | ".join(stops)` in `routes.csv` instead of comma-separated?**
> Because CSV itself uses commas as column delimiters. Using a pipe (`|`) separator inside the `stops` column keeps the CSV clean and easy to split back into a Python `list` in `BusRoute.from_csv_row()`.

**Q9. Why use `csv.DictReader` and `csv.DictWriter` instead of plain `csv.reader`?**
> `DictReader` and `DictWriter` access columns by header name (like `row["distance_km"]`) rather than fragile numeric indices (`row[3]`). If we add or reorder columns later, the code doesn't break.

**Q10. Why do you open CSV files with `newline=""` in Python?**
> Python's `csv` module handles its own line endings. On Windows, omitting `newline=""` causes double blank lines between every CSV row.

**Q11. Why did you create a custom exception hierarchy (`BusSystemError`) instead of raising generic `Exception`?**
> Custom exceptions (`DoubleBookingError`, `BusFullError`, `RouteNotFoundError`, `ValidationError`) let callers distinguish between different failure modes cleanly. Each subclass also carries an HTTP `status_code` (`400`, `404`, `409`), so `app.py` catches `BusSystemError` in one place and returns the exact right HTTP status.

**Q12. Why did you use `matplotlib.use("Agg")` in `core/analytics.py`?**
> `Agg` is Matplotlib's non-interactive (headless) raster backend. Without it, Matplotlib tries to open a GUI window, which crashes or blocks on a multi-threaded web server. With `Agg`, we safely render PNG bytes into an `io.BytesIO` buffer and stream them over HTTP.

**Q13. How does the >90% Extra-Bus suggestion work?**
> `EXTRA_BUS_THRESHOLD = 90.0`. Both `get_trip_occupancy()` and `OccupancyPlotter` check `occupancy_pct > 90.0`. In the Matplotlib plot, we draw a dashed red line at `y = 90`, color bars crimson above 90%, and render an `EXTRA BUS!` badge. In the web UI, clicking **Deploy Extra Bus** adds 20 seats to `route.bus_capacity` and persists it to `routes.csv`.

**Q14. Why didn't you use Flask or Django for the web backend?**
> Using Python's built-in `http.server.ThreadingHTTPServer` means **zero external web dependencies** — the entire app runs anywhere with just Python 3 and Matplotlib, even offline during hackathon judging.

**Q15. What is `threading.RLock()` doing in `app.py`?**
> Because `ThreadingHTTPServer` handles concurrent requests in separate threads, `RLock` ensures thread-safe reads/writes to `TransitManager` and CSV files so two simultaneous bookings can never be assigned the same seat!

**Q16. Why did you keep cancelled bookings in `bookings.csv` instead of deleting the row?**
> Keeping them with `status = "CANCELLED"` and a `cancelled_at` timestamp preserves a full audit trail (just like real transit systems) while immediately excluding them from `_active_bookings()` so their seat is freed.

**Q17. What is the difference between `self.routes` (`dict`) and `self.bookings` (`list`)?**
> Routes are looked up constantly by unique `route_number`, so a `dict` gives O(1) lookup. Bookings and passes are chronological transaction logs queried by multiple filters (date, route, status, month), so a `list` preserves insertion order.

**Q18. How does your program handle invalid inputs (like negative distance or unknown route)?**
> `TransitManager` validates all inputs (`distance_km <= 0`, `len(stops) < 2`, capacity out of bounds) and raises `ValidationError` or `RouteNotFoundError`, which are cleanly displayed as error toasts in the UI or `[ERROR]` messages in the CLI without crashing.

**Q19. How did you verify that all requirements actually work?**
> We wrote an automated `unittest` suite in `tests/test_system.py` using `tempfile.TemporaryDirectory()` so tests never pollute real CSV data. It verifies CSV reload persistence, the 5 km concession boundary, generator seat reuse after cancellation, double-booking rejection, case-insensitive search, >90% occupancy detection, and PNG chart generation.

**Q20. If you had one more week, how would you scale this?**
> Swap `CSVRepository` for a SQLite/PostgreSQL repository (the rest of `TransitManager` stays untouched thanks to our layered architecture!), add student authentication, and integrate live GPS bus tracking.
