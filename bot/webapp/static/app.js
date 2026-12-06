const tg = window.Telegram && window.Telegram.WebApp ? window.Telegram.WebApp : null;
if (tg) {
  tg.ready();
  tg.expand();
}

const I18N = {
  fa: {
    dir: "rtl",
    title: "فروشگاه VPN",
    wallet_avail: "موجودی آزاد",
    wallet_blocked: "بلوکه تمدید",
    tab_services: "سرویس‌ها",
    tab_shop: "خرید",
    tab_wallet: "کیف پول",
    tab_apps: "اپ و آموزش",
    tab_admin: "مدیریت",
    no_services: "هنوز سرویسی ندارید. از بخش خرید اولین سرویس خود را تهیه کنید.",
    copy: "📋 کپی لینک",
    copied: "✅ لینک کپی شد!",
    qr: "📱 QR کد",
    one_click: "⚡ اتصال یک‌کلیکی",
    reset_link: "🔐 ریست لینک",
    renew: "🔄 تمدید",
    extra_gb: "➕ ترافیک اضافه",
    auto_renew_on: "🟢 تمدید خودکار: فعال",
    auto_renew_off: "⚪ تمدید خودکار: خاموش",
    unlimited: "نامحدود",
    no_expiry: "بدون محدودیت زمانی",
    days_left: "روز مانده",
    buy_now: "💳 خرید سریع",
    custom_gb: "حجم دلخواه (GB)",
    topup_title: "شارژ کیف پول",
    amount_toman: "مبلغ (تومان)",
    gifts_title: "🎁 کادو و کارت هدیه",
    redeem_code: "🎟 ثبت کد هدیه",
    send_gift: "🎁 ارسال کادو",
    regen_free: "🔄 تولید مجدد کد (رایگان)",
    support_title: "💬 تیکت پشتیبانی",
    send_ticket: "ارسال تیکت",
    admin_receipts: "رسیدهای در انتظار",
    admin_users: "جستجوی کاربر",
    admin_backup: "💾 بکاپ لحظه‌ای",
    admin_toggles: "🎛 کنترل قابلیت‌ها",
    accept: "✅ تأیید",
    reject: "❌ رد",
  },
  en: {
    dir: "ltr",
    title: "VPN Store",
    wallet_avail: "Available Balance",
    wallet_blocked: "Reserved Auto-Renew",
    tab_services: "Services",
    tab_shop: "Shop",
    tab_wallet: "Wallet",
    tab_apps: "Apps & Guides",
    tab_admin: "Admin",
    no_services: "No active services yet. Browse Shop to get started.",
    copy: "📋 Copy Link",
    copied: "✅ Copied!",
    qr: "📱 QR Code",
    one_click: "⚡ 1-Click Connect",
    reset_link: "🔐 Reset Link",
    renew: "🔄 Renew",
    extra_gb: "➕ Extra GB",
    auto_renew_on: "🟢 Auto-Renew: ON",
    auto_renew_off: "⚪ Auto-Renew: OFF",
    unlimited: "Unlimited",
    no_expiry: "No Expiry",
    days_left: "days left",
    buy_now: "💳 Buy Now",
    custom_gb: "Custom Traffic (GB)",
    topup_title: "Wallet Top-Up",
    amount_toman: "Amount (Toman)",
    gifts_title: "🎁 Gifts & Vouchers",
    redeem_code: "🎟 Redeem Code",
    send_gift: "🎁 Send Gift",
    regen_free: "🔄 Regenerate Code (Free)",
    support_title: "💬 Support Tickets",
    send_ticket: "Submit Ticket",
    admin_receipts: "Pending Receipts",
    admin_users: "Search Users",
    admin_backup: "💾 Instant Backup",
    admin_toggles: "🎛 Feature Toggles",
    accept: "✅ Accept",
    reject: "❌ Reject",
  },
  de: {
    dir: "ltr",
    title: "VPN Shop",
    wallet_avail: "Verfügbares Guthaben",
    wallet_blocked: "Reserviert",
    tab_services: "Dienste",
    tab_shop: "Shop",
    tab_wallet: "Wallet",
    tab_apps: "Apps & Hilfe",
    tab_admin: "Admin",
    no_services: "Noch keine Dienste vorhanden. Besuchen Sie den Shop.",
    copy: "📋 Kopieren",
    copied: "✅ Kopiert!",
    qr: "📱 QR-Code",
    one_click: "⚡ 1-Klick-Start",
    reset_link: "🔐 Link Reset",
    renew: "🔄 Verlängern",
    extra_gb: "➕ Extra GB",
    auto_renew_on: "🟢 Auto-Verlängerung: AN",
    auto_renew_off: "⚪ Auto-Verlängerung: AUS",
    unlimited: "Unbegrenzt",
    no_expiry: "Kein Ablauf",
    days_left: "Tage übrig",
    buy_now: "💳 Jetzt kaufen",
    custom_gb: "Wunsch-Traffic (GB)",
    topup_title: "Guthaben aufladen",
    amount_toman: "Betrag (Toman)",
    gifts_title: "🎁 Geschenke & Codes",
    redeem_code: "🎟 Code einlösen",
    send_gift: "🎁 Geschenk senden",
    regen_free: "🔄 Code neu erzeugen",
    support_title: "💬 Support-Tickets",
    send_ticket: "Ticket senden",
    admin_receipts: "Offene Belege",
    admin_users: "Nutzer suchen",
    admin_backup: "💾 Sofort-Backup",
    admin_toggles: "🎛 Funktionen",
    accept: "✅ Annehmen",
    reject: "❌ Ablehnen",
  },
};

