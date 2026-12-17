/* TransitPulse Frontend Controller */

const state = {
  activeView: "dashboard",
  tripDate: "",
  defaultBookingDate: new Date().toISOString().slice(0, 10),
  dashboard: null,
  routes: [],
  passes: [],
  bookings: [],
  bookingFilter: "ALL",
  selectedRoute: "R101",
  selectedSeat: null,
  activeCsv: "routes",
};

const VIEW_META = {
  dashboard: ["Command Dashboard", "Real-time campus bus occupancy, extra-bus alerts, and revenue telemetry"],
  booking: ["Seat Booking & 2D Cabin", "Generator-assigned seat reservation with double-booking prevention and instant cancellation"],
  passes: ["Monthly Bus Pass Studio", "Automated fee calculation (Rs 500 + Rs 20/km) with 20% concession within 5 km"],
  routes: ["Routes & Stop Explorer", "Case-insensitive stop search powered by Python filter() + lambda"],
  analytics: ["Matplotlib Analytics & Revenue", "Server-rendered Matplotlib occupancy & revenue charts with >90% extra-bus detection"],
  vault: ["CSV Vault & Hackathon Rubric", "Live CSV persistence inspector and complete Python concept verification"],
};

const RUBRIC_ITEMS = [
  ["1. CSV Route Storage", "Routes stored with route_number, stops, distance_km, bus_capacity.", "core/storage.py -> CSVRepository.save_routes()"],
  ["2. Monthly Bus Pass + 20% Concession", "Fee = Rs 500 + Rs 20/km, with automatic 20% discount for distance <= 5 km.", "core/models.py -> calculate_monthly_pass_fee()"],
  ["3. Seat-Number Generator", "Lazy Python generator using `yield` assigns lowest available seat (and reuses freed seats).", "core/models.py -> seat_number_generator()"],
  ["4. Double-Booking Prevention", "Python `set` of immutable `(route, date, student_id)` tuples raises `DoubleBookingError`.", "core/manager.py -> book_seat()"],
  ["5. Cancel Booking & Free Seat", "Cancels booking, updates bookings.csv, and immediately frees seat for the generator.", "core/manager.py -> cancel_booking()"],
  ["6. Case-Insensitive Stop Search", "Uses `filter()` + `lambda` + `map()` string normalization for instant stop lookup.", "core/manager.py -> search_routes_by_stop()"],
  ["7. Trip Occupancy & Fully Booked", "Computes per-trip occupancy % and filters 100% full trips.", "core/manager.py -> get_fully_booked_trips()"],
  ["8. CSV Persistence & Revenue Summary", "Saves passes.csv & bookings.csv and prints/displays monthly revenue summary.", "core/manager.py -> get_monthly_revenue_summary()"],
  ["Extension: Matplotlib & >90% Extra Bus", "Plots route occupancy with Matplotlib, 90% threshold line, and Extra Bus recommendation.", "core/analytics.py -> OccupancyPlotter"],
];

// -------------------------------------------------------------------
// Helpers
// -------------------------------------------------------------------
async function api(url, options = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`);
  }
  return data;
}

function toast(message, type = "info") {
  const stack = document.getElementById("toastStack");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  stack.appendChild(el);
  setTimeout(() => {
    el.style.opacity = "0";
    el.style.transform = "translateY(8px)";
    setTimeout(() => el.remove(), 220);
  }, 3400);
}

function fmtINR(val) {
  return `Rs ${Number(val || 0).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function occColor(pct) {
  if (pct > 90) return "#f43f5e";
  if (pct >= 70) return "#f59e0b";
  return "#10b981";
}

function buildQrSvg(seedStr) {
  let hash = 2166136261;
  for (let i = 0; i < seedStr.length; i++) {
    hash ^= seedStr.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  const size = 11;
  let cells = "";
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const isCorner =
        (x < 3 && y < 3) || (x >= size - 3 && y < 3) || (x < 3 && y >= size - 3);
      hash = Math.imul(hash ^ (x * 31 + y * 17), 16777619);
      const fill = isCorner || (Math.abs(hash) % 3 !== 0);
      if (fill) {
        cells += `<rect x="${x}" y="${y}" width="1" height="1" fill="#0f172a" />`;
      }
    }
  }
  return `<svg viewBox="0 0 ${size} ${size}" width="100%" height="100%" shape-rendering="crispEdges">${cells}</svg>`;
}

// -------------------------------------------------------------------
// Navigation
// -------------------------------------------------------------------
function switchView(viewName) {
  state.activeView = viewName;
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === viewName);
  });
  document.querySelectorAll(".view").forEach((sec) => {
    sec.classList.toggle("active", sec.id === `view-${viewName}`);
  });
  const [title, sub] = VIEW_META[viewName] || ["TransitPulse", ""];
  document.getElementById("viewTitle").textContent = title;
  document.getElementById("viewSubtitle").textContent = sub;

  if (viewName === "booking") {
    loadSeatMap();
    loadBookings();
  } else if (viewName === "passes") {
    loadPasses();
  } else if (viewName === "routes") {
    searchRoutes(document.getElementById("stopSearchInput").value);
  } else if (viewName === "analytics") {
    refreshAnalyticsView();
  } else if (viewName === "vault") {
    loadCsvTable(state.activeCsv);
  }
}

