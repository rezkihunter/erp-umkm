/* ERP UMKM — frontend SPA vanilla JS.
   Dirancang mobile-first: alur utama kasir cukup tap-tap, tombol besar,
   status (total, stok, error) selalu terlihat jelas tanpa hover. */
"use strict";

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];

const state = {
  user: null,
  page: "dashboard",
  categories: [],
  customers: [],
  suppliers: [],
  products: [],
  cart: new Map(),          // product_id -> {product, qty}
  purchaseLines: [],        // [{product_id, name, qty, buy_price}]
  editingProductId: null,
};

const fmt = (n) => "Rp" + Number(n || 0).toLocaleString("id-ID");
const ppnOf = (dpp) => Math.round(dpp * 0.11);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const todayISO = () => new Date().toISOString().slice(0, 10);
const fmtDate = (iso) => {
  const d = new Date(iso);
  return isNaN(d) ? "-" : d.toLocaleDateString("id-ID", { day: "numeric", month: "short", year: "numeric" });
};
const canManage = () => ["admin", "akuntan"].includes(state.user?.role);

let toastTimer = null;
function toast(msg, isError = false) {
  const el = $("#toast");
  el.textContent = msg;
  el.className = "toast" + (isError ? " is-error" : "");
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.hidden = true; }, 3400);
}

async function api(path, options = {}) {
  const res = await fetch(path, {
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `Gagal (${res.status})`);
  return data;
}
const postJSON = (path, payload) =>
  api(path, { method: "POST", body: JSON.stringify(payload) });

function emptyState(icon, title, hint) {
  return `<div class="card empty"><span class="empty-icon">${icon}</span>
    <strong>${esc(title)}</strong><br><span class="hint">${esc(hint)}</span></div>`;
}

/* ================= App shell & navigasi ================= */

function applyRoleVisibility() {
  $$(".nav-btn[data-roles]").forEach((btn) => {
    const allowed = btn.dataset.roles.split(",").includes(state.user.role);
    btn.style.display = allowed ? "" : "none";
  });
}

function showApp(user) {
  state.user = user;
  $("#login-view").hidden = true;
  $("#app-view").hidden = false;
  $("#user-info").innerHTML = `👤 <strong>${esc(user.username)}</strong><br><span class="hint" style="color:#9fc6bb">${esc(user.role)}</span>`;
  $("#topbar-user").innerHTML =
    `${esc(user.username)} · ${esc(user.role)} ` +
    `<button id="topbar-logout" class="btn btn-ghost btn-sm" style="min-height:40px;margin-left:8px">Keluar</button>`;
  $("#topbar-logout").addEventListener("click", logout);
  applyRoleVisibility();
  go("dashboard");
}

function showLogin() {
  state.user = null;
  state.cart.clear();
  $("#app-view").hidden = true;
  $("#login-view").hidden = false;
  $("#login-password").value = "";
  $("#login-username").focus();
}

async function logout() {
  try { await api("/api/logout", { method: "POST" }); } catch (e) { /* tetap keluar di UI */ }
  showLogin();
}

function go(page) {
  const restricted = ["pembelian", "laporan", "jurnal"].includes(page);
  if (restricted && !canManage()) {
    toast("Halaman ini khusus Admin/Akuntan", true);
    page = "dashboard";
  }
  state.page = page;
  $$(".nav-btn[data-page]").forEach((b) =>
    b.classList.toggle("is-active", b.dataset.page === page));
  const renderers = {
    dashboard: renderDashboard, kasir: renderKasir, produk: renderProduk,
    pembelian: renderPembelian, laporan: renderLaporan, jurnal: renderJurnal,
  };
  renderers[page]().catch((e) => {
    $("#page").innerHTML = emptyState("⚠️", "Gagal memuat halaman", e.message);
  });
  window.scrollTo({ top: 0 });
}

/* ================= Login ================= */

$("#login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const btn = $("#login-btn");
  const errorEl = $("#login-error");
  errorEl.hidden = true;
  btn.disabled = true;
  btn.textContent = "Memproses…";
  try {
    const data = await postJSON("/api/login", {
      username: $("#login-username").value.trim(),
      password: $("#login-password").value,
    });
    showApp(data.user);
    toast(`Selamat datang, ${data.user.username}!`);
  } catch (err) {
    errorEl.textContent = err.message;
    errorEl.hidden = false;
  } finally {
    btn.disabled = false;
    btn.textContent = "Masuk";
  }
});

const DEMO = { admin: ["admin", "admin123"], kasir: ["kasir", "kasir123"], akuntan: ["akuntan", "akuntan123"] };
$$("[data-demo]").forEach((b) => b.addEventListener("click", () => {
  const [u, p] = DEMO[b.dataset.demo];
  $("#login-username").value = u;
  $("#login-password").value = p;
  $("#login-btn").focus();
}));