let state = {
  me: null,
  lang: "fa",
  tab: "services",
  catalog: null,
  appsData: null,
  selectedCat: "all",
  selectedCt: null,
};

function t(key) {
  const dict = I18N[state.lang] || I18N.fa;
  return dict[key] || I18N.en[key] || key;
}

function fmtMoney(toman) {
  if (!state.me) return `${Number(toman || 0).toLocaleString()} T`;
  const c = state.me.currency || "IRT";
  if (c === "EUR") return `€${(toman / Math.max(1, state.me.eur_rate)).toFixed(2)}`;
  if (c === "USD") return `$${(toman / Math.max(1, state.me.usd_rate)).toFixed(2)}`;
  return `${Number(toman || 0).toLocaleString()} ${state.lang === "fa" ? "تومان" : "Toman"}`;
}

function fmtBytes(b) {
  const gb = (b || 0) / (1024 ** 3);
  return gb >= 1 ? `${gb.toFixed(2)} GB` : `${((b || 0) / (1024 ** 2)).toFixed(0)} MB`;
}

function showToast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(window.__toastT);
  window.__toastT = setTimeout(() => el.classList.add("hidden"), 2600);
}

function openModal(title, htmlContent) {
  document.getElementById("modal-title").textContent = title;
  document.getElementById("modal-body").innerHTML = htmlContent;
  document.getElementById("modal-backdrop").classList.remove("hidden");
}

function closeModal() {
  document.getElementById("modal-backdrop").classList.add("hidden");
}

document.getElementById("modal-close").onclick = closeModal;
document.getElementById("modal-backdrop").onclick = (e) => {
  if (e.target.id === "modal-backdrop") closeModal();
};

async function api(path, opts = {}) {
  const initData = tg ? tg.initData : "";
  const headers = Object.assign(
    { "Content-Type": "application/json", "X-Telegram-Init-Data": initData },
    opts.headers || {}
  );
  const res = await fetch(path, Object.assign({}, opts, { headers }));
  if (!res.ok) {
    let errMsg = `HTTP ${res.status}`;
    try {
      const j = await res.json();
      errMsg = j.detail || errMsg;
    } catch (_) {}
    throw new Error(errMsg);
  }
  return res.json();
}