// -------------------------------------------------------------------
// Dashboard Loader
// -------------------------------------------------------------------
async function loadDashboard(autoPickDate = false) {
  const qs = !autoPickDate && state.tripDate ? `?date=${encodeURIComponent(state.tripDate)}` : "";
  const data = await api(`/api/dashboard${qs}`);
  state.dashboard = data;
  state.tripDate = data.trip_date;
  state.defaultBookingDate = data.default_booking_date || new Date().toISOString().slice(0, 10);
  state.routes = data.routes;

  syncDateControls(data.available_dates || [], data.trip_date);
  populateRouteSelects();
  renderExtraBusBanner(data.extra_bus_alerts);
  renderKpis(data.kpis);
  renderFullyBooked(data.fully_booked_trips);
  renderOccupancyTable(data.trips);
  renderStopChips(data.unique_stops);
  refreshCharts();
}

function syncDateControls(availableDates, activeDate) {
  const sel = document.getElementById("quickDateSelect");
  const inp = document.getElementById("globalDateInput");
  const bookInp = document.getElementById("bookDate");

  const opts = [`<option value="ALL">All Dates (Peak)</option>`];
  const seen = new Set();
  for (const item of availableDates) {
    seen.add(item.date);
    opts.push(`<option value="${item.date}">${item.date} (${item.bookings} seats)</option>`);
  }
  if (activeDate && activeDate !== "ALL" && !seen.has(activeDate)) {
    opts.push(`<option value="${activeDate}">${activeDate} (0 seats)</option>`);
  }
  sel.innerHTML = opts.join("");
  sel.value = activeDate || "ALL";

  if (activeDate && activeDate !== "ALL") {
    inp.value = activeDate;
    bookInp.value = activeDate;
  } else {
    inp.value = state.defaultBookingDate;
    if (!bookInp.value) bookInp.value = state.defaultBookingDate;
  }
}

function refreshCharts() {
  const ts = Date.now();
  const occUrl = `/api/charts/occupancy.png?date=${encodeURIComponent(state.tripDate)}&t=${ts}`;
  const revUrl = `/api/charts/revenue.png?t=${ts}`;
  document.getElementById("dashOccupancyChart").src = occUrl;
  document.getElementById("analyticsOccupancyChart").src = occUrl;
  document.getElementById("analyticsRevenueChart").src = revUrl;
  document.getElementById("downloadOccChartLink").href = `/api/charts/occupancy.png?date=${encodeURIComponent(state.tripDate)}`;
  document.getElementById("analyticsOccDownload").href = `/api/charts/occupancy.png?date=${encodeURIComponent(state.tripDate)}`;
}

function renderExtraBusBanner(alerts) {
  const banner = document.getElementById("extraBusBanner");
  const textEl = document.getElementById("extraBusBannerText");
  const actionsEl = document.getElementById("extraBusBannerActions");
  if (!alerts || alerts.length === 0) {
    banner.classList.add("hidden");
    return;
  }
  banner.classList.remove("hidden");
  const names = alerts.map((a) => `${a.route_number} (${a.occupancy_pct}%)`).join(", ");
  textEl.innerHTML = `<strong>${alerts.length} route(s)</strong> exceed 90% occupancy on <strong>${state.tripDate}</strong>: ${names}.`;
  actionsEl.innerHTML = alerts
    .map(
      (a) =>
        `<button class="btn btn-danger btn-sm" onclick="dispatchExtraBus('${a.route_number}')">Deploy Extra Bus on ${a.route_number} (+20 Seats)</button>`
    )
    .join("");
}

