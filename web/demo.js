// CCMS web demo for GitHub Pages.
// It follows the same rules as app.py, db.py and validation.py, but keeps its data
// in the browser (localStorage) because GitHub Pages cannot run Python or SQLite.

const CATEGORIES = ["Breakfast", "Lunch", "Snacks", "Drinks"];
const PAYMENT_METHODS = ["Student Wallet", "JazzCash", "EasyPaisa"];
const ACTIVE = ["Pending", "Preparing", "Ready"];
const MINUTE = 60000, SLOT = 15 * MINUTE, SLOT_CAPACITY = 10;
const SAMPLE_MENU = [
  ["Halwa Puri", "Breakfast", 180, 25], ["Omelette Paratha", "Breakfast", 160, 20],
  ["Chicken Biryani", "Lunch", 280, 40], ["Daal Chawal", "Lunch", 180, 30],
  ["Chicken Karahi", "Lunch", 350, 0], ["Zinger Burger", "Snacks", 320, 18],
  ["Samosa (2 pcs)", "Snacks", 80, 60], ["Fries", "Snacks", 150, 35],
  ["Chai", "Drinks", 60, 90], ["Mineral Water", "Drinks", 70, 80],
];

const page = document.getElementById("page");
let message = null;   // shown once at the top of the next page
let category = "";    // chosen menu tab

// ---------- Data ----------

function freshData() {
  return {
    items: SAMPLE_MENU.map(([name, cat, price, stock], i) => ({ id: i + 1, name, category: cat, price, stock, available: true })),
    orders: [], nextItem: SAMPLE_MENU.length + 1,
  };
}
function load() {
  try { return JSON.parse(localStorage.getItem("ccms")) || freshData(); } catch { return freshData(); }
}
let data = load();
function save() {
  try { localStorage.setItem("ccms", JSON.stringify(data)); } catch { /* storage is off: data lasts until reload */ }
}

// ---------- Helpers ----------