$("#logout-btn").addEventListener("click", logout);
document.addEventListener("click", (e) => {
  const nav = e.target.closest(".nav-btn[data-page]");
  if (nav && nav.style.display !== "none") go(nav.dataset.page);
});

/* ================= Dashboard ================= */

async function renderDashboard() {
  const page = $("#page");
  page.innerHTML = `<h2>Beranda</h2><p class="hint">Memuat…</p>`;
  const d = await api("/api/dashboard");
  const maxChart = Math.max(...d.chart_7d.map((c) => c.total), 1);

  page.innerHTML = `
    <h2>Beranda</h2>
    <div class="grid-stats">
      <div class="card"><div class="stat-label">Penjualan hari ini</div><div class="stat-value">${fmt(d.sales_today)}</div></div>
      <div class="card"><div class="stat-label">Penjualan bulan ini</div><div class="stat-value">${fmt(d.sales_month)}</div></div>
      <div class="card"><div class="stat-label">Kas saat ini</div><div class="stat-value">${fmt(d.kas)}</div></div>
      <div class="card"><div class="stat-label">Nilai persediaan</div><div class="stat-value">${fmt(d.inventory_value)}</div></div>
    </div>

    <h3 class="section-title">Penjualan 7 hari terakhir</h3>
    <div class="card"><div class="chart" role="img" aria-label="Grafik penjualan 7 hari terakhir">
      ${d.chart_7d.map((c) => `
        <div class="chart-col">
          <div class="chart-val">${c.total ? fmt(c.total) : ""}</div>
          <div class="chart-bar" style="height:${Math.max(3, Math.round((c.total / maxChart) * 100))}%" title="${esc(c.date)}: ${fmt(c.total)}"></div>
          <div class="chart-label">${new Date(c.date + "T00:00:00").toLocaleDateString("id-ID", { weekday: "short" })}</div>
        </div>`).join("")}
    </div></div>

    <div style="display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));margin-top:16px">
      <section>
        <h3 class="section-title" style="margin-top:4px">⚠️ Stok menipis (${d.low_stock.length})</h3>
        ${d.low_stock.length ? `<div class="card" style="padding-top:6px;padding-bottom:6px">${d.low_stock.map((p) => `
          <div class="list-row"><span><strong>${esc(p.name)}</strong><br><span class="hint">${esc(p.sku)}</span></span>
          <span class="badge badge-warn">Sisa ${p.stock} ${esc(p.unit)}</span></div>`).join("")}</div>`
          : emptyState("✅", "Semua stok aman", "Tidak ada produk di bawah stok minimum.")}
      </section>
      <section>
        <h3 class="section-title" style="margin-top:4px">Penjualan terakhir</h3>
        ${d.recent_sales.length ? `<div class="card" style="padding-top:6px;padding-bottom:6px">${d.recent_sales.map((s) => `
          <div class="list-row"><span><strong>${esc(s.invoice_no)}</strong><br><span class="hint">${fmtDate(s.date)} · ${esc(s.customer)}</span></span>
          <strong>${fmt(s.total)}</strong></div>`).join("")}</div>`
          : emptyState("🧾", "Belum ada penjualan", "Mulai transaksi pertama lewat menu Kasir.")}
      </section>
    </div>
    <button class="btn btn-primary btn-block btn-lg" style="margin-top:20px" onclick="go('kasir')">🧾 Mulai Penjualan</button>

    <h3 class="section-title">🔐 Ganti Password</h3>
    <section class="card">
      <form id="change-pw-form">
        <div class="form-grid">
          <div><label for="cp-current">Password saat ini *</label><input id="cp-current" type="password" autocomplete="current-password" required></div>
          <div><label for="cp-new">Password baru (min. 8 karakter) *</label><input id="cp-new" type="password" autocomplete="new-password" required minlength="8"></div>
        </div>
        <button class="btn btn-ghost btn-block" type="submit" style="margin-top:14px">Simpan Password Baru</button>
      </form>
    </section>

    ${state.user.role === "admin" ? `
    <h3 class="section-title">👥 Buat User Baru (Admin)</h3>
    <section class="card">
      <form id="create-user-form">
        <div class="form-grid">
          <div><label for="nu-username">Username *</label><input id="nu-username" required autocomplete="off"></div>
          <div><label for="nu-password">Password (min. 8 karakter) *</label><input id="nu-password" type="password" autocomplete="new-password" required minlength="8"></div>
          <div><label for="nu-role">Role</label>
            <select id="nu-role">
              <option value="kasir">Kasir — jualan saja</option>
              <option value="akuntan">Akuntan — laporan & jurnal</option>
              <option value="admin">Admin — semua akses</option>
            </select></div>
        </div>
        <button class="btn btn-ghost btn-block" type="submit" style="margin-top:14px">Buat User</button>
      </form>
    </section>` : ""}`;

  $("#change-pw-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await postJSON("/api/change-password", {
        current_password: $("#cp-current").value,
        new_password: $("#cp-new").value,
      });
      e.target.reset();
      toast("Password berhasil diganti");
    } catch (err) { toast(err.message, true); }
  });

  $("#create-user-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const res = await postJSON("/api/users", {
        username: $("#nu-username").value.trim(),
        password: $("#nu-password").value,
        role: $("#nu-role").value,
      });
      toast(`User ${res.user.username} dibuat sebagai ${res.user.role}`);
      e.target.reset();
    } catch (err) { toast(err.message, true); }
  });
}

