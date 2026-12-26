"use strict";

// Flight search page (FR-04, FR-05). The shared functions are in app.js, and STATUS is in admin.js.

let lastSearch = null;
let requestNumber = 0;

async function openSearch() {
  requestNumber++;
  const airports = await api("GET", "/search/airports");
  const form = $("search-form");
  form.reset();
  for (const name of ["origin_id", "destination_id"]) {
    form.elements[name].replaceChildren(new Option("Select an airport", ""),
      ...airports.map((airport) => new Option(`${airport.city} (${airport.code})`, airport.id)));
  }
  form.elements.travel_date.min = new Date().toISOString().slice(0, 10);
  $("results").hidden = true;
}

function element(tag, text, className = "") {
  const created = document.createElement(tag);
  created.textContent = text;
  created.className = className;
  return created;
}

function block(className, ...content) {
  const created = element("div", "", className);
  created.append(...content);
  return created;
}

function stop(time, code, city) {
  return block("", element("b", time.slice(11, 16)), element("small", `${city} (${code})`),
    element("small", time.slice(0, 10)));
}

function flightCard(flight) {
  const card = element("li", "", "flight");
  const duration = `${Math.floor(flight.duration_minutes / 60)} h ${flight.duration_minutes % 60} min`;
  const seats = flight.available_seats;
  card.append(
    block("", element("b", flight.flight_number), element("small", flight.aircraft_model),
      element("small", STATUS[flight.status], flight.status === "SCHEDULED" ? "" : "off")),
    block("route", stop(flight.departure_time, flight.origin, flight.origin_city), element("small", duration),
      stop(flight.arrival_time, flight.destination, flight.destination_city)),
    block("price", element("b", `JOD ${flight.price}`),
      element("small", seats ? `Available seats: ${seats}` : "Full", seats ? "" : "off")),
  );
  return card;
}

async function showResults() {
  const filters = Object.fromEntries([...new FormData($("filter-form"))].filter(([, value]) => value));
  const number = ++requestNumber;
  const { flights, message } = await api("GET", "/search/flights?" + new URLSearchParams({ ...lastSearch, ...filters }));
  // A slower answer to an earlier search must not replace the newest one.
  if (number !== requestNumber) return;
  showMessage("");
  $("result-text").textContent = message ?? `Flights found: ${flights.length}`;
  $("found").replaceChildren(...flights.map(flightCard));
  $("results").hidden = false;
}

$("search-form").addEventListener("submit", (event) => {
  event.preventDefault();
  lastSearch = Object.fromEntries(new FormData(event.target));
  $("results").hidden = true;
  $("filter-form").reset();
  attempt(showResults);
});

function applyFilters() {
  if (!$("filter-form").reportValidity()) return;
  attempt(showResults, (text) => {
    $("result-text").textContent = text;
    $("found").replaceChildren();
  });
}

$("filter-form").addEventListener("change", applyFilters);
$("filter-form").addEventListener("submit", (event) => {
  event.preventDefault();
  applyFilters();
});
$("clear-filters").onclick = () => {
  $("filter-form").reset();
  applyFilters();
};
