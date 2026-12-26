"use strict";

const $ = (id) => document.getElementById(id);
const ROLES = {
  CUSTOMER: { panel: "customer", label: "Customer" },
  ADMIN: { panel: "admin", label: "Airline Administrator" },
  SYSTEM_MANAGER: { panel: "manager", label: "System Manager" },
};
let editedAdmin = null;

async function api(method, path, body) {
  const response = await fetch("/api" + path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = response.status === 204 ? null : await response.json();
  if (!response.ok) {
    // Validation errors arrive as a list; other errors arrive as one sentence.
    const text = Array.isArray(data.detail)
      ? "Check these fields: " + data.detail.map((problem) => problem.loc.at(-1)).join(", ")
      : data.detail;
    throw Object.assign(new Error(text), { status: response.status });
  }
  return data;
}

function showMessage(text, isError = false) {
  $("message").textContent = text;
  $("message").className = isError ? "error" : "";
}

function showForm(id) {
  $("login").hidden = id !== "login";
  $("register").hidden = id !== "register";
}

async function showUser(user) {
  $("guest-nav").hidden = Boolean(user);
  $("account").hidden = !user;
  $("who").textContent = user ? user.name : "";
  $("role").textContent = user ? ROLES[user.role].label : "";
  for (const [role, { panel }] of Object.entries(ROLES)) $(panel).hidden = user?.role !== role;
  showForm(user ? null : "login");
  if (user?.role === "SYSTEM_MANAGER") await showAdmins();
  if (user?.role === "CUSTOMER") await openSearch();
  if (user?.role === "ADMIN") await showSection("flights");
}

function button(text, action) {
  const element = document.createElement("button");
  element.type = "button";
  element.className = "secondary";
  element.textContent = text;
  element.onclick = () => attempt(action);
  return element;
}

function cell(...content) {
  const element = document.createElement("td");
  // Strings are added as plain text, never as HTML.
  element.append(...content);
  return element;
}

function openEdit(admin) {
  editedAdmin = admin;
  openDialog("edit-dialog");
  $("edit-form").elements.name.value = admin.name;
}

function adminRow(admin) {
  const row = document.createElement("tr");
  const status = document.createElement("span");
  status.className = admin.is_active ? "on" : "off";
  status.textContent = admin.is_active ? "Active" : "Inactive";
  const actions = document.createElement("div");
  actions.className = "actions";
  actions.append(
    button("Edit", () => openEdit(admin)),
    button(admin.is_active ? "Deactivate" : "Activate", async () => {
      await api("PATCH", `/admins/${admin.id}`, { is_active: !admin.is_active });
      await showAdmins();
      showMessage(admin.is_active ? "Account deactivated." : "Account activated.");
    }),
  );
  row.append(cell(admin.name), cell(admin.email), cell(status), cell(actions));
  return row;
}

async function showAdmins() {
  const rows = (await api("GET", "/admins")).map(adminRow);
  if (!rows.length) {
    const row = document.createElement("tr");
    const empty = cell("No administrator accounts yet.");
    empty.colSpan = 4;
    row.append(empty);
    rows.push(row);
  }
  $("admins").replaceChildren(...rows);
}

function openDialog(id) {
  const dialog = $(id);
  dialog.querySelector("form").reset();
  dialog.querySelector(".error").textContent = "";
  dialog.showModal();
}

async function attempt(action, showError = (text) => showMessage(text, true)) {
  try {
    await action();
  } catch (error) {
    showError(error.message);
  }
}

function onSubmit(id, action) {
  const form = $(id);
  const dialog = form.closest("dialog");
  // The page is behind an open dialog, so its errors are shown inside it.
  const showError = dialog ? (text) => { dialog.querySelector(".error").textContent = text; } : undefined;
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    attempt(async () => {
      await action(Object.fromEntries(new FormData(form)));
      form.reset();
      dialog?.close();
    }, showError);
  });
}

onSubmit("login", async (data) => {
  const user = await api("POST", "/login", data);
  showMessage("");
  await showUser(user);
});

onSubmit("register", async (data) => {
  await api("POST", "/register", data);
  showForm("login");
  showMessage("Account created. You can log in now.");
});

onSubmit("add-form", async (data) => {
  await api("POST", "/admins", data);
  await showAdmins();
  showMessage("Administrator account created.");
});

onSubmit("edit-form", async ({ name, password }) => {
  await api("PATCH", `/admins/${editedAdmin.id}`, password ? { name, password } : { name });
  await showAdmins();
  showMessage("Administrator account updated.");
});

for (const id of ["login", "register"]) {
  $("show-" + id).onclick = () => { showMessage(""); showForm(id); };
}
$("add-admin").onclick = () => openDialog("add-dialog");
for (const close of document.querySelectorAll("dialog .close")) {
  close.onclick = () => close.closest("dialog").close();
}

$("logout").onclick = () => attempt(async () => {
  await api("POST", "/logout");
  await showUser(null);
  showMessage("You are logged out.");
});

// Wait for the load event, so that admin.js and search.js are ready before a page is shown.
window.addEventListener("load", () => {
  api("GET", "/me").then(showUser, async (error) => {
    await showUser(null);
    if (error.status !== 401) showMessage(error.message, true);
  }).catch((error) => showMessage(error.message, true));
});