function applyLangUI() {
  const dict = I18N[state.lang] || I18N.fa;
  document.documentElement.lang = state.lang;
  document.documentElement.dir = dict.dir;
  document.getElementById("lang-select").value = state.lang;
  document.getElementById("hdr-title").textContent = dict.title;
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    el.textContent = t(el.getAttribute("data-i18n"));
  });
}

async function refreshMe() {
  state.me = await api("/api/me");
  state.lang = state.me.lang || "fa";
  applyLangUI();
  document.getElementById("hdr-user").textContent = state.me.full_name + (state.me.username ? ` (@${state.me.username})` : "");
  document.getElementById("bal-avail").textContent = fmtMoney(state.me.available_balance);
  if (state.me.reserved_balance > 0) {
    document.getElementById("bal-res").textContent = fmtMoney(state.me.reserved_balance);
    document.getElementById("bal-res-wrap").classList.remove("hidden");
  } else {
    document.getElementById("bal-res-wrap").classList.add("hidden");
  }
  document.getElementById("nav-admin").classList.toggle("hidden", !state.me.is_admin);
}

async function renderServices() {
  const root = document.getElementById("view-root");
  root.innerHTML = `<div class="loader">...</div>`;
  const [sData, aData] = await Promise.all([api("/api/services"), api("/api/apps")]);
  state.appsData = aData;
  if (!sData.services.length) {
    root.innerHTML = `<div class="card"><p>${t("no_services")}</p></div>`;
    return;
  }
  root.innerHTML = sData.services.map((s) => {
    const pct = s.is_unlimited ? 0 : s.percent_used;
    const volLbl = s.is_unlimited ? t("unlimited") : `${fmtBytes(s.remaining_bytes)} / ${fmtBytes(s.total_bytes)}`;
    const timeLbl = s.no_expiry ? t("no_expiry") : `${Math.ceil(s.remaining_seconds / 86400)} ${t("days_left")}`;
    const stCls = s.status === "active" ? "ok" : "err";
    return `
      <div class="card">
        <div class="card-head">
          <div><b>${s.name}</b> <span class="badge">${s.config_type}${s.region ? " • " + s.region : ""}</span></div>
          <span class="badge ${stCls}">${s.status}</span>
        </div>
        ${!s.is_unlimited ? `<div class="progress-wrap"><div class="progress-fill" style="width:${pct}%"></div></div>` : ""}
        <div class="meta-grid">
          <div>💾 <b>${volLbl}</b></div>
          <div>⏳ <b>${timeLbl}</b></div>
        </div>
        <div class="btn-row">
          <button class="btn primary" onclick="openOneClickModal(${s.id}, '${encodeURIComponent(s.sub_url)}', '${encodeURIComponent(s.name)}')">${t("one_click")}</button>
          <button class="btn" onclick="copyText('${encodeURIComponent(s.sub_url)}')">${t("copy")}</button>
          <button class="btn" onclick="openQrModal(${s.id}, '${s.name}')">${t("qr")}</button>
        </div>
        <div class="btn-row">
          ${s.can_extra_traffic ? `<button class="btn" onclick="promptExtraGb(${s.id}, ${s.extra_traffic_price_per_gb})">${t("extra_gb")}</button>` : ""}
          ${s.can_renew ? `<button class="btn ok" onclick="doRenew(${s.id})">${t("renew")}</button>` : ""}
          ${s.can_auto_renew ? `<button class="btn" onclick="doAutoRenew(${s.id}, ${!s.auto_renew_enabled})">${s.auto_renew_enabled ? t("auto_renew_on") : t("auto_renew_off")}</button>` : ""}
          ${s.can_reset_link ? `<button class="btn danger" onclick="doResetLink(${s.id})">${t("reset_link")}</button>` : ""}
        </div>
      </div>`;
  }).join("");
}

window.copyText = (enc) => {
  navigator.clipboard.writeText(decodeURIComponent(enc));
  showToast(t("copied"));
};