const esc = text => String(text ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const clean = text => String(text || "").trim().replace(/\s+/g, " ");
const clock = time => new Date(time).toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" });
const errorText = text => text ? `<small class="error">${esc(text)}</small>` : "";
const options = (list, chosen) => list.map(v => `<option ${v === chosen ? "selected" : ""}>${v}</option>`).join("");
const soldOut = item => !item.available || item.stock === 0;
const sortedItems = () => [...data.items].sort((a, b) =>
  CATEGORIES.indexOf(a.category) - CATEGORIES.indexOf(b.category) || a.name.localeCompare(b.name));

function wholeNumber(text, low, high) {
  text = String(text || "").trim();
  return /^[0-9]{1,6}$/.test(text) && +text >= low && +text <= high ? +text : null;
}
function pickupSlots() {
  const now = Date.now(), slots = [];
  for (let t = Math.ceil((now + SLOT) / SLOT) * SLOT; t <= now + 4 * 60 * MINUTE; t += SLOT) slots.push(t);
  return slots;
}
function newToken() {
  const used = data.orders.filter(o => ACTIVE.includes(o.status)).map(o => o.token);
  let token;
  do token = String(1000 + Math.floor(Math.random() * 9000)); while (used.includes(token));
  return token;
}
function newCode() {
  return [...crypto.getRandomValues(new Uint8Array(6))].map(b => b.toString(16).padStart(2, "0")).join("").toUpperCase();
}
function show(html) {
  page.innerHTML = (message ? `<p class="flash ${message.kind}" role="status">${esc(message.text)}</p>` : "") + html;
  message = null;
}
function say(text, kind = "ok") { message = { text, kind }; }
function go(hash) { if (location.hash === hash) route(); else location.hash = hash; }

// ---------- Screen 1: order food ----------

function menuPage(form = {}, errors = {}) {
  const slots = pickupSlots();
  show(`<h1>Today's menu</h1>
  <div class="tabs" role="group" aria-label="Filter by category">
    ${["", ...CATEGORIES].map(c => `<button type="button" data-tab="${c}" aria-pressed="${c === category}">${c || "All"}</button>`).join("")}
  </div>
  <form id="order-form" class="split" novalidate>
    <section class="cards">${sortedItems().map(item => `
      <article class="card ${soldOut(item) ? "sold-out" : ""}" data-category="${item.category}" ${category && category !== item.category ? "hidden" : ""}>
        <div><h2>${esc(item.name)}</h2><p>${item.category} · ${soldOut(item) ? "Out of stock" : item.stock + " left"}</p></div>
        <strong>Rs ${item.price}</strong>
        <input type="number" name="qty_${item.id}" min="0" max="10" data-price="${item.price}" aria-label="Quantity of ${esc(item.name)}"
               value="${soldOut(item) ? 0 : esc(form["qty_" + item.id] ?? 0)}" ${soldOut(item) ? "disabled" : ""}>
      </article>`).join("")}</section>
    <section class="panel">
      <h2>Your order</h2>${errorText(errors.cart)}
      <label>UMT student ID <input name="student_id" value="${esc(form.student_id)}" placeholder="S2025065000" autocomplete="off">${errorText(errors.student_id)}</label>
      <label>Name <input name="student_name" value="${esc(form.student_name)}" autocomplete="off">${errorText(errors.student_name)}</label>
      <label>Pickup time <select name="pickup_time"><option value="">Choose a time</option>
        ${slots.map(t => `<option value="${t}" ${String(t) === form.pickup_time ? "selected" : ""}>${clock(t)}</option>`).join("")}</select>${errorText(errors.pickup_time)}</label>
      <label>Payment method <select name="payment_method">${options(PAYMENT_METHODS, form.payment_method)}</select></label>
      <label>Note for the kitchen (optional) <input name="note" maxlength="100" value="${esc(form.note)}"></label>
      <p class="total">Total <strong>Rs <span id="total">0</span></strong></p>
      <button class="primary">Place order</button>
    </section>
  </form>`);
  showTotal();
}
function showTotal() {
  let total = 0;
  page.querySelectorAll("[data-price]").forEach(q => { total += (Number(q.value) || 0) * Number(q.dataset.price); });
  document.getElementById("total").textContent = total;
}
function placeOrder(form) {
  const errors = {}, lines = [];
  const studentId = clean(form.student_id).toUpperCase(), studentName = clean(form.student_name), pickup = Number(form.pickup_time);
  if (!/^S[0-9]{10}$/.test(studentId)) errors.student_id = "Enter your UMT ID, for example S2025065000.";
  if (studentName.length < 3 || studentName.length > 50) errors.student_name = "Enter your name (3 to 50 characters).";
  if (!pickupSlots().includes(pickup)) errors.pickup_time = "Choose one of the listed pickup times.";
  for (const item of data.items) {
    const text = clean(form["qty_" + item.id]);
    if (text === "" || text === "0") continue;
    const quantity = wholeNumber(text, 1, 10);
    if (quantity === null) errors.cart = "Each quantity must be from 1 to 10.";
    else if (item.stock < quantity || !item.available) errors.cart ||= `Only ${item.available ? item.stock : 0} left of ${item.name}.`;
    else lines.push({ itemId: item.id, name: item.name, price: item.price, quantity });
  }
  if (!lines.length) errors.cart ||= "Add at least one item to your order.";
  if (data.orders.filter(o => o.pickup === pickup && o.status !== "Cancelled").length >= SLOT_CAPACITY)
    errors.pickup_time ||= "This pickup slot is full. Please choose another time.";
  if (Object.keys(errors).length) return menuPage(form, errors);

  lines.forEach(line => { data.items.find(i => i.id === line.itemId).stock -= line.quantity; });
  const order = {
    token: newToken(), code: newCode(), studentId, studentName, pickup, payment: form.payment_method,
    note: clean(form.note).slice(0, 100), lines, total: lines.reduce((sum, l) => sum + l.price * l.quantity, 0), status: "Pending",
  };
  data.orders.push(order);
  save();
  go("#order/" + order.code);
}

function orderPage(code) {
  const order = data.orders.find(o => o.code === code);
  if (!order) return show(`<h1>Order not found</h1><p><a href="#menu">Go to the menu</a></p>`);
  let qr = "";
  if (ACTIVE.includes(order.status)) {
    const image = qrcode(0, "M");
    image.addData(order.code);
    image.make();
    qr = `<div class="qr" role="img" aria-label="QR code for token ${order.token}">${image.createSvgTag(6, 12)}</div>
      <p>Show this at the counter at <strong>${clock(order.pickup)}</strong>.</p>`;
  }
  show(`<section class="panel ticket">
    <p class="status ${order.status.toLowerCase()}">${order.status}</p>
    <p>Pickup token</p><p class="token">${order.token}</p>${qr}
    <table>${order.lines.map(l => `<tr><td>${l.quantity} × ${esc(l.name)}</td><td class="num">Rs ${l.price * l.quantity}</td></tr>`).join("")}
      <tr class="sum"><td>Total (${esc(order.payment)})</td><td class="num">Rs ${order.total}</td></tr></table>
    <p>${esc(order.studentName)} · ${esc(order.studentId)}</p>
    ${order.status === "Pending" ? `<button class="danger" data-cancel="${order.code}">Cancel order</button>` : ""}
  </section>`);
}
function cancelOrder(code) {
  data = load();
  const order = data.orders.find(o => o.code === code);
  if (!order || order.status !== "Pending") say("The kitchen has already started this order.", "error");
  else if (order.pickup - Date.now() < 15 * MINUTE) say("Orders can only be cancelled 15 minutes or more before pickup.", "error");
  else {
    order.status = "Cancelled";
    order.lines.forEach(l => { const item = data.items.find(i => i.id === l.itemId); if (item) item.stock += l.quantity; });
    save();
    say("Your order was cancelled.");
  }
  orderPage(code);
}

// ---------- Screen 2: kitchen display and handover ----------

function kitchenPage() {
  const queue = data.orders.filter(o => ACTIVE.includes(o.status)).sort((a, b) => a.pickup - b.pickup);
  show(`<div class="heading"><h1>Kitchen display</h1>
    <form id="claim-form" class="inline"><label for="token">Hand over token</label>
      <input id="token" name="token" placeholder="Scan QR or type token" autocomplete="off" required><button class="primary">Hand over</button></form></div>
  <div class="board">${ACTIVE.map(status => {
    const orders = queue.filter(o => o.status === status);
    return `<section><h2>${status} <span>${orders.length}</span></h2>${orders.map(o => `
      <article class="order ${status.toLowerCase()}">
        <p class="order-top"><strong>#${o.token}</strong><span>${clock(o.pickup)}</span></p>
        <ul>${o.lines.map(l => `<li><b>${l.quantity} ×</b> ${esc(l.name)}</li>`).join("")}</ul>
        ${o.note ? `<p class="note">${esc(o.note)}</p>` : ""}
        ${status === "Ready" ? "" : `<button class="primary" data-advance="${o.code}" data-from="${status}">${status === "Pending" ? "Start preparing" : "Mark ready"}</button>`}
      </article>`).join("") || `<p class="empty">No ${status.toLowerCase()} orders</p>`}</section>`;
  }).join("")}</div>`);
}
function advanceOrder(code, from) {
  data = load();
  const order = data.orders.find(o => o.code === code);
  if (order && order.status === from) { order.status = ACTIVE[ACTIVE.indexOf(from) + 1]; save(); }
  else say("That order was already updated.", "error");
  kitchenPage();
}
function claimOrder(text) {
  data = load();
  text = clean(text).toUpperCase();
  const matches = data.orders.filter(o => o.token === text || o.code === text);
  const order = matches.find(o => ACTIVE.includes(o.status)) || matches.at(-1);
  if (!order) say("No order found for this token.", "error");
  else if (order.status === "Claimed") say(`Token ${order.token} has already been collected.`, "error");
  else if (order.status !== "Ready") say(`Token ${order.token} is ${order.status}, so it cannot be handed over.`, "error");
  else { order.status = "Claimed"; save(); say(`Token ${order.token} handed over to ${order.studentName}.`); }
  kitchenPage();
}

// ---------- Screen 3: manage menu (CRUD) ----------

function managePage(editId = null, form = null, errors = {}) {
  const editing = data.items.find(i => i.id === editId);
  form = form || editing || { available: true };
  show(`<h1>Manage menu</h1><div class="split"><section class="panel"><table>
    <thead><tr><th>Item</th><th>Category</th><th class="num">Price</th><th class="num">Stock</th><th>Status</th><th></th></tr></thead>
    <tbody>${sortedItems().map(i => `<tr><td><strong>${esc(i.name)}</strong></td><td>${i.category}</td><td class="num">Rs ${i.price}</td><td class="num">${i.stock}</td>
      <td>${!i.available ? "Hidden" : i.stock === 0 ? "Out of stock" : "On sale"}</td>
      <td class="actions"><a href="#manage/${i.id}">Edit</a><button class="link" data-delete="${i.id}">Delete</button></td></tr>`).join("")
      || `<tr><td colspan="6">The menu is empty. Add the first item.</td></tr>`}</tbody></table></section>
  <form id="item-form" class="panel" data-id="${editing ? editing.id : ""}" novalidate>
    <h2>${editing ? "Edit " + esc(editing.name) : "Add an item"}</h2>
    <label>Name <input name="name" value="${esc(form.name)}">${errorText(errors.name)}</label>
    <label>Category <select name="category"><option value="">Choose a category</option>${options(CATEGORIES, form.category)}</select>${errorText(errors.category)}</label>
    <label>Price (PKR) <input name="price" inputmode="numeric" value="${esc(form.price)}">${errorText(errors.price)}</label>
    <label>Portions in stock <input name="stock" inputmode="numeric" value="${esc(form.stock)}">${errorText(errors.stock)}</label>
    <label class="check"><input type="checkbox" name="available" value="1" ${form.available ? "checked" : ""}> Show on student menu</label>
    <button class="primary">${editing ? "Save changes" : "Add item"}</button>${editing ? `<a href="#manage">Cancel</a>` : ""}
  </form></div>`);
}
function saveItem(form, id) {
  data = load();
  const errors = {}, name = clean(form.name), price = wholeNumber(form.price, 1, 5000), stock = wholeNumber(form.stock, 0, 1000);
  if (name.length < 2 || name.length > 40) errors.name = "Enter a name of 2 to 40 characters.";
  else if (data.items.some(i => i.id !== id && i.name.toLowerCase() === name.toLowerCase())) errors.name = "An item with this name already exists.";
  if (!CATEGORIES.includes(form.category)) errors.category = "Choose a category.";
  if (price === null) errors.price = "Enter a whole price from 1 to 5000 PKR.";
  if (stock === null) errors.stock = "Enter a whole number from 0 to 1000.";
  if (Object.keys(errors).length) return managePage(id, form, errors);
  const item = { name, category: form.category, price, stock, available: Boolean(form.available) };
  const existing = data.items.find(i => i.id === id);
  if (existing) Object.assign(existing, item); else data.items.push({ id: data.nextItem++, ...item });
  save();
  say(existing ? `${name} was updated.` : `${name} was added to the menu.`);
  go("#manage");
}
function deleteItem(id) {
  data = load();
  const item = data.items.find(i => i.id === id);
  if (!item || !confirm(`Delete ${item.name} from the menu?`)) return;
  data.items = data.items.filter(i => i.id !== id);
  save();
  say(`${item.name} was deleted.`);
  go("#manage");
}

// ---------- Events and navigation ----------

page.addEventListener("submit", event => {
  event.preventDefault();
  const form = Object.fromEntries(new FormData(event.target));
  if (event.target.id === "order-form") { data = load(); placeOrder(form); }
  if (event.target.id === "claim-form") claimOrder(form.token);
  if (event.target.id === "item-form") saveItem(form, Number(event.target.dataset.id) || null);
});
page.addEventListener("input", event => { if (event.target.dataset.price) showTotal(); });
page.addEventListener("click", event => {
  const button = event.target.closest("button");
  if (!button) return;
  const { tab, cancel, advance, from, delete: remove } = button.dataset;
  if (tab !== undefined) {
    category = tab;
    page.querySelectorAll("[data-tab]").forEach(b => b.setAttribute("aria-pressed", String(b === button)));
    page.querySelectorAll(".card").forEach(card => { card.hidden = category !== "" && card.dataset.category !== category; });
  }
  if (cancel) cancelOrder(cancel);
  if (advance) advanceOrder(advance, from);
  if (remove) deleteItem(Number(remove));
});
document.getElementById("reset").addEventListener("click", () => {
  if (!confirm("Delete all demo orders and restore the sample menu?")) return;
  data = freshData();
  save();
  say("Demo data was reset.");
  go("#menu");
});

function route() {
  data = load();
  const [name, id] = location.hash.slice(1).split("/");
  if (name === "order") orderPage(id);
  else if (name === "kitchen") kitchenPage();
  else if (name === "manage") managePage(Number(id) || null);
  else menuPage();
  document.querySelectorAll("nav a").forEach(a => {
    if (a.getAttribute("href") === "#" + (name || "menu")) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
}
addEventListener("hashchange", route);
// Another tab placed or changed an order: refresh the kitchen screen.
addEventListener("storage", () => { if (location.hash === "#kitchen" && !document.getElementById("token").value) route(); });
route();