window.dispatchExtraBus = async function (routeNumber) {
  try {
    await api("/api/routes/dispatch-extra", {
      method: "POST",
      body: JSON.stringify({ route_number: routeNumber, extra_seats: 20 }),
    });
    toast(`Extra bus (+20 seats) deployed on ${routeNumber}! Capacity updated in routes.csv.`, "success");
    await loadDashboard();
    if (state.activeView === "booking") await loadSeatMap();
  } catch (err) {
    toast(err.message, "error");
  }
};

function renderKpis(k) {
  const items = [
    { label: "Active Routes", val: k.total_routes, sub: `${k.total_stops} unique campus stops`, color: "#06b6d4" },
    { label: "Monthly Passes", val: k.total_passes, sub: `${fmtINR(k.concession_savings)} concession saved`, color: "#6366f1" },
    { label: "Today's Bookings", val: k.today_bookings, sub: `${k.active_bookings} total active seats`, color: "#10b981" },
    { label: "Monthly Revenue", val: fmtINR(k.monthly_revenue), sub: "Saved to passes.csv", color: "#38bdf8" },
    { label: "Fully Booked Trips", val: k.fully_booked_count, sub: "100% capacity reached", color: k.fully_booked_count > 0 ? "#f43f5e" : "#10b981" },
    { label: "Extra Bus Alerts", val: k.extra_bus_alerts_count, sub: "Routes > 90% occupancy", color: k.extra_bus_alerts_count > 0 ? "#f59e0b" : "#10b981" },
  ];
  document.getElementById("kpiGrid").innerHTML = items
    .map(
      (it) => `
      <div class="kpi-card">
        <div class="kpi-accent" style="background:${it.color}"></div>
        <div class="kpi-label">${it.label}</div>
        <div class="kpi-value">${it.val}</div>
        <div class="kpi-sub">${it.sub}</div>
      </div>`
    )
    .join("");
}

function renderFullyBooked(trips) {
  const badge = document.getElementById("fullTripsBadge");
  badge.textContent = `${trips.length} Full`;
  badge.className = `badge ${trips.length > 0 ? "badge-danger" : "badge-success"}`;

  const container = document.getElementById("fullyBookedList");
  if (!trips.length) {
    container.innerHTML = `<div class="empty-state">No fully booked trips on ${state.tripDate}. All routes have seats available.</div>`;
    return;
  }
  container.innerHTML = trips
    .map(
      (t) => `
      <div class="full-trip-item">
        <div>
          <strong>${t.route_number} &mdash; ${t.route_name}</strong>
          <div style="font-size:0.78rem;color:#fda4af">${t.booked}/${t.capacity} seats occupied (100%) on ${t.trip_date}</div>
        </div>
        <button class="btn btn-danger btn-sm" onclick="dispatchExtraBus('${t.route_number}')">+ Extra Bus</button>
      </div>`
    )
    .join("");
}

function renderOccupancyTable(trips) {
  const tbody = document.getElementById("occupancyTableBody");
  tbody.innerHTML = trips
    .map((t) => {
      const color = occColor(t.occupancy_pct);
      const badgeClass = t.needs_extra_bus
        ? "badge-danger"
        : t.occupancy_pct >= 70
        ? "badge-warn"
        : "badge-success";
      return `
        <tr>
          <td><strong>${t.route_number}</strong> <span style="color:var(--muted)">${t.route_name}</span></td>
          <td class="mono">${t.trip_date}</td>
          <td class="mono">${t.booked} / ${t.capacity}</td>
          <td>
            <div class="progress-wrap">
              <div class="progress-track">
                <div class="progress-fill" style="width:${Math.min(t.occupancy_pct, 100)}%;background:${color}"></div>
              </div>
              <span class="mono" style="width:48px;text-align:right">${t.occupancy_pct}%</span>
            </div>
          </td>
          <td><span class="badge ${badgeClass}">${t.suggestion}</span></td>
          <td>
            <button class="btn btn-secondary btn-sm" onclick="openCabinForRoute('${t.route_number}')">Open Cabin</button>
          </td>
        </tr>`;
    })
    .join("");
}