/* ================= Kasir ================= */

async function loadProducts() {
  const [p, c] = await Promise.all([api("/api/products"), api("/api/customers")]);
  state.products = p.items;
  state.customers = c.items;
}

function cartTotals() {
  let subtotal = 0, ppn = 0;
  state.cart.forEach(({ product, qty }) => {
    const line = qty * product.sell_price;
    subtotal += line;
    if (product.ppn_applicable) ppn += ppnOf(line);
  });
  return { subtotal, ppn, total: subtotal + ppn };
}

function renderTiles(query = "") {
  const box = $("#product-tiles");
  if (!box) return;
  const q = query.trim().toLowerCase();
  const items = state.products.filter((p) =>
    !q || p.name.toLowerCase().includes(q) || p.sku.toLowerCase().includes(q));
  if (!items.length) {
    box.innerHTML = `<p class="hint" style="grid-column:1/-1">Tidak ada produk yang cocok. Coba kata kunci lain.</p>`;
    return;
  }
  box.innerHTML = items.map((p) => `
    <button type="button" class="product-tile" data-add="${p.id}" ${p.stock <= 0 ? "disabled" : ""}
      aria-label="Tambah ${esc(p.name)} ke keranjang">
      <span class="p-name">${esc(p.name)}</span>
      <span class="p-price">${fmt(p.sell_price)}${p.ppn_applicable ? ' <span class="hint">+PPN</span>' : ""}</span>
      <span class="p-stock">${p.stock <= 0 ? "Stok habis" : `Stok: ${p.stock} ${esc(p.unit)}`}${p.stock > 0 && p.low_stock ? " · ⚠️ menipis" : ""}</span>
    </button>`).join("");
}

function renderCart() {
  const box = $("#cart-box");
  if (!box) return;
  const lines = [...state.cart.values()];
  if (!lines.length) {
    box.innerHTML = `<div class="empty"><span class="empty-icon">🛒</span>Keranjang kosong<br>
      <span class="hint">Ketuk produk di kiri untuk menambahkan.</span></div>`;
    $("#pay-btn") && ($("#pay-btn").disabled = true);
    return;
  }
  const t = cartTotals();
  box.innerHTML = lines.map(({ product, qty }) => `
    <div class="cart-line">
      <div><strong>${esc(product.name)}</strong><br>
        <span class="hint">${fmt(product.sell_price)} × ${qty} = <strong>${fmt(qty * product.sell_price)}</strong></span></div>
      <div class="qty-controls">
        <button type="button" class="qty-btn" data-dec="${product.id}" aria-label="Kurangi">−</button>
        <span class="qty-val">${qty}</span>
        <button type="button" class="qty-btn" data-inc="${product.id}" aria-label="Tambah">+</button>
        <button type="button" class="qty-btn" data-remove="${product.id}" aria-label="Hapus" style="color:var(--danger)">🗑</button>
      </div>
    </div>`).join("") + `
    <div class="cart-total-row"><span>Subtotal (DPP)</span><strong>${fmt(t.subtotal)}</strong></div>
    <div class="cart-total-row"><span>PPN 11%</span><strong>${fmt(t.ppn)}</strong></div>
    <div class="cart-total-row cart-grand"><span>Total bayar</span><span>${fmt(t.total)}</span></div>`;
  const pay = $("#pay-btn");
  if (pay) pay.disabled = false;
}