window.openQrModal = async (id, name) => {
  const initData = tg ? tg.initData : "";
  const resp = await fetch(`/api/services/${id}/qr`, { headers: { "X-Telegram-Init-Data": initData } });
  const blob = await resp.blob();
  const url = URL.createObjectURL(blob);
  openModal(name, `<div style="text-align:center"><img src="${url}" style="max-width:260px;border-radius:14px"/></div>`);
};

window.openOneClickModal = (id, encSub, encName) => {
  const apps = (state.appsData && state.appsData.apps) || [];
  const sub = decodeURIComponent(encSub);
  const nm = decodeURIComponent(encName);
  const grouped = { android: [], ios: [], desktop: [] };
  apps.forEach((a) => { if (grouped[a.platform]) grouped[a.platform].push(a); });
  let htmlStr = "";
  for (const [plat, list] of Object.entries(grouped)) {
    if (!list.length) continue;
    htmlStr += `<div style="margin:10px 0 6px;font-weight:700;text-transform:uppercase;font-size:12px;color:var(--hint)">${plat}</div><div class="btn-row">`;
    list.forEach((a) => {
      const href = `/open/${encodeURIComponent(a.slug)}?u=${encodeURIComponent(sub)}&n=${encodeURIComponent(nm)}`;
      htmlStr += `<a class="btn primary" href="${href}" target="_blank">⚡ ${a.name}</a>`;
    });
    htmlStr += `</div>`;
  }
  openModal(t("one_click"), htmlStr);
};

window.doResetLink = async (id) => {
  if (!confirm("Revoke old link & issue a new UUID?")) return;
  try {
    await api(`/api/services/${id}/reset-link`, { method: "POST" });
    showToast("✅ Link rotated!");
    renderServices();
  } catch (e) { showToast(e.message); }
};

window.doAutoRenew = async (id, enabled) => {
  try {
    await api(`/api/services/${id}/auto-renew`, { method: "POST", body: JSON.stringify({ enabled }) });
    showToast("✅ Updated");
    await refreshMe();
    renderServices();
  } catch (e) { showToast(e.message); }
};

window.doRenew = async (id) => {
  try {
    await api(`/api/services/${id}/renew`, { method: "POST" });
    showToast("✅ Renewed!");
    await refreshMe();
    renderServices();
  } catch (e) { showToast(e.message); }
};

window.promptExtraGb = (id, pricePerGb) => {
  openModal(t("extra_gb"), `
    <p>${fmtMoney(pricePerGb)} / GB</p>
    <input id="xtraf-gb" class="input" type="number" min="1" value="10" />
    <button class="btn primary" style="width:100%" onclick="execExtraGb(${id})">${t("buy_now")}</button>
  `);
};

window.execExtraGb = async (id) => {
  const gb = parseFloat(document.getElementById("xtraf-gb").value || "0");
  try {
    await api(`/api/services/${id}/extra-traffic`, { method: "POST", body: JSON.stringify({ volume_gb: gb }) });
    closeModal();
    showToast("✅ Added!");
    await refreshMe();
    renderServices();
  } catch (e) { showToast(e.message); }
};

