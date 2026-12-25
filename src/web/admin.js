"use strict";

// Flight administration pages (FR-15, FR-16). The shared functions are in app.js.

const STATUS = { SCHEDULED: "Scheduled", DELAYED: "Delayed", CANCELLED: "Cancelled" };
const SECTIONS = {
  flights: { load: showFlights, name: "flight" },
  airports: { load: showAirports, name: "airport" },
  aircraft: { load: showAircraft, name: "aircraft" },
};
let editedId = null;

async function showSection(section) {
  for (const id of Object.keys(SECTIONS)) $(id + "-section").hidden = id !== section;
  for (const link of document.querySelectorAll("#admin-nav button")) {
    link.toggleAttribute("aria-current", link.dataset.section === section);
  }
  $("rejected").replaceChildren();
  await SECTIONS[section].load();
}

function labelled(label, ...content) {
  const element = cell(...content);
  // The label is shown on small screens, where the table header is hidden.
  element.dataset.label = label;
  return element;
}

function showRows(section, rows) {
  if (!rows.length) {
    const row = document.createElement("tr");
    const empty = cell(`No ${section} yet.`);
    empty.colSpan = 9;
    row.append(empty);
    rows = [row];
  }
  $(section + "-rows").replaceChildren(...rows);
}

function recordRow(section, record, cells, edit) {
  const { load, name } = SECTIONS[section];
  const row = document.createElement("tr");
  const actions = document.createElement("div");
  actions.className = "actions";
  actions.append(
    button("Edit", edit),
    button("Delete", async () => {
      if (!confirm(`Delete this ${name}?`)) return;
      await api("DELETE", `/${section}/${record.id}`);
      await load();
      showMessage(`The ${name} was deleted.`);
    }),
  );
  row.append(...cells, cell(actions));
  return row;
}

function openRecord(name, record) {
  editedId = record?.id ?? null;
  openDialog(name + "-dialog");
  $(name + "-title").textContent = (record ? "Edit " : "Add ") + name;
  for (const field of $(name + "-form").elements) {
    if (record && field.name) field.value = record[field.name];
  }
}

async function saveRecord(section, data) {
  const { load, name } = SECTIONS[section];
  if (editedId === null) await api("POST", "/" + section, data);
  else await api("PUT", `/${section}/${editedId}`, data);
  await load();
  showMessage(`The ${name} was saved.`);
}

async function showAirports() {
  const airports = await api("GET", "/airports");
  showRows("airports", airports.map((airport) => recordRow("airports", airport,
    [labelled("Code", airport.code), labelled("City", airport.city)],
    () => openRecord("airport", airport))));
}

async function showAircraft() {
  const aircraft = await api("GET", "/aircraft");
  showRows("aircraft", aircraft.map((plane) => recordRow("aircraft", plane,
    [labelled("Registration", plane.registration), labelled("Model", plane.model), labelled("Capacity", plane.capacity)],
    () => openRecord("aircraft", plane))));
}

function shownTime(time) {
  return time.replace("T", " ").replace("Z", "");
}

async function showFlights() {
  const flights = await api("GET", "/flights");
  showRows("flights", flights.map((flight) => {
    const status = document.createElement("span");
    status.className = flight.status === "SCHEDULED" ? "on" : "off";
    status.textContent = STATUS[flight.status];
    return recordRow("flights", flight, [
      labelled("Flight", flight.flight_number),
      labelled("Route", `${flight.origin} to ${flight.destination}`),
      labelled("Departure (UTC)", shownTime(flight.departure_time)),
      labelled("Arrival (UTC)", shownTime(flight.arrival_time)),
      labelled("Aircraft", flight.aircraft),
      labelled("Seats", flight.seats),
      labelled("Price", `JOD ${flight.price}`),
      labelled("Status", status),
    ], () => openFlight(flight));
  }));
}

async function openFlight(flight) {
  const [airports, aircraft] = await Promise.all([api("GET", "/airports"), api("GET", "/aircraft")]);
  if (airports.length < 2 || !aircraft.length) {
    throw new Error("Add at least two airports and one aircraft before adding a flight.");
  }
  const fields = $("flight-form").elements;
  const airportOptions = () => airports.map((airport) => new Option(`${airport.code} - ${airport.city}`, airport.id));
  fields.origin_id.replaceChildren(new Option("Select an airport", ""), ...airportOptions());
  fields.destination_id.replaceChildren(new Option("Select an airport", ""), ...airportOptions());
  fields.aircraft_id.replaceChildren(new Option("Select an aircraft", ""),
    ...aircraft.map((plane) => new Option(`${plane.registration} - ${plane.model}, ${plane.capacity} seats`, plane.id)));
  $("flight-status").hidden = !flight;
  // A datetime-local field does not accept the time zone letter.
  openRecord("flight", flight && {
    ...flight,
    departure_time: flight.departure_time.slice(0, 16),
    arrival_time: flight.arrival_time.slice(0, 16),
  });
}

onSubmit("airport-form", (data) => saveRecord("airports", data));

onSubmit("aircraft-form", (data) => saveRecord("aircraft", { ...data, capacity: Number(data.capacity) }));

onSubmit("flight-form", ({ status, ...data }) => {
  for (const field of ["origin_id", "destination_id", "aircraft_id"]) data[field] = Number(data[field]);
  for (const field of ["departure_time", "arrival_time"]) data[field] += "Z";
  // A new flight is always scheduled, so the status is sent only when editing.
  return saveRecord("flights", editedId === null ? data : { ...data, status });
});

$("add-airport").onclick = () => openRecord("airport");
$("add-aircraft").onclick = () => openRecord("aircraft");
$("add-flight").onclick = () => attempt(() => openFlight());

$("import-flights").onclick = () => attempt(async () => {
  const result = await api("POST", "/flights/import");
  await showFlights();
  $("rejected").replaceChildren(...result.rejected.map(({ flight_number, reason }) => {
    const item = document.createElement("li");
    item.textContent = `${flight_number} was rejected: ${reason}`;
    return item;
  }));
  showMessage(`Imported flights: ${result.imported}. Rejected flights: ${result.rejected.length}.`);
});

for (const link of document.querySelectorAll("#admin-nav button")) {
  link.onclick = () => attempt(async () => {
    showMessage("");
    await showSection(link.dataset.section);
  });
}