window.openCabinForRoute = function (routeNum) {
  state.selectedRoute = routeNum;
  document.getElementById("bookRoute").value = routeNum;
  document.getElementById("bookDate").value =
    state.tripDate && state.tripDate !== "ALL" ? state.tripDate : state.defaultBookingDate;
  switchView("booking");
};

// -------------------------------------------------------------------
// Route Selects & Live Fee Preview
// -------------------------------------------------------------------
function populateRouteSelects() {
  const bookSel = document.getElementById("bookRoute");
  const passSel = document.getElementById("passRoute");
  const prevBook = bookSel.value || state.selectedRoute;
  const prevPass = passSel.value;

  const opts = state.routes
    .map((r) => `<option value="${r.route_number}">${r.route_number} — ${r.route_name} (${r.distance_km} km)</option>`)
    .join("");
  bookSel.innerHTML = opts;
  passSel.innerHTML = opts;

  if (prevBook && state.routes.some((r) => r.route_number === prevBook)) {
    bookSel.value = prevBook;
  }
  if (prevPass && state.routes.some((r) => r.route_number === prevPass)) {
    passSel.value = prevPass;
  }
  syncPassRouteDefaults();
}

function syncPassRouteDefaults() {
  const rnum = document.getElementById("passRoute").value;
  const route = state.routes.find((r) => r.route_number === rnum);
  if (!route) return;
  const stopSel = document.getElementById("passStop");
  stopSel.innerHTML = route.stops.map((s) => `<option value="${s}">${s}</option>`).join("");
  document.getElementById("passDistance").value = route.distance_km;
  updateLiveFeePreview();
}

function updateLiveFeePreview() {
  const dist = parseFloat(document.getElementById("passDistance").value) || 0;
  const base = 500;
  const distCharge = dist * 20;
  const gross = base + distCharge;
  const eligible = dist > 0 && dist <= 5;
  const conc = eligible ? gross * 0.2 : 0;
  const finalFee = gross - conc;

  document.getElementById("feeBase").textContent = fmtINR(base);
  document.getElementById("feeDist").textContent = fmtINR(distCharge);
  document.getElementById("feeConc").textContent = eligible ? `- ${fmtINR(conc)}` : "Not eligible (> 5 km)";
  document.getElementById("feeConcessionRow").style.opacity = eligible ? "1" : "0.45";
  document.getElementById("feeFinal").textContent = fmtINR(finalFee);
}

// -------------------------------------------------------------------
// 2D Bus Cabin Seat Map & Bookings
// -------------------------------------------------------------------
async function loadSeatMap() {
  const routeNum = document.getElementById("bookRoute").value || state.selectedRoute;
  const tripDate = document.getElementById("bookDate").value || state.tripDate;
  if (!routeNum) return;

  const data = await api(
    `/api/seat-map?route_number=${encodeURIComponent(routeNum)}&trip_date=${encodeURIComponent(tripDate)}`
  );
  document.getElementById("cabinTitle").textContent = `${data.route.route_number} — ${data.route.route_name}`;
  document.getElementById("cabinSubtitle").textContent =
    `${data.booked_count}/${data.capacity} seats booked (${data.occupancy_pct}%) • Departure ${data.route.departure_time} • Bus ${data.route.bus_code}`;

  const nextVal = document.getElementById("nextGenSeatVal");
  const genMeta = document.getElementById("genSeatMeta");
  if (data.next_generated_seat) {
    nextVal.textContent = `S-${String(data.next_generated_seat).padStart(2, "0")}`;
    genMeta.textContent = `${data.available_count} seats free • Next yield()`;
  } else {
    nextVal.textContent = "FULL";
    genMeta.textContent = "Bus at 100% capacity";
  }

  const grid = document.getElementById("seatGrid");
  grid.innerHTML = "";
  const seats = data.seats;
  for (let i = 0; i < seats.length; i += 4) {
    const rowSeats = seats.slice(i, i + 4);
    const rowNum = Math.floor(i / 4) + 1;
    for (let col = 0; col < 4; col++) {
      if (col === 2) {
        const aisle = document.createElement("div");
        aisle.className = "aisle-marker";
        aisle.textContent = `R${rowNum}`;
        grid.appendChild(aisle);
      }
      const seat = rowSeats[col];
      if (!seat) {
        grid.appendChild(document.createElement("div"));
        continue;
      }
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "seat-btn";
      if (seat.occupied) btn.classList.add("occupied");
      else if (seat.is_next_generated) btn.classList.add("next-gen");
      if (state.selectedSeat && state.selectedSeat.seat_number === seat.seat_number) {
        btn.classList.add("selected");
      }
      btn.innerHTML = `<span>${seat.seat_label}</span><span class="seat-sub">${seat.occupied ? seat.student_name.split(" ")[0] : (seat.is_next_generated ? "NEXT" : "FREE")}</span>`;
      btn.onclick = () => inspectSeat(seat);
      grid.appendChild(btn);
    }
  }
}