async function renderShop() {
  const root = document.getElementById("view-root");
  if (!state.catalog) state.catalog = await api("/api/catalog");
  const cat = state.catalog;
  let htmlStr = "";
  if (cat.categories.length) {
    htmlStr += `<div class="chips"><button class="chip ${state.selectedCat === "all" ? "active" : ""}" onclick="pickCat('all')">All</button>`;
    cat.categories.forEach((c) => {
      htmlStr += `<button class="chip ${state.selectedCat === c.id ? "active" : ""}" onclick="pickCat(${c.id})">📦 ${c.name}</button>`;
    });
    htmlStr += `</div>`;
  }
  const cts = cat.config_types.filter((c) => state.selectedCat === "all" || c.category_id === state.selectedCat);
  if (!state.selectedCt || !cts.some((c) => c.id === state.selectedCt)) {
    state.selectedCt = cts.length ? cts[0].id : null;
  }
  htmlStr += `<div class="chips">`;
  cts.forEach((c) => {
    htmlStr += `<button class="chip ${state.selectedCt === c.id ? "active" : ""}" onclick="pickCt(${c.id})">${c.name}${c.region ? " " + c.region : ""}</button>`;
  });
  htmlStr += `</div>`;

  const ct = cts.find((c) => c.id === state.selectedCt);
  if (ct) {
    ct.packages.forEach((p) => {
      const vol = p.is_fair_use_unlimited || p.volume_gb <= 0 ? t("unlimited") : `${p.volume_gb} GB`;
      const dur = p.duration_days <= 0 ? t("no_expiry") : `${p.duration_days} d`;
      htmlStr += `
        <div class="card">
          <div class="card-head">
            <b>📦 ${p.name}</b>
            <span class="badge ok">${fmtMoney(p.price_toman)}</span>
          </div>
          <div class="meta-grid">
            <div>💾 <b>${vol}</b></div>
            <div>⏳ <b>${dur}</b></div>
            <div>🌍 <b>${ct.region || ct.name}</b></div>
            <div>👥 <b>${p.limit_ip > 0 ? p.limit_ip + " IP" : t("unlimited")}</b></div>
          </div>
          <button class="btn primary" style="width:100%" onclick="openCheckout({package_id:${p.id}}, '${p.name}')">${t("buy_now")}</button>
        </div>`;
    });
    if (ct.allow_custom_gb) {
      htmlStr += `
        <div class="card">
          <b>✏️ ${t("custom_gb")} (${fmtMoney(ct.price_per_gb)}/GB)</b>
          <input id="custom-gb-in" class="input" type="number" min="${ct.custom_gb_min}" max="${ct.custom_gb_max}" value="20" />
          <button class="btn primary" style="width:100%" onclick="openCheckout({config_type_id:${ct.id}, volume_gb: parseFloat(document.getElementById('custom-gb-in').value)}, '${ct.name}')">${t("buy_now")}</button>
        </div>`;
    }
  }
  root.innerHTML = htmlStr;
}

window.pickCat = (cid) => { state.selectedCat = cid; renderShop(); };
window.pickCt = (ctid) => { state.selectedCt = ctid; renderShop(); };

window.openCheckout = async (payload, label, discountCode = null, disableDiscount = false) => {
  try {
    const pv = await api("/api/checkout/preview", {
      method: "POST",
      body: JSON.stringify(Object.assign({}, payload, { discount_code: discountCode, disable_discount: disableDiscount })),
    });
    const opts = pv.eligible_codes.map((c) => `<option value="${c.code}" ${pv.applied_code === c.code ? "selected" : ""}>${c.code} (-${fmtMoney(c.discount_amount)})</option>`).join("");
    openModal(label, `
      <div class="meta-grid">
        <div>Price: <b>${fmtMoney(pv.gross_price)}</b></div>
        <div>Discount: <b>-${fmtMoney(pv.discount_amount)}</b></div>
      </div>
      <div style="font-size:18px;font-weight:700;margin:8px 0">Total: ${fmtMoney(pv.final_price)}</div>
      ${pv.eligible_codes.length ? `<select id="chk-disc" class="input" onchange="window.__rechk()"><option value="__off__" ${disableDiscount ? "selected" : ""}>No discount (save code)</option>${opts}</select>` : ""}
      <button class="btn ok" style="width:100%;margin-top:8px" id="chk-confirm">${t("buy_now")}</button>
    `);
    window.__rechk = () => {
      const v = document.getElementById("chk-disc").value;
      openCheckout(payload, label, v === "__off__" ? null : v, v === "__off__");
    };
    document.getElementById("chk-confirm").onclick = async () => {
      try {
        const res = await api("/api/checkout/buy", {
          method: "POST",
          body: JSON.stringify(Object.assign({}, payload, { discount_code: pv.applied_code, skip_auto_discount: disableDiscount })),
        });
        closeModal();
        showToast("✅ Purchased: " + res.name);
        await refreshMe();
        switchTab("services");
      } catch (e) { showToast(e.message); }
    };
  } catch (e) { showToast(e.message); }
};