async function renderKasir() {
  const page = $("#page");
  page.innerHTML = `<h2>Kasir / Penjualan</h2><p class="hint">Memuat produk…</p>`;
  await loadProducts();
  page.innerHTML = `
    <h2>Kasir / Penjualan</h2>
    <div class="kasir-layout">
      <section>
        <div class="toolbar"><input id="kasir-search" class="grow" type="search"
          placeholder="🔍 Cari produk atau SKU…" enterkeyhint="search" aria-label="Cari produk"></div>
        <div id="product-tiles" class="product-grid"></div>
      </section>
      <section class="card" aria-label="Keranjang">
        <h3 style="margin:0 0 6px">🛒 Keranjang</h3>
        <label for="sale-customer">Pelanggan</label>
        <select id="sale-customer">
          <option value="">Umum (tunai)</option>
          ${state.customers.map((c) => `<option value="${c.id}">${esc(c.name)}</option>`).join("")}
        </select>
        <div id="cart-box"></div>
        <button id="pay-btn" class="btn btn-primary btn-block btn-lg" style="margin-top:16px" disabled>💵 Bayar & Simpan</button>
        <p class="hint" style="margin-bottom:0">Penjualan tunai: stok berkurang & jurnal (Kas, HPP, PPN) dibuat otomatis.</p>
      </section>
    </div>`;

  renderTiles();
  renderCart();

  $("#kasir-search").addEventListener("input", (e) => renderTiles(e.target.value));
  $("#product-tiles").addEventListener("click", (e) => {
    const btn = e.target.closest("[data-add]");
    if (!btn) return;
    const product = state.products.find((p) => p.id === Number(btn.dataset.add));
    const line = state.cart.get(product.id);
    const nextQty = (line?.qty || 0) + 1;
    if (nextQty > product.stock) { toast(`Stok ${product.name} hanya ${product.stock}`, true); return; }
    state.cart.set(product.id, { product, qty: nextQty });
    renderCart();
  });
  $("#cart-box").addEventListener("click", (e) => {
    const inc = e.target.closest("[data-inc]");
    const dec = e.target.closest("[data-dec]");
    const rem = e.target.closest("[data-remove]");
    if (inc) {
      const line = state.cart.get(Number(inc.dataset.inc));
      if (line.qty + 1 > line.product.stock) { toast(`Stok ${line.product.name} hanya ${line.product.stock}`, true); return; }
      line.qty++; renderCart();
    } else if (dec) {
      const id = Number(dec.dataset.dec);
      const line = state.cart.get(id);
      if (line.qty <= 1) state.cart.delete(id); else line.qty--;
      renderCart();
    } else if (rem) {
      state.cart.delete(Number(rem.dataset.remove)); renderCart();
    }
  });
  $("#pay-btn").addEventListener("click", async (e) => {
    const btn = e.currentTarget;
    btn.disabled = true; btn.textContent = "Memproses…";
    try {
      const customerVal = $("#sale-customer").value;
      const sale = await postJSON("/api/sales", {
        customer_id: customerVal ? Number(customerVal) : null,
        items: [...state.cart.values()].map(({ product, qty }) =>
          ({ product_id: product.id, qty })),
      });
      state.cart.clear();
      await loadProducts();
      renderTiles($("#kasir-search").value);
      renderCart();
      showInvoice(sale.item);
      toast(`Terjual! ${sale.item.invoice_no} · ${fmt(sale.item.total)}`);
    } catch (err) {
      toast(err.message, true);
    } finally {
      btn.disabled = state.cart.size === 0;
      btn.textContent = "💵 Bayar & Simpan";
    }
  });
}

function invoiceHTML(sale) {
  return `
    <p style="margin:0"><strong>${esc(sale.invoice_no)}</strong> · ${fmtDate(sale.date)}<br>
    <span class="hint">Pelanggan: ${esc(sale.customer_name || sale.customer || "Umum")}</span></p>
    <div class="table-wrap" style="margin-top:12px"><table class="invoice-table">
      <thead><tr><th>Barang</th><th class="right">Qty</th><th class="right">Harga</th><th class="right">Subtotal</th></tr></thead>
      <tbody>${(sale.items || []).map((i) => {
        const p = state.products.find((x) => x.id === i.product_id);
        return `<tr><td>${esc(p ? p.name : "Produk #" + i.product_id)}</td>
          <td class="right">${i.qty}</td><td class="right">${fmt(i.sell_price)}</td>
          <td class="right">${fmt(i.qty * i.sell_price)}</td></tr>`;
      }).join("")}</tbody></table></div>
    <div class="cart-total-row"><span>Subtotal (DPP)</span><strong>${fmt(sale.subtotal)}</strong></div>
    <div class="cart-total-row"><span>PPN 11%</span><strong>${fmt(sale.ppn_amount)}</strong></div>
    <div class="cart-total-row cart-grand"><span>Total</span><span>${fmt(sale.total)}</span></div>`;
}

function showInvoice(sale) {
  $("#modal-title").textContent = "✅ Penjualan Berhasil";
  $("#modal-body").innerHTML = invoiceHTML(sale);
  $("#print-area").innerHTML = `<h2>ERP UMKM</h2>${invoiceHTML(sale)}<p class="hint">Terima kasih sudah berbelanja.</p>`;
  $("#modal").hidden = false;
  $("#modal-close").focus();
}
$("#modal-close").addEventListener("click", () => { $("#modal").hidden = true; });
$("#modal-print").addEventListener("click", () => window.print());
$("#modal").addEventListener("click", (e) => { if (e.target.id === "modal") $("#modal").hidden = true; });

/* ================= Produk ================= */