function inspectSeat(seat) {
  state.selectedSeat = seat;
  const body = document.getElementById("seatInspectorBody");
  if (!seat.occupied) {
    body.innerHTML = `
      <div class="inspector-detail">
        <div><strong>Seat ${seat.seat_label}</strong> is currently <span class="badge badge-success">Available</span></div>
        <div style="color:var(--muted)">${seat.is_next_generated ? "This seat is next in line to be yielded by seat_number_generator()." : "Submit the booking form above to assign the next available seat from the generator."}</div>
      </div>`;
  } else {
    body.innerHTML = `
      <div class="inspector-detail">
        <div style="display:flex;justify-content:space-between;align-items:center">
          <strong>Seat ${seat.seat_label}</strong>
          <span class="badge badge-danger">Occupied</span>
        </div>
        <div>Passenger: <strong>${seat.student_name}</strong> (<span class="mono">${seat.student_id}</span>)</div>
        <div>Booking ID: <span class="mono">${seat.booking_id}</span></div>
        <button class="btn btn-danger btn-sm" onclick="cancelBooking('${seat.booking_id}')">Cancel Booking & Free Seat ${seat.seat_label}</button>
      </div>`;
  }
  loadSeatMap();
}

async function loadBookings() {
  const statusParam = state.bookingFilter === "ALL" ? "" : `?status=${state.bookingFilter}`;
  const data = await api(`/api/bookings${statusParam}`);
  state.bookings = data.bookings;
  const tbody = document.getElementById("bookingsTableBody");
  if (!data.bookings.length) {
    tbody.innerHTML = `<tr><td colspan="7" style="text-align:center;color:var(--muted)">No bookings found.</td></tr>`;
    return;
  }
  tbody.innerHTML = data.bookings
    .slice(0, 40)
    .map(
      (b) => `
      <tr>
        <td class="mono">${b.booking_id}</td>
        <td><strong>${b.student_name}</strong> <span class="mono" style="color:var(--muted)">(${b.student_id})</span></td>
        <td class="mono">${b.route_number}</td>
        <td class="mono">${b.trip_date}</td>
        <td class="mono"><strong>${b.seat_label}</strong></td>
        <td><span class="badge ${b.status === "CONFIRMED" ? "badge-success" : "badge-warn"}">${b.status}</span></td>
        <td>
          ${
            b.status === "CONFIRMED"
              ? `<button class="btn btn-danger btn-sm" onclick="cancelBooking('${b.booking_id}')">Cancel & Free</button>`
              : `<span style="color:var(--muted);font-size:0.78rem">Freed</span>`
          }
        </td>
      </tr>`
    )
    .join("");
}

window.cancelBooking = async function (bookingId) {
  try {
    const res = await api("/api/bookings/cancel", {
      method: "POST",
      body: JSON.stringify({ booking_id: bookingId }),
    });
    toast(`Cancelled ${bookingId}. Seat ${res.booking.seat_label} is now free!`, "success");
    state.selectedSeat = null;
    document.getElementById("seatInspectorBody").innerHTML =
      "Booking cancelled and seat freed. Select another seat to inspect.";
    await Promise.all([loadDashboard(), loadSeatMap(), loadBookings()]);
  } catch (err) {
    toast(err.message, "error");
  }
};