async function renderWallet() {
  const root = document.getElementById("view-root");
  const gws = (state.me && state.me.enabled_gateways) || [];
  const gData = state.me.features.gifts ? await api("/api/gifts") : { gifts: [] };
  const gwBtns = gws.map((g) => `<button class="btn primary" onclick="startGwPay('${g}')">${g.toUpperCase()}</button>`).join("");
  const giftRows = gData.gifts.map((g) => `
    <div class="card" style="padding:10px;margin-top:8px">
      <div class="card-head"><b>#${g.id} — ${fmtMoney(g.amount_toman)}</b><span class="badge">${g.status}</span></div>
      ${g.code ? `<div class="code-box">${g.code}</div>` : ""}
      ${g.can_regenerate ? `<button class="btn" style="width:100%" onclick="regenGift(${g.id})">${t("regen_free")}</button>` : ""}
    </div>`).join("");

  root.innerHTML = `
    <div class="card">
      <b>👛 ${t("topup_title")}</b>
      <input id="topup-amt" class="input" type="number" value="100000" placeholder="${t("amount_toman")}" />
      <div class="btn-row">${gwBtns || "<small style='color:var(--hint)'>Use Bot Card-to-Card or ask Admin to enable online gateways.</small>"}</div>
    </div>
    ${state.me.features.gifts ? `
    <div class="card">
      <b>${t("gifts_title")}</b>
      <input id="gift-redeem-in" class="input" placeholder="GIFT-XXXX-..." />
      <button class="btn ok" style="width:100%" onclick="execRedeemGift()">${t("redeem_code")}</button>
      <div style="margin-top:12px"><b>${t("send_gift")}</b>
        <input id="gift-amt-in" class="input" type="number" value="100000" placeholder="${t("amount_toman")}" />
        <input id="gift-msg-in" class="input" placeholder="Optional message..." />
        <div class="btn-row">
          ${state.me.features.gift_code ? `<button class="btn primary" onclick="execBuyGift('code')">🎟 Code</button>` : ""}
          ${state.me.features.gift_direct ? `<button class="btn" onclick="execBuyGift('direct')">👤 Direct ID</button>` : ""}
        </div>
      </div>
      ${giftRows}
    </div>` : ""}`;
}

window.startGwPay = async (gw) => {
  const amt = parseInt(document.getElementById("topup-amt").value || "0", 10);
  try {
    const r = await api("/api/wallet/gateway", { method: "POST", body: JSON.stringify({ gateway: gw, amount_toman: amt }) });
    if (r.pay_url) {
      window.open(r.pay_url, "_blank");
    } else if (gw === "sms_card") {
      openModal("Auto-SMS Card", `<p>Transfer EXACTLY <b>${r.payable_amount_toman.toLocaleString()} Toman</b> to:</p><div class="code-box">${r.card_number}</div><p>${r.card_holder}</p>`);
    } else if (gw === "crypto_direct") {
      openModal("Direct TON / USDT", `<p>Memo Tag (REQUIRED):</p><div class="code-box">${r.memo_tag}</div><p>TON (${r.ton_amount}):</p><div class="code-box">${r.ton_wallet}</div>`);
    } else {
      showToast("Invoice " + r.invoice_ref + " created — open Bot to pay Stars!");
    }
  } catch (e) { showToast(e.message); }
};

window.execRedeemGift = async () => {
  const code = document.getElementById("gift-redeem-in").value.trim();
  try {
    await api("/api/gifts/redeem", { method: "POST", body: JSON.stringify({ code }) });
    showToast("🎉 Gift redeemed!");
    await refreshMe();
    renderWallet();
  } catch (e) { showToast(e.message); }
};