async function renderProduk() {
  const page = $("#page");
  page.innerHTML = `<h2>Produk</h2><p class="hint">Memuat…</p>`;
  const [p, c] = await Promise.all([api("/api/products"), api("/api/categories")]);
  state.products = p.items;
  state.categories = c.items;

  const form = canManage() ? `
    <section class="card" aria-label="Form produk">
      <h3 id="product-form-title" style="margin-top:0">Tambah Produk</h3>
      <form id="product-form">
        <div class="form-grid">
          <div><label for="p-sku">SKU *</label><input id="p-sku" required placeholder="mis. SMB-004"></div>
          <div><label for="p-name">Nama produk *</label><input id="p-name" required placeholder="mis. Beras 5kg"></div>
          <div><label for="p-cat">Kategori</label>
            <select id="p-cat"><option value="">— Tanpa kategori —</option>
            ${state.categories.map((x) => `<option value="${x.id}">${esc(x.name)}</option>`).join("")}</select></div>
          <div><label for="p-unit">Satuan</label><input id="p-unit" value="pcs"></div>
          <div><label for="p-buy">Harga beli (Rp, di luar PPN)</label><input id="p-buy" type="number" min="0" step="1" inputmode="numeric" value="0"></div>
          <div><label for="p-sell">Harga jual (Rp, di luar PPN)</label><input id="p-sell" type="number" min="0" step="1" inputmode="numeric" value="0"></div>
          <div><label for="p-stock">Stok awal</label><input id="p-stock" type="number" min="0" step="1" inputmode="numeric" value="0">
            <span class="hint">Isi stok lewat menu Pembelian agar jurnal persediaan rapi.</span></div>
          <div><label for="p-min">Stok minimum (peringatan)</label><input id="p-min" type="number" min="0" step="1" inputmode="numeric" value="5"></div>
        </div>
        <label class="checkbox-row"><input id="p-ppn" type="checkbox" checked> Kena PPN 11%</label>
        <div style="display:flex;gap:10px;margin-top:16px;flex-wrap:wrap">
          <button type="submit" class="btn btn-primary" id="product-submit" style="flex:1 1 200px">Simpan Produk</button>
          <button type="button" class="btn btn-ghost" id="product-cancel" hidden>Batal Edit</button>
        </div>
      </form>
    </section>` : "";

  page.innerHTML = `
    <h2>Produk</h2>
    ${form}
    <h3 class="section-title">Daftar Produk (${state.products.length})</h3>
    <div class="toolbar"><input id="product-search" class="grow" type="search" placeholder="🔍 Cari nama / SKU…" aria-label="Cari produk"></div>
    <div id="product-list"></div>`;

  const drawList = (query = "") => {
    const q = query.trim().toLowerCase();
    const items = state.products.filter((x) =>
      !q || x.name.toLowerCase().includes(q) || x.sku.toLowerCase().includes(q));
    $("#product-list").innerHTML = items.length ? `
      <div class="table-wrap card" style="padding:0"><table>
        <thead><tr><th>Produk</th><th class="right">Harga Jual</th><th class="right">Stok</th><th>PPN</th>${canManage() ? "<th>Aksi</th>" : ""}</tr></thead>
        <tbody>${items.map((x) => `<tr>
          <td><strong>${esc(x.name)}</strong><br><span class="hint">${esc(x.sku)}${x.category ? " · " + esc(x.category) : ""}</span></td>
          <td class="right nowrap">${fmt(x.sell_price)}</td>
          <td class="right nowrap">${x.stock} ${esc(x.unit)} ${x.low_stock ? '<span class="badge badge-warn">Menipis</span>' : ""}</td>
          <td>${x.ppn_applicable ? '<span class="badge">11%</span>' : '<span class="muted">Tidak</span>'}</td>
          ${canManage() ? `<td><button type="button" class="btn btn-ghost btn-sm" data-edit-product="${x.id}">Edit</button></td>` : ""}
        </tr>`).join("")}</tbody></table></div>`
      : emptyState("📦", "Tidak ada produk", "Tambah produk lewat form di atas, atau ubah kata kunci pencarian.");
  };
  drawList();
  $("#product-search").addEventListener("input", (e) => drawList(e.target.value));

  if (!canManage()) return;

  const setEditing = (prod) => {
    state.editingProductId = prod ? prod.id : null;
    $("#product-form-title").textContent = prod ? `Edit: ${prod.name}` : "Tambah Produk";
    $("#product-submit").textContent = prod ? "Simpan Perubahan" : "Simpan Produk";
    $("#product-cancel").hidden = !prod;
    $("#p-stock").disabled = !!prod; // stok diubah lewat Pembelian, bukan di sini
    if (prod) {
      $("#p-sku").value = prod.sku; $("#p-sku").disabled = true;
      $("#p-name").value = prod.name;
      $("#p-cat").value = prod.category_id || "";
      $("#p-unit").value = prod.unit;
      $("#p-buy").value = prod.buy_price;
      $("#p-sell").value = prod.sell_price;
      $("#p-stock").value = prod.stock;
      $("#p-min").value = prod.min_stock;
      $("#p-ppn").checked = prod.ppn_applicable;
      $("#p-name").focus();
      $("#product-form").scrollIntoView({ behavior: "smooth", block: "start" });
    }
  };

  $("#product-list").addEventListener("click", (e) => {
    const btn = e.target.closest("[data-edit-product]");
    if (btn) setEditing(state.products.find((x) => x.id === Number(btn.dataset.editProduct)));
  });
  $("#product-cancel").addEventListener("click", () => {
    $("#product-form").reset();
    $("#p-ppn").checked = true;
    $("#p-sku").disabled = false;
    setEditing(null);
  });
  $("#product-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
      sku: $("#p-sku").value.trim(), name: $("#p-name").value.trim(),
      category_id: $("#p-cat").value ? Number($("#p-cat").value) : null,
      unit: $("#p-unit").value.trim() || "pcs",
      buy_price: Number($("#p-buy").value || 0),
      sell_price: Number($("#p-sell").value || 0),
      min_stock: Number($("#p-min").value || 5),
      ppn_applicable: $("#p-ppn").checked,
    };
    try {
      if (state.editingProductId) {
        await api(`/api/products/${state.editingProductId}`,
          { method: "PUT", body: JSON.stringify(payload) });
        toast("Produk diperbarui");
      } else {
        payload.stock = Number($("#p-stock").value || 0);
        await postJSON("/api/products", payload);
        toast("Produk ditambahkan");
      }
      renderProduk();
    } catch (err) { toast(err.message, true); }
  });
}