// -------------------------------------------------------------------
// Monthly Bus Passes
// -------------------------------------------------------------------
async function loadPasses() {
  const data = await api("/api/passes");
  state.passes = data.passes;
  if (data.passes.length > 0) {
    renderHoloPass(data.passes[0]);
  }
  const tbody = document.getElementById("passesTableBody");
  tbody.innerHTML = data.passes
    .map(
      (p) => `
      <tr style="cursor:pointer" onclick='selectPassCard(${JSON.stringify(p).replace(/'/g, "&#39;")})'>
        <td class="mono">${p.pass_id}</td>
        <td><strong>${p.student_name}</strong> <span class="mono" style="color:var(--muted)">(${p.student_id})</span></td>
        <td class="mono">${p.route_number}</td>
        <td>${p.boarding_stop}</td>
        <td class="mono">${p.distance_km} km</td>
        <td>${p.concession_applied ? `<span class="badge badge-success">20% (-${fmtINR(p.concession_amount)})</span>` : `<span style="color:var(--muted)">None</span>`}</td>
        <td class="mono"><strong>${fmtINR(p.total_fee)}</strong></td>
        <td class="mono">${p.month}</td>
      </tr>`
    )
    .join("");
}

window.selectPassCard = function (passObj) {
  renderHoloPass(passObj);
  toast(`Loaded digital pass ${passObj.pass_id} into preview`, "info");
};

function renderHoloPass(p) {
  document.getElementById("cardRouteBadge").textContent = p.route_number;
  document.getElementById("cardStudentName").textContent = p.student_name;
  document.getElementById("cardStudentMeta").textContent = `${p.student_id} • ${p.department}`;
  document.getElementById("cardPassId").textContent = p.pass_id;
  document.getElementById("cardMonth").textContent = p.month;
  document.getElementById("cardStop").textContent = p.boarding_stop;
  document.getElementById("cardDist").textContent = `${p.distance_km} km`;
  document.getElementById("cardTotalFee").textContent = fmtINR(p.total_fee);
  const pill = document.getElementById("cardConcessionPill");
  if (p.concession_applied) {
    pill.textContent = `20% CONCESSION (-${fmtINR(p.concession_amount)})`;
    pill.style.opacity = "1";
  } else {
    pill.textContent = "STANDARD FARE (> 5 KM)";
    pill.style.opacity = "0.65";
  }
  document.getElementById("cardQrBox").innerHTML = buildQrSvg(`${p.pass_id}|${p.student_id}|${p.route_number}`);
}

// -------------------------------------------------------------------
// Routes & Case-Insensitive Stop Search
// -------------------------------------------------------------------
function renderStopChips(stops) {
  const wrap = document.getElementById("stopChips");
  wrap.innerHTML = stops
    .slice(0, 14)
    .map((s) => `<button type="button" class="stop-chip" onclick="quickSearchStop('${s.replace(/'/g, "\\'")}')">${s}</button>`)
    .join("");
}

window.quickSearchStop = function (stopName) {
  const inp = document.getElementById("stopSearchInput");
  inp.value = stopName;
  searchRoutes(stopName);
};

async function searchRoutes(query = "") {
  const data = await api(`/api/routes?stop=${encodeURIComponent(query)}`);
  const qLower = query.trim().toLowerCase();
  const grid = document.getElementById("routesGrid");

  if (!data.routes.length) {
    grid.innerHTML = `<div class="empty-state">No campus bus routes pass through "${query}".</div>`;
    return;
  }

  grid.innerHTML = data.routes
    .map((r) => {
      const timeline = r.stops
        .map((st, idx) => {
          const matched = qLower && st.toLowerCase().includes(qLower);
          const arrow = idx < r.stops.length - 1 ? `<span class="stop-arrow">&rarr;</span>` : "";
          return `<span class="stop-node ${matched ? "matched" : ""}">${st}</span>${arrow}`;
        })
        .join("");
      const concessionTag =
        r.distance_km <= 5
          ? `<span class="badge badge-success">20% Concession Route</span>`
          : `<span class="badge badge-info">${r.distance_km} km</span>`;
      return `
        <div class="route-card">
          <div class="route-card-head">
            <div>
              <span class="route-num-pill">${r.route_number}</span>
              <h3 style="margin-top:8px;font-size:1.05rem">${r.route_name}</h3>
            </div>
            ${concessionTag}
          </div>
          <div class="route-meta-row">
            <span>Bus: <strong class="mono">${r.bus_code}</strong></span>
            <span>Capacity: <strong class="mono">${r.bus_capacity} seats</strong></span>
            <span>Departs: <strong class="mono">${r.departure_time}</strong></span>
          </div>
          <div class="route-timeline">${timeline}</div>
          <div style="display:flex;justify-content:flex-end;gap:8px">
            <button class="btn btn-secondary btn-sm" onclick="openCabinForRoute('${r.route_number}')">View Seats & Book</button>
          </div>
        </div>`;
    })
    .join("");
}