window.execBuyGift = async (mode) => {
  const amt = parseInt(document.getElementById("gift-amt-in").value || "0", 10);
  const msg = document.getElementById("gift-msg-in").value.trim();
  let rec = null;
  if (mode === "direct") {
    rec = prompt("Recipient Telegram ID or @username:");
    if (!rec) return;
  }
  try {
    const r = await api("/api/gifts/purchase", {
      method: "POST",
      body: JSON.stringify({ gift_type: "wallet", delivery_mode: mode, amount_toman: amt, recipient_identifier: rec, message_text: msg }),
    });
    showToast("✅ Gift #" + r.id + " created!");
    await refreshMe();
    renderWallet();
  } catch (e) { showToast(e.message); }
};

window.regenGift = async (id) => {
  try {
    await api(`/api/gifts/${id}/regenerate`, { method: "POST" });
    showToast("🔄 New code issued!");
    renderWallet();
  } catch (e) { showToast(e.message); }
};

async function renderApps() {
  const root = document.getElementById("view-root");
  const [aData, tData] = await Promise.all([api("/api/apps"), api("/api/tickets")]);
  state.appsData = aData;
  const tutHtml = aData.tutorials.map((tu) => `
    <div class="card">
      <b>${tu.title}</b>
      ${tu.video_url ? `<video controls playsinline style="margin:8px 0" src="${tu.video_url}"></video>` : ""}
      <div style="font-size:13px;line-height:1.7">${tu.body.replace(/\n/g, "<br>")}</div>
    </div>`).join("");
  const appBtns = aData.apps.map((a) => `<a class="btn" href="${a.download_url}" target="_blank">⬇️ ${a.name}${a.latest_version ? " (" + a.latest_version + ")" : ""}</a>`).join("");
  const tkRows = tData.tickets.map((tk) => `<div style="padding:6px 0;border-bottom:1px solid var(--border);font-size:12px"><b>#T-${tk.id}</b> [${tk.status}] — ${tk.subject}</div>`).join("");

  root.innerHTML = `
    <div class="card"><b>📱 Apps</b><div class="btn-row">${appBtns}</div></div>
    ${tutHtml}
    <div class="card">
      <b>${t("support_title")}</b>
      <textarea id="tk-text" class="input" rows="3" placeholder="Message..."></textarea>
      <button class="btn primary" style="width:100%" onclick="submitTicket()">${t("send_ticket")}</button>
      <div style="margin-top:10px">${tkRows}</div>
    </div>`;
}

window.submitTicket = async () => {
  const txt = document.getElementById("tk-text").value.trim();
  if (!txt) return;
  try {
    const r = await api("/api/tickets", { method: "POST", body: JSON.stringify({ text: txt }) });
    showToast(`✅ Ticket #T-${r.ticket_id} sent!`);
    renderApps();
  } catch (e) { showToast(e.message); }
};