/* ================= Pembelian ================= */

function renderPurchaseLines() {
  const box = $("#purchase-lines");
  if (!box) return;
  if (!state.purchaseLines.length) {
    box.innerHTML = `<p class="hint" style="margin:12px 0 0">Belum ada barang. Pilih produk, isi qty, lalu ketuk “Tambah Barang”.</p>`;
  } else {
    box.innerHTML = `<div class="table-wrap" style="margin-top:12px"><table style="min-width:420px">
      <thead><tr><th>Barang</th><th class="right">Qty</th><th class="right">Harga Beli</th><th class="right">Subtotal</th><th></th></tr></thead>
      <tbody>${state.purchaseLines.map((l, idx) => `<tr>
        <td>${esc(l.name)}</td><td class="right">${l.qty}</td>
        <td class="right">${fmt(l.buy_price)}</td><td class="right">${fmt(l.qty * l.buy_price)}</td>
        <td><button type="button" class="btn btn-ghost btn-sm" data-remove-line="${idx}" aria-label="Hapus baris">🗑</button></td>
      </tr>`).join("")}</tbody></table></div>`;
  }
  const btn = $("#submit-purchase");
  if (btn) btn.disabled = !state.purchaseLines.length;
}

async function renderPembelian() {
  const page = $("#page");
  page.innerHTML = `<h2>Pembelian</h2><p class="hint">Memuat…</p>`;
  const [sup, prod, pur] = await Promise.all([
    api("/api/suppliers"), api("/api/products"), api("/api/purchases")]);
  state.suppliers = sup.items;
  state.products = prod.items;

  page.innerHTML = `
    <h2>Pembelian Stok</h2>
    <section class="card">
      <div class="form-grid">
        <div><label for="buy-date">Tanggal</label><input id="buy-date" type="date" value="${todayISO()}"></div>
        <div><label for="buy-supplier">Supplier</label>
          <select id="buy-supplier">
            <option value="">— Pilih supplier —</option>
            ${state.suppliers.map((s) => `<option value="${s.id}">${esc(s.name)}</option>`).join("")}
          </select></div>
        <div><label for="buy-product">Produk</label>
          <select id="buy-product">
            <option value="">— Pilih produk —</option>
            ${state.products.map((p) => `<option value="${p.id}">${esc(p.name)} (stok ${p.stock})</option>`).join("")}
          </select></div>
        <div><label for="buy-qty">Qty</label><input id="buy-qty" type="number" min="1" step="1" inputmode="numeric" value="1"></div>
        <div><label for="buy-price">Harga beli per unit (Rp, di luar PPN)</label>
          <input id="buy-price" type="number" min="0" step="1" inputmode="numeric" value="0"></div>
      </div>
      <button id="add-line" class="btn btn-ghost btn-block" style="margin-top:16px">➕ Tambah Barang ke Pembelian</button>
      <div id="purchase-lines"></div>
      <button id="submit-purchase" class="btn btn-primary btn-block btn-lg" style="margin-top:16px" disabled>Simpan Pembelian</button>
      <p class="hint">Menyimpan akan menambah stok dan membuat jurnal: Persediaan + PPN Masukan, lawan Kas.</p>
    </section>
    <h3 class="section-title">Pembelian Terakhir</h3>
    ${pur.items.length ? `<div class="table-wrap card" style="padding:0"><table>
      <thead><tr><th>Tanggal</th><th>Supplier</th><th class="right">PPN</th><th class="right">Total</th></tr></thead>
      <tbody>${pur.items.map((x) => `<tr><td class="nowrap">${fmtDate(x.date)}</td><td>${esc(x.supplier || "-")}</td>
        <td class="right">${fmt(x.ppn_amount)}</td><td class="right"><strong>${fmt(x.total)}</strong></td></tr>`).join("")}</tbody></table></div>`
      : emptyState("🚚", "Belum ada pembelian", "Pembelian pertama akan muncul di sini.")}`;

  state.purchaseLines = [];
  renderPurchaseLines();

  $("#buy-product").addEventListener("change", (e) => {
    const p = state.products.find((x) => x.id === Number(e.target.value));
    if (p) $("#buy-price").value = p.buy_price;
  });
  $("#add-line").addEventListener("click", () => {
    const pid = Number($("#buy-product").value);
    const qty = Number($("#buy-qty").value || 0);
    const price = Number($("#buy-price").value || 0);
    const prod = state.products.find((x) => x.id === pid);
    if (!prod) return toast("Pilih produk dulu", true);
    if (qty < 1) return toast("Qty minimal 1", true);
    const existing = state.purchaseLines.find((l) => l.product_id === pid);
    if (existing) { existing.qty += qty; existing.buy_price = price; }
    else state.purchaseLines.push({ product_id: pid, name: prod.name, qty, buy_price: price });
    renderPurchaseLines();
  });
  $("#purchase-lines").addEventListener("click", (e) => {
    const btn = e.target.closest("[data-remove-line]");
    if (btn) { state.purchaseLines.splice(Number(btn.dataset.removeLine), 1); renderPurchaseLines(); }
  });
  $("#submit-purchase").addEventListener("click", async (e) => {
    const btn = e.currentTarget;
    btn.disabled = true; btn.textContent = "Menyimpan…";
    try {
      const supplierVal = $("#buy-supplier").value;
      const res = await postJSON("/api/purchases", {
        supplier_id: supplierVal ? Number(supplierVal) : null,
        date: $("#buy-date").value ? $("#buy-date").value + "T00:00:00" : undefined,
        items: state.purchaseLines.map((l) => ({ product_id: l.product_id, qty: l.qty, buy_price: l.buy_price })),
      });
      toast(`Pembelian tersimpan · total ${fmt(res.item.total)}`);
      state.purchaseLines = [];
      renderPembelian();
    } catch (err) {
      toast(err.message, true);
      btn.disabled = false; btn.textContent = "Simpan Pembelian";
    }
  });
}