// -------------------------------------------------------------------
// Analytics & Revenue
// -------------------------------------------------------------------
async function refreshAnalyticsView() {
  refreshCharts();
  const rev = await api("/api/revenue");
  document.getElementById("revenueSummaryMeta").textContent =
    `Period: ${rev.month} • ${rev.total_passes} passes issued (${rev.concession_passes} with 20% <=5km concession)`;

  document.getElementById("revenueKpiStrip").innerHTML = `
    <div class="rev-stat"><span>Total Monthly Revenue</span><strong>${fmtINR(rev.total_revenue)}</strong></div>
    <div class="rev-stat"><span>Total Passes Issued</span><strong>${rev.total_passes}</strong></div>
    <div class="rev-stat"><span>Concession Passes (&le;5km)</span><strong>${rev.concession_passes}</strong></div>
    <div class="rev-stat"><span>Concession Savings Granted</span><strong>${fmtINR(rev.total_concession_savings)}</strong></div>
    <div class="rev-stat"><span>Avg. Pass Fee</span><strong>${fmtINR(rev.average_pass_fee)}</strong></div>
  `;

  document.getElementById("revenueTableBody").innerHTML = rev.by_route
    .map(
      (r) => `
      <tr>
        <td><strong>${r.route_number}</strong> <span style="color:var(--muted)">${r.route_name}</span></td>
        <td class="mono">${r.passes_issued}</td>
        <td class="mono">${r.concession_passes}</td>
        <td class="mono" style="color:#6ee7b7">${fmtINR(r.concession_savings)}</td>
        <td class="mono"><strong>${fmtINR(r.revenue)}</strong></td>
      </tr>`
    )
    .join("");
}

// -------------------------------------------------------------------
// CSV Vault & Rubric
// -------------------------------------------------------------------
async function loadCsvTable(tableName) {
  state.activeCsv = tableName;
  document.querySelectorAll("#csvTabPills .pill").forEach((p) => {
    p.classList.toggle("active", p.dataset.csv === tableName);
  });
  document.getElementById("downloadCsvBtn").href = `/api/csv/${tableName}?download=1`;
  const data = await api(`/api/csv/${tableName}`);
  document.getElementById("csvViewer").textContent = data.content || "(empty CSV)";
}

function renderRubric() {
  document.getElementById("rubricGrid").innerHTML = RUBRIC_ITEMS.map(
    ([title, desc, ref]) => `
      <div class="rubric-item">
        <h3>${title}</h3>
        <p>${desc}</p>
        <code>${ref}</code>
      </div>`
  ).join("");
}