async function renderAdmin() {
  const root = document.getElementById("view-root");
  const [ov, rc, tgData] = await Promise.all([
    api("/api/admin/overview"),
    api("/api/admin/receipts"),
    api("/api/admin/toggles"),
  ]);
  const maxSale = Math.max(1, ...ov.daily_sales.map((d) => d.amount));
  const bars = ov.daily_sales.map((d) => {
    const h = Math.max(6, Math.round((d.amount / maxSale) * 96));
    return `<div class="chart-col"><div class="chart-bar" style="height:${h}px" title="${d.amount}"></div><span class="chart-lbl">${d.day}</span></div>`;
  }).join("");
  const rcCards = rc.receipts.map((r) => `
    <div style="padding:10px 0;border-bottom:1px solid var(--border)">
      <div><b>#${r.id}</b> — ${r.customer_name} (<b>${fmtMoney(r.amount_toman)}</b>)</div>
      <div style="font-size:12px;color:var(--hint)">${r.order_label || r.receipt_text || ""}</div>
      <div class="btn-row">
        <button class="btn ok" onclick="actReceipt(${r.id}, 'accept')">${t("accept")}</button>
        <button class="btn danger" onclick="actReceipt(${r.id}, 'reject')">${t("reject")}</button>
      </div>
    </div>`).join("") || "<small style='color:var(--hint)'>—</small>";

  const togglesHtml = Object.entries(tgData.toggles).map(([k, v]) => `
    <div class="toggle-row">
      <span>${k}</span>
      <input type="checkbox" ${v ? "checked" : ""} onchange="setToggle('${k}', this.checked)" />
    </div>`).join("");

  root.innerHTML = `
    <div class="card">
      <div class="meta-grid">
        <div>👥 Users: <b>${ov.customers_count}</b></div>
        <div>🟢 Active: <b>${ov.active_services_count}</b></div>
        <div>🖥 CPU: <b>${ov.host.cpu_percent}%</b></div>
        <div>💾 RAM: <b>${ov.host.ram_percent}%</b></div>
      </div>
      <div class="chart-bars">${bars}</div>
      <button class="btn primary" style="width:100%;margin-top:10px" onclick="adminBackupNow()">${t("admin_backup")}</button>
    </div>
    <div class="card"><b>🧾 ${t("admin_receipts")} (${rc.receipts.length})</b>${rcCards}</div>
    <div class="card">
      <b>🔍 ${t("admin_users")}</b>
      <input id="adm-u-q" class="input" placeholder="ID / @username / Name..." oninput="searchAdminUsers(this.value)" />
      <div id="adm-u-res"></div>
    </div>
    <div class="card"><b>${t("admin_toggles")}</b>${togglesHtml}</div>`;
}

window.actReceipt = async (id, action) => {
  try {
    await api(`/api/admin/receipts/${id}/action`, { method: "POST", body: JSON.stringify({ action }) });
    showToast("✅ Done");
    renderAdmin();
  } catch (e) { showToast(e.message); }
};

window.searchAdminUsers = async (q) => {
  const res = await api(`/api/admin/users?q=${encodeURIComponent(q)}`);
  document.getElementById("adm-u-res").innerHTML = res.users.map((u) =>
    `<div style="padding:6px 0;border-bottom:1px solid var(--border);font-size:12px"><b>${u.full_name}</b> (${u.telegram_id}) — ${fmtMoney(u.wallet_balance)} | 🟢 ${u.services_count}</div>`
  ).join("");
};

window.adminBackupNow = async () => {
  try {
    await api("/api/admin/backup-now", { method: "POST" });
    showToast("✅ Backup sent to Telegram!");
  } catch (e) { showToast(e.message); }
};

window.setToggle = async (field, value) => {
  try {
    await api("/api/admin/toggles", { method: "POST", body: JSON.stringify({ field, value }) });
    showToast("✅ Saved");
  } catch (e) { showToast(e.message); }
};

async function switchTab(tab) {
  state.tab = tab;
  document.querySelectorAll(".nav-btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === tab));
  if (tab === "services") await renderServices();
  else if (tab === "shop") await renderShop();
  else if (tab === "wallet") await renderWallet();
  else if (tab === "apps") await renderApps();
  else if (tab === "admin") await renderAdmin();
}

document.querySelectorAll(".nav-btn").forEach((btn) => {
  btn.onclick = () => switchTab(btn.dataset.tab);
});

document.getElementById("lang-select").onchange = async (e) => {
  state.lang = e.target.value;
  applyLangUI();
  try { await api("/api/lang", { method: "POST", body: JSON.stringify({ lang: state.lang }) }); } catch (_) {}
  switchTab(state.tab);
};

(async () => {
  try {
    await refreshMe();
    await switchTab("services");
  } catch (e) {
    document.getElementById("view-root").innerHTML = `<div class="card"><b>⚠️ Open this page inside Telegram Bot</b><p style="color:var(--hint);font-size:13px">${e.message}</p></div>`;
  }
})();