/* ================= Laporan ================= */

async function renderLaporan() {
  const page = $("#page");
  page.innerHTML = `<h2>Laporan</h2><p class="hint">Memuat…</p>`;
  const [lr, ne, pp] = await Promise.all([
    api("/api/reports/laba-rugi"), api("/api/reports/neraca"), api("/api/reports/ppn")]);
  const L = lr.report, N = ne.report, P = pp.report;

  page.innerHTML = `
    <h2>Laporan Keuangan</h2>
    <div class="grid-stats">
      <div class="card"><div class="stat-label">Laba bersih</div>
        <div class="stat-value" style="color:${L.laba_bersih >= 0 ? "var(--ok)" : "var(--danger)"}">${fmt(L.laba_bersih)}</div></div>
      <div class="card"><div class="stat-label">Total aset</div><div class="stat-value">${fmt(N.total_aset)}</div></div>
      <div class="card"><div class="stat-label">PPN kurang bayar</div><div class="stat-value">${fmt(P.kurang_bayar)}</div></div>
    </div>

    <h3 class="section-title">Laba Rugi</h3>
    <div class="card">
      <div class="cart-total-row"><span>Pendapatan penjualan</span><strong>${fmt(L.pendapatan)}</strong></div>
      <div class="cart-total-row"><span>Harga pokok penjualan</span><strong>(${fmt(L.hpp)})</strong></div>
      <div class="cart-total-row"><span>Laba bruto</span><strong>${fmt(L.laba_bruto)}</strong></div>
      <div class="cart-total-row"><span>Beban operasional</span><strong>(${fmt(L.beban_operasional)})</strong></div>
      <div class="cart-total-row cart-grand"><span>Laba bersih</span><span>${fmt(L.laba_bersih)}</span></div>
    </div>

    <h3 class="section-title">Neraca ${N.balanced ? '<span class="badge badge-ok">✓ Balance</span>' : '<span class="badge badge-danger">Selisih ' + fmt(Math.abs(N.difference)) + "</span>"}</h3>
    <div class="card">
      <div class="cart-total-row"><span>Kas</span><strong>${fmt(N.kas)}</strong></div>
      <div class="cart-total-row"><span>Persediaan</span><strong>${fmt(N.persediaan)}</strong></div>
      <div class="cart-total-row"><span>PPN masukan</span><strong>${fmt(N.ppn_masukan)}</strong></div>
      <div class="cart-total-row cart-grand"><span>Total aset</span><span>${fmt(N.total_aset)}</span></div>
      <div class="cart-total-row" style="margin-top:14px"><span>PPN keluaran (kewajiban)</span><strong>${fmt(N.ppn_keluaran)}</strong></div>
      <div class="cart-total-row"><span>Modal + laba berjalan</span><strong>${fmt(N.modal)}</strong></div>
      <div class="cart-total-row cart-grand"><span>Total liabilitas + ekuitas</span><span>${fmt(N.total_liabilitas_ekuitas)}</span></div>
    </div>

    <h3 class="section-title">Rekap PPN</h3>
    <div class="card">
      <div class="cart-total-row"><span>PPN masukan (dari pembelian)</span><strong>${fmt(P.ppn_masukan)}</strong></div>
      <div class="cart-total-row"><span>PPN keluaran (dari penjualan)</span><strong>${fmt(P.ppn_keluaran)}</strong></div>
      <div class="cart-total-row cart-grand"><span>Kurang bayar</span><span>${fmt(P.kurang_bayar)}</span></div>
      <div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:16px">
        <a class="btn btn-primary" style="flex:1 1 200px;text-decoration:none" href="/api/export/transactions.csv" download>⬇️ CSV Transaksi (Coretax-ready)</a>
        <a class="btn btn-ghost" style="flex:1 1 200px;text-decoration:none" href="/api/export/ppn.csv" download>⬇️ CSV Rekap PPN</a>
      </div>
      <p class="hint">File CSV siap diolah/diimpor sesuai format Coretax. Submit resmi ke DJP dilakukan lewat Coretax/email sertifikat elektronik perusahaanmu.</p>
    </div>

    <h3 class="section-title">Catat Beban Operasional</h3>
    <section class="card">
      <form id="expense-form">
        <div class="form-grid">
          <div><label for="exp-desc">Keterangan *</label><input id="exp-desc" required placeholder="mis. Bayar listrik toko"></div>
          <div><label for="exp-amount">Jumlah (Rp) *</label><input id="exp-amount" type="number" min="1" step="1" inputmode="numeric" required placeholder="150000"></div>
        </div>
        <p class="hint">Jurnal otomatis: Beban Operasional (D) lawan Kas (K).</p>
        <button class="btn btn-primary btn-block" type="submit" style="margin-top:8px">Simpan Beban</button>
      </form>
    </section>`;

  $("#expense-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const amount = Number($("#exp-amount").value || 0);
    if (amount < 1) return toast("Jumlah beban harus lebih dari 0", true);
    try {
      await postJSON("/api/journals/manual", {
        description: $("#exp-desc").value.trim(),
        lines: [
          { account_code: "502", debit: amount, credit: 0 },
          { account_code: "101", debit: 0, credit: amount },
        ],
      });
      toast("Beban tersimpan — laporan diperbarui");
      renderLaporan();
    } catch (err) { toast(err.message, true); }
  });
}