// -------------------------------------------------------------------
// Event Bindings
// -------------------------------------------------------------------
function bindEvents() {
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });

  const dateInput = document.getElementById("globalDateInput");
  const quickDateSelect = document.getElementById("quickDateSelect");
  document.getElementById("passMonth").value = new Date().toISOString().slice(0, 7);

  quickDateSelect.addEventListener("change", async (e) => {
    state.tripDate = e.target.value;
    await loadDashboard();
    if (state.activeView === "booking") await loadSeatMap();
  });

  dateInput.addEventListener("change", async (e) => {
    state.tripDate = e.target.value;
    document.getElementById("bookDate").value = state.tripDate;
    await loadDashboard();
    if (state.activeView === "booking") await loadSeatMap();
  });

  document.getElementById("resetDemoBtn").addEventListener("click", async () => {
    try {
      await api("/api/reset-demo", { method: "POST", body: JSON.stringify({}) });
      state.tripDate = "";
      await Promise.all([loadDashboard(true), loadPasses()]);
      if (state.activeView === "booking") await Promise.all([loadSeatMap(), loadBookings()]);
      toast("Demo CSV data refreshed to today's date!", "success");
    } catch (err) {
      toast(err.message, "error");
    }
  });

  document.getElementById("refreshAllBtn").addEventListener("click", async () => {
    await loadDashboard();
    toast("Synced live CSV data & Matplotlib charts", "success");
  });

  document.getElementById("quickBookBtn").addEventListener("click", () => switchView("booking"));

  // Booking form
  document.getElementById("bookRoute").addEventListener("change", loadSeatMap);
  document.getElementById("bookDate").addEventListener("change", loadSeatMap);
  document.getElementById("bookingForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const payload = {
        route_number: document.getElementById("bookRoute").value,
        trip_date: document.getElementById("bookDate").value,
        student_id: document.getElementById("bookStudentId").value,
        student_name: document.getElementById("bookStudentName").value,
      };
      const res = await api("/api/bookings", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      toast(
        `Seat ${res.booking.seat_label} assigned to ${res.booking.student_name} (${res.booking.booking_id})!`,
        "success"
      );
      document.getElementById("bookStudentId").value = "";
      document.getElementById("bookStudentName").value = "";
      await Promise.all([loadDashboard(), loadSeatMap(), loadBookings()]);
    } catch (err) {
      toast(err.message, "error");
    }
  });

  document.querySelectorAll("[data-bfilter]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.bookingFilter = btn.dataset.bfilter;
      document.querySelectorAll("[data-bfilter]").forEach((b) => b.classList.toggle("active", b === btn));
      loadBookings();
    });
  });

  // Pass form
  document.getElementById("passRoute").addEventListener("change", syncPassRouteDefaults);
  document.getElementById("passDistance").addEventListener("input", updateLiveFeePreview);
  document.getElementById("printPassBtn").addEventListener("click", () => window.print());
  document.getElementById("passForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const payload = {
        student_id: document.getElementById("passStudentId").value,
        student_name: document.getElementById("passStudentName").value,
        department: document.getElementById("passDept").value,
        month: document.getElementById("passMonth").value,
        route_number: document.getElementById("passRoute").value,
        boarding_stop: document.getElementById("passStop").value,
        distance_km: parseFloat(document.getElementById("passDistance").value),
      };
      const res = await api("/api/passes", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      renderHoloPass(res.pass);
      toast(`Issued monthly pass ${res.pass.pass_id} (${fmtINR(res.pass.total_fee)})!`, "success");
      document.getElementById("passStudentId").value = "";
      document.getElementById("passStudentName").value = "";
      await Promise.all([loadPasses(), loadDashboard()]);
    } catch (err) {
      toast(err.message, "error");
    }
  });

  // Route search & add route
  let searchTimer = null;
  document.getElementById("stopSearchInput").addEventListener("input", (e) => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => searchRoutes(e.target.value), 120);
  });
  document.getElementById("clearSearchBtn").addEventListener("click", () => {
    document.getElementById("stopSearchInput").value = "";
    searchRoutes("");
  });
  document.getElementById("toggleAddRouteBtn").addEventListener("click", () => {
    document.getElementById("addRouteCard").classList.toggle("hidden");
  });
  document.getElementById("cancelAddRouteBtn").addEventListener("click", () => {
    document.getElementById("addRouteCard").classList.add("hidden");
  });
  document.getElementById("addRouteForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const payload = {
        route_number: document.getElementById("newRouteNum").value,
        route_name: document.getElementById("newRouteName").value,
        departure_time: document.getElementById("newRouteDep").value,
        distance_km: parseFloat(document.getElementById("newRouteDist").value),
        bus_capacity: parseInt(document.getElementById("newRouteCap").value, 10),
        bus_code: document.getElementById("newRouteCode").value,
        stops: document.getElementById("newRouteStops").value,
      };
      const res = await api("/api/routes", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      toast(`Saved route ${res.route.route_number} to routes.csv!`, "success");
      document.getElementById("addRouteForm").reset();
      document.getElementById("addRouteCard").classList.add("hidden");
      await loadDashboard();
      await searchRoutes(document.getElementById("stopSearchInput").value);
    } catch (err) {
      toast(err.message, "error");
    }
  });

  // CSV tabs
  document.querySelectorAll("#csvTabPills .pill").forEach((p) => {
    p.addEventListener("click", () => loadCsvTable(p.dataset.csv));
  });
}

// -------------------------------------------------------------------
// Boot
// -------------------------------------------------------------------
(async function init() {
  renderRubric();
  bindEvents();
  try {
    await loadDashboard(true);
    await loadPasses();
  } catch (err) {
    toast(`Initialization error: ${err.message}`, "error");
  }
})();