/* ================= Jurnal ================= */

async function renderJurnal() {
  const page = $("#page");
  page.innerHTML = `<h2>Jurnal Umum</h2><p class="hint">Memuat…</p>`;
  const data = await api("/api/journals");
  page.innerHTML = `
    <h2>Jurnal Umum</h2>
    <p class="hint">Ketuk untuk rincian. Semua jurnal wajib balance (debit = kredit).</p>
    ${data.items.length ? data.items.map((j) => `
      <details class="card" style="margin-bottom:12px;padding:0 18px">
        <summary style="min-height:52px;display:flex;align-items:center;gap:10px;cursor:pointer;flex-wrap:wrap">
          <strong>#${j.id} ${esc(j.description)}</strong>
          <span class="hint">${fmtDate(j.date)}</span>
          <span class="badge">${esc(j.source_type)}</span>
          <span class="badge ${j.balanced ? "badge-ok" : "badge-danger"}">${fmt(j.total_debit)}</span>
        </summary>
        <div class="table-wrap" style="padding-bottom:14px"><table style="min-width:420px">
          <thead><tr><th>Kode</th><th>Akun</th><th class="right">Debit</th><th class="right">Kredit</th></tr></thead>
          <tbody>${j.lines.map((l) => `<tr><td>${esc(l.account_code)}</td><td>${esc(l.account_name)}</td>
            <td class="right">${l.debit ? fmt(l.debit) : "—"}</td>
            <td class="right">${l.credit ? fmt(l.credit) : "—"}</td></tr>`).join("")}</tbody>
        </table></div>
      </details>`).join("")
      : emptyState("📒", "Belum ada jurnal", "Jurnal muncul otomatis dari penjualan & pembelian.")}`;
}

/* ================= Init ================= */

(async function init() {
  try {
    const data = await api("/api/me");
    showApp(data.user);
  } catch (e) {
    showLogin();
  }
})();
