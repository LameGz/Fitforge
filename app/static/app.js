/* ==========================================================================
   STYLE COMMANDER — PRIVATE MENSWEAR ATELIER FRONTEND CONTROLLER
   Supports 3:4 Lookbook Studio, 4-Route Recommendations, Virtual Wishlist
   Pre-Purchase Simulation, 3-Axis Critique, Visual Saved Lookbooks & Dossier
   ========================================================================== */

const state = {
  items: [],
  wishlist: [],
  outfits: [],
  knowledge: null,
  profile: null,
  profileAnalysis: null,
  weather: { city: "南通", temp_c: 8, feels_like_c: 8, is_rainy: false, wind_kmh: 10 },
  wardrobePath: "",
  wardrobeFilter: "all",
  wardrobeQuery: "",
  pickerSource: "wardrobe", // "wardrobe" | "wishlist"
  pickerFilter: "all",
  wishlistBatch: "all",
  kbFilter: "all",
  placed: [], // [{ item_id, role, x, y, scale, rotation, z }]
  selectedItemId: null,
  anchorItemId: null,
  editingItemId: null,
  recommendations: [],
  lastEvaluation: null,
};

const FIT_ZH = {
  skinny: "紧身",
  slim: "修身",
  regular: "合身",
  relaxed: "微宽松",
  oversized: "宽大",
};

const ROLE_ZH = {
  outerwear: "外套",
  mid_layer: "中层",
  top: "内搭",
  one_piece: "套装",
  bottom: "下装",
  shoes: "鞋履",
  bag: "包袋",
  accessory: "配饰",
};

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

function escapeHtml(s) {
  return String(s ?? "").replace(/[&<>"']/g, (m) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  }[m]));
}

function showToast(msg) {
  const t = $("#toast");
  t.textContent = msg;
  t.classList.remove("hidden");
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => t.classList.add("hidden"), 2800);
}

async function api(url, opts = {}) {
  const res = await fetch(url, opts);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || `请求失败 (${res.status})`);
  return data;
}

function itemById(id) {
  return state.items.find((i) => i.id === id) || state.wishlist.find((i) => i.id === id);
}

function isWishlistItem(item) {
  return Boolean(item?.is_wishlist || item?.inventory?.status === "wishlist");
}

function roleOf(item) {
  return item?.styling?.layer_role || item?.category?.group || "top";
}

function speciesOf(item) {
  const typ = (item?.category?.type || "").toLowerCase();
  const sub = (item?.category?.subtype || "").toLowerCase();
  const name = item?.name || "";
  const r = roleOf(item);
  if (typ === "shirt" || sub.includes("shirt") || name.includes("衬衫")) return "shirt";
  if (r === "outerwear") return "outerwear";
  if (r === "bottom") return "bottom";
  if (r === "shoes") return "shoes";
  if (r === "bag" || r === "accessory") return "accessory";
  if (r === "mid_layer" || ["sweater", "cardigan", "pullover", "hoodie", "vest"].includes(typ)) return "knit";
  return "top";
}

function speciesLabel(item) {
  const sp = speciesOf(item);
  const typ = (item?.category?.type || "").toLowerCase();
  const mats = (item?.fabric?.visual_material || []).join(" ").toLowerCase();
  const name = item?.name || "";
  if (sp === "shirt") return "衬衫层";
  if (sp === "knit") return "针织/中层";
  if (sp === "outerwear") {
    if (mats.includes("wool") || name.includes("羊毛") || name.includes("大衣")) return "羊毛外套";
    return "外套";
  }
  if (typ === "scarf" || name.includes("围巾")) return "吸睛围巾";
  if (typ === "belt" || name.includes("腰带")) return "真皮腰带";
  return ROLE_ZH[roleOf(item)] || "单品";
}

function matchFilter(item, filter) {
  if (filter === "all") return true;
  const sp = speciesOf(item);
  if (filter === "mid_layer") return sp === "knit" || sp === "shirt";
  return sp === filter;
}

function switchTab(tabName) {
  $$(".nav-link").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabName));
  $$(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${tabName}`));
  if (tabName === "canvas") {
    renderPicker();
    renderCanvas();
  }
}

function syncHeaderWeather() {
  const city = $("#w-city").value.trim() || "南通";
  const temp = $("#w-temp").value === "" ? "--" : `${$("#w-temp").value}°C`;
  const rain = $("#w-rain").checked ? " · 雨风" : "";
  $("#header-weather-text").textContent = `${city} · ${temp}${rain}`;
}

// ==========================================================================
// BOOTSTRAP
// ==========================================================================
async function bootstrap() {
  const [itemsRes, wishRes, kbRes, outfitsRes, profileRes, healthRes] = await Promise.all([
    api("/api/items"),
    api("/api/wishlist").catch(() => ({ items: [] })),
    api("/api/knowledge"),
    api("/api/outfits"),
    api("/api/profile"),
    api("/api/health"),
  ]);

  state.items = itemsRes.items || [];
  state.wishlist = wishRes.items || [];
  state.wardrobePath = itemsRes.wardrobe_path || "";
  state.knowledge = kbRes;
  state.outfits = outfitsRes.outfits || [];
  state.profile = profileRes.profile;
  state.profileAnalysis = profileRes.analysis;

  if (state.profile?.city) {
    $("#w-city").value = state.profile.city;
    state.weather.city = state.profile.city;
  }
  if (state.profile?.height_cm && state.profile?.weight_kg) {
    $("#canvas-meta-tag").textContent = `${state.profile.height_cm}CM / ${state.profile.weight_kg}KG`;
  }
  syncHeaderWeather();

  const ver = kbRes.active_version || "1.2.0";
  $("#kb-badge").textContent = `ATELIER · v${ver}`;
  $("#kb-ver-big").textContent = `v${ver}`;

  if (healthRes.rembg_installed) {
    const opt = document.createElement("option");
    opt.value = "rembg";
    opt.textContent = "本地 AI 抠图 (rembg)";
    $("#up-cutout").appendChild(opt);
  }

  renderWardrobe();
  renderWishlist();
  renderPicker();
  renderSavedOutfits();
  renderProfile();
  renderKnowledge();

  // Auto-open the first curated look on the 3:4 canvas so landing feels alive
  if (state.outfits.length > 0 && state.placed.length === 0) {
    loadOutfitToCanvas(state.outfits[0]);
  } else {
    renderCanvas();
  }
}

// ==========================================================================
// NAVIGATION & WEATHER POPOVER
// ==========================================================================
$$(".nav-link").forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab));
});

const weatherPopover = $("#weather-popover");
$("#btn-weather-popover").addEventListener("click", (e) => {
  e.stopPropagation();
  weatherPopover.classList.toggle("hidden");
});
$("#btn-close-weather").addEventListener("click", () => weatherPopover.classList.add("hidden"));
document.addEventListener("click", (e) => {
  if (!weatherPopover.contains(e.target) && !e.target.closest("#btn-weather-popover")) {
    weatherPopover.classList.add("hidden");
  }
});

function currentWeatherPayload() {
  const temp = $("#w-temp").value === "" ? null : Number($("#w-temp").value);
  return {
    city: $("#w-city").value.trim() || "南通",
    temp_c: temp,
    feels_like_c: temp,
    is_rainy: $("#w-rain").checked,
    wind_kmh: state.weather?.wind_kmh || 10,
  };
}

$("#btn-fetch-weather").addEventListener("click", async () => {
  const city = $("#w-city").value.trim() || "南通";
  $("#w-summary").textContent = `正在同步 ${city} 实时气象...`;
  try {
    const w = await api(`/api/weather?city=${encodeURIComponent(city)}`);
    state.weather = w;
    $("#w-temp").value = Math.round(w.feels_like_c ?? w.temp_c);
    $("#w-rain").checked = Boolean(w.is_rainy);
    syncHeaderWeather();
    $("#w-summary").textContent = `${w.city} ${w.condition_zh} ${w.temp_c}°C（体感 ${w.feels_like_c}°C，${w.temp_min_c}~${w.temp_max_c}°C，降水概率 ${w.rain_prob}%）`;
    showToast(`已同步 ${w.city} 实时天气`);
    if (state.placed.length) evaluateCanvas();
  } catch (err) {
    $("#w-summary").textContent = "实时天气暂不可用，已切换为手动温度模式";
    showToast(err.message);
  }
});

$("#w-temp").addEventListener("change", () => {
  syncHeaderWeather();
  $("#w-summary").textContent = `手动体感：${$("#w-temp").value}°C${$("#w-rain").checked ? " · 降雨/防风" : ""}`;
  if (state.placed.length) evaluateCanvas();
});
$("#w-rain").addEventListener("change", () => {
  syncHeaderWeather();
  $("#w-summary").textContent = `手动体感：${$("#w-temp").value}°C${$("#w-rain").checked ? " · 降雨/防风" : ""}`;
  if (state.placed.length) evaluateCanvas();
});
$("#w-city").addEventListener("change", syncHeaderWeather);

// ==========================================================================
// UPLOAD MODAL (ON-DEMAND FROM ANY TAB)
// ==========================================================================
const uploadModal = $("#upload-modal");
const dropzone = $("#dropzone");
const fileInput = $("#file-input");

function openUploadModal() {
  uploadModal.classList.remove("hidden");
}
$("#btn-open-upload").addEventListener("click", openUploadModal);
$("#btn-wardrobe-upload").addEventListener("click", openUploadModal);
$("#u-close").addEventListener("click", () => uploadModal.classList.add("hidden"));
uploadModal.addEventListener("click", (e) => {
  if (e.target.id === "upload-modal") uploadModal.classList.add("hidden");
});

$("#up-group").addEventListener("change", (e) => {
  const v = e.target.value;
  if ($("#up-layer").querySelector(`option[value="${v}"]`)) {
    $("#up-layer").value = v;
  }
});

$("#btn-pick-files").addEventListener("click", (e) => {
  e.stopPropagation();
  fileInput.click();
});
dropzone.addEventListener("click", () => fileInput.click());
dropzone.addEventListener("dragover", (e) => {
  e.preventDefault();
  dropzone.classList.add("dragover");
});
dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
dropzone.addEventListener("drop", (e) => {
  e.preventDefault();
  dropzone.classList.remove("dragover");
  if (e.dataTransfer?.files?.length) uploadFiles(e.dataTransfer.files);
});
fileInput.addEventListener("change", () => {
  if (fileInput.files?.length) uploadFiles(fileInput.files);
  fileInput.value = "";
});

async function uploadFiles(fileList) {
  const fd = new FormData();
  for (const f of fileList) fd.append("files", f);
  fd.append("group", $("#up-group").value);
  fd.append("layer_role", $("#up-layer").value);
  fd.append("fit", $("#up-fit").value);
  fd.append("cutout_mode", $("#up-cutout").value);

  showToast(`正在处理 ${fileList.length} 件单品照片...`);
  try {
    const res = await api("/api/items/upload", { method: "POST", body: fd });
    state.items = [...res.created, ...state.items];
    uploadModal.classList.add("hidden");
    renderWardrobe();
    renderPicker();
    showToast(`已入库 ${res.count} 件单品`);
    if (res.created.length === 1) {
      openItemModal(res.created[0].id);
    }
  } catch (err) {
    showToast(`上传失败：${err.message}`);
  }
}

// ==========================================================================
// TAB 2: PRIVATE ARCHIVE (GALLERY)
// ==========================================================================
$$("#wardrobe-filters .f-tab").forEach((c) => {
  c.addEventListener("click", () => {
    $$("#wardrobe-filters .f-tab").forEach((x) => x.classList.remove("active"));
    c.classList.add("active");
    state.wardrobeFilter = c.dataset.filter;
    renderWardrobe();
  });
});
$("#wardrobe-search").addEventListener("input", (e) => {
  state.wardrobeQuery = e.target.value.trim().toLowerCase();
  renderWardrobe();
});

function renderWardrobe() {
  $("#nav-count").textContent = state.items.length;
  $("#picker-own-cnt").textContent = state.items.length;

  const grid = $("#wardrobe-grid");
  const filtered = state.items.filter((it) => {
    if (!matchFilter(it, state.wardrobeFilter)) return false;
    if (state.wardrobeQuery) {
      const hay = JSON.stringify(it).toLowerCase();
      if (!hay.includes(state.wardrobeQuery)) return false;
    }
    return true;
  });

  if (!filtered.length) {
    grid.innerHTML = `<div class="empty-state">
      <strong>未找到符合条件的单品</strong><br/>点击右上角「录入衣物」批量上传，或切换筛选条件。
    </div>`;
    return;
  }

  grid.innerHTML = filtered
    .map((it) => {
      const pal = (it.appearance?.palette || []).slice(0, 3);
      const role = speciesLabel(it);
      const fit = FIT_ZH[it.construction?.fit] || "合身";
      const colorName = it.appearance?.semantic_color || pal[0]?.name || "";
      const bust = encodeURIComponent(it.provenance?.updated_at || "1");
      return `
        <article class="garment-card" data-id="${it.id}">
          <div class="garment-plinth">
            <div class="plinth-top-row">
              <span class="plinth-role">${role}</span>
            </div>
            <img src="${it.assets.thumbnail}?v=${bust}" alt="${escapeHtml(it.name)}" loading="lazy" />
            <button type="button" class="quick-try-btn" data-try="${it.id}">+ 画布试穿</button>
          </div>
          <div class="garment-meta">
            <div class="garment-title-row">
              <div class="garment-name">${escapeHtml(it.name)}</div>
              <div class="garment-swatches">
                ${pal.map((c) => `<span class="swatch-dot" style="background:${c.hex}" title="${escapeHtml(c.name)}"></span>`).join("")}
              </div>
            </div>
            <div class="garment-sub">
              <span>${fit}</span>
              ${colorName ? `<span>· ${escapeHtml(colorName)}</span>` : ""}
              ${it.inventory?.status === "laundry" ? `<span>· 洗涤中</span>` : ""}
            </div>
          </div>
        </article>`;
    })
    .join("");

  $$(".garment-card", grid).forEach((card) => {
    card.addEventListener("click", (e) => {
      const tryBtn = e.target.closest("[data-try]");
      if (tryBtn) {
        e.stopPropagation();
        const id = tryBtn.dataset.try;
        switchTab("canvas");
        if (!state.placed.some((p) => p.item_id === id)) {
          addItemToCanvas(id);
        } else {
          state.selectedItemId = id;
          renderCanvas();
        }
        return;
      }
      openItemModal(card.dataset.id);
    });
  });
}

// ==========================================================================
// TAB 3: BESPOKE WISHLIST & VIRTUAL PRE-PURCHASE TRY-ON
// ==========================================================================
$$("#wishlist-batch-filters .f-tab").forEach((c) => {
  c.addEventListener("click", () => {
    $$("#wishlist-batch-filters .f-tab").forEach((x) => x.classList.remove("active"));
    c.classList.add("active");
    state.wishlistBatch = c.dataset.wbatch;
    renderWishlist();
  });
});

function renderWishlist() {
  $("#nav-wish-count").textContent = state.wishlist.length;
  $("#picker-wish-cnt").textContent = state.wishlist.length;

  const grid = $("#wishlist-grid");
  const list = state.wishlist.filter((it) => {
    if (state.wishlistBatch === "all") return true;
    if (state.wishlistBatch === "1" || state.wishlistBatch === "2") {
      return String(it.wishlist_meta?.batch ?? "1") === state.wishlistBatch;
    }
    return speciesOf(it) === state.wishlistBatch;
  });

  if (!list.length) {
    grid.innerHTML = `<div class="empty-state"><strong>暂无待购推演单品</strong><br/>所有精选添置单品都已入手或暂无匹配批次。</div>`;
    return;
  }

  grid.innerHTML = list
    .map((it) => {
      const meta = it.wishlist_meta || {};
      const prio = meta.priority || "A";
      const isTop = prio.startsWith("S");
      const specs = (meta.target_specs || []).slice(0, 4);
      const pitfalls = (meta.avoid_pitfalls || []).slice(0, 2).join("；");
      return `
        <article class="wish-card" data-id="${it.id}">
          <div class="wish-top">
            <div class="wish-plinth">
              <span class="prio-pill ${isTop ? "s-plus" : ""}">${escapeHtml(prio)}</span>
              <img src="${it.assets.thumbnail}" alt="${escapeHtml(it.name)}" />
            </div>
            <div class="wish-info">
              <span class="wish-batch">BATCH 0${meta.batch || 1} · ${speciesLabel(it)}</span>
              <h3 class="wish-title">${escapeHtml(it.name)}</h3>
              <p class="wish-reason">${escapeHtml(meta.unlocks_reason || "")}</p>
              <div class="wish-specs">
                ${specs.map((s) => `<span class="spec-pill">${escapeHtml(s)}</span>`).join("")}
              </div>
            </div>
          </div>
          ${pitfalls ? `<div class="wish-pitfall"><strong>避坑提醒：</strong>${escapeHtml(pitfalls)}</div>` : ""}
          <div class="wish-foot">
            <button class="btn-atelier espresso sm" data-sim="${it.id}">整套虚拟试穿</button>
            <button class="btn-atelier ghost sm" data-add-one="${it.id}">仅加入画布</button>
            <button class="btn-atelier ghost sm" data-promote="${it.id}">已购 · 入库</button>
          </div>
        </article>`;
    })
    .join("");

  $$("[data-sim]", grid).forEach((btn) => {
    btn.addEventListener("click", () => simulateWishlistCombo(btn.dataset.sim));
  });
  $$("[data-add-one]", grid).forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = btn.dataset.addOne;
      switchTab("canvas");
      if (!state.placed.some((p) => p.item_id === id)) {
        await addItemToCanvas(id);
      }
      showToast("已将虚拟待购单品放入 3:4 画布");
    });
  });
  $$("[data-promote]", grid).forEach((btn) => {
    btn.addEventListener("click", () => promoteWishlistItem(btn.dataset.promote));
  });
}

async function simulateWishlistCombo(wishId) {
  const item = state.wishlist.find((w) => w.id === wishId);
  if (!item) return;
  const pairIds = (item.wishlist_meta?.recommended_pair_ids || [wishId]).filter((id) => Boolean(itemById(id)));
  const finalIds = pairIds.includes(wishId) ? pairIds : [wishId, ...pairIds];

  switchTab("canvas");
  const res = await api("/api/outfits/auto-layout", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ item_ids: finalIds }),
  });
  state.placed = res.items;
  state.selectedItemId = wishId;
  $("#outfit-title").value = `虚拟试穿 · ${item.name}`;
  renderPicker();
  renderCanvas();
  evaluateCanvas();
  showToast(`已载入「${item.name}」的定制推演造型`);
}

async function promoteWishlistItem(wishId) {
  const item = state.wishlist.find((w) => w.id === wishId);
  if (!item || !confirm(`确认已入手「${item.name}」并正式移入私人衣橱？`)) return;
  try {
    const res = await api(`/api/wishlist/${wishId}/promote`, { method: "POST" });
    state.wishlist = state.wishlist.filter((w) => w.id !== wishId);
    state.items = [res.promoted, ...state.items];
    renderWishlist();
    renderWardrobe();
    renderPicker();
    renderCanvas();
    if (state.placed.length) evaluateCanvas();
    showToast(`「${item.name}」已正式加入你的私人衣橱`);
  } catch (err) {
    showToast(err.message);
  }
}

// ==========================================================================
// TAB 1: STUDIO — PICKER, 3:4 CANVAS & 4-ROUTE RECOMMENDER
// ==========================================================================
$$(".source-tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    $$(".source-tab").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    state.pickerSource = btn.dataset.psource;
    renderPicker();
  });
});

$$("#picker-filters .f-tab").forEach((c) => {
  c.addEventListener("click", () => {
    $$("#picker-filters .f-tab").forEach((x) => x.classList.remove("active"));
    c.classList.add("active");
    state.pickerFilter = c.dataset.pfilter;
    renderPicker();
  });
});

function renderPicker() {
  const grid = $("#picker-grid");
  const placedSet = new Set(state.placed.map((p) => p.item_id));
  const pool = state.pickerSource === "wishlist" ? state.wishlist : state.items;
  const list = pool.filter((it) => matchFilter(it, state.pickerFilter));

  if (!list.length) {
    grid.innerHTML = `<div class="field-hint" style="grid-column:1/-1;padding:18px 6px;text-align:center;">该分类下暂无单品</div>`;
    return;
  }

  grid.innerHTML = list
    .map((it) => {
      const bust = encodeURIComponent(it.provenance?.updated_at || "1");
      const wish = isWishlistItem(it);
      const prio = it.wishlist_meta?.priority || "WISH";
      return `
        <div class="picker-card ${placedSet.has(it.id) ? "on-canvas" : ""}" data-id="${it.id}" title="${escapeHtml(it.name)}">
          ${wish ? `<span class="wish-corner">${escapeHtml(prio)}</span>` : ""}
          <img src="${it.assets.thumbnail}?v=${bust}" alt="${escapeHtml(it.name)}" loading="lazy" />
          <div class="picker-name">${escapeHtml(it.name)}</div>
        </div>`;
    })
    .join("");

  $$(".picker-card", grid).forEach((el) => {
    el.addEventListener("click", () => toggleItemOnCanvas(el.dataset.id));
  });
}

function updateAnchorBadge() {
  const badge = $("#anchor-badge");
  if (!state.anchorItemId) {
    badge.classList.add("hidden");
    return;
  }
  const it = itemById(state.anchorItemId);
  if (!it) {
    state.anchorItemId = null;
    badge.classList.add("hidden");
    return;
  }
  badge.textContent = `锁定：${it.name} ✕`;
  badge.classList.remove("hidden");
}

$("#anchor-badge").addEventListener("click", () => {
  state.anchorItemId = null;
  updateAnchorBadge();
  showToast("已取消主角锁定");
});

$("#t-anchor-selected").addEventListener("click", () => {
  if (!state.selectedItemId) return showToast("先在画布中点选一件想锁定的单品");
  state.anchorItemId = state.selectedItemId;
  updateAnchorBadge();
  const it = itemById(state.anchorItemId);
  showToast(`已锁定「${it?.name || "单品"}」为推荐主角，点击左侧生成 4 套定制方案`);
});

async function addItemToCanvas(id) {
  const ids = [...state.placed.map((p) => p.item_id), id];
  const res = await api("/api/outfits/auto-layout", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ item_ids: ids }),
  });
  const oldMap = new Map(state.placed.map((p) => [p.item_id, p]));
  state.placed = res.items.map((p) => oldMap.get(p.item_id) || p);
  state.selectedItemId = id;
  renderPicker();
  renderCanvas();
  evaluateCanvas();
}

async function toggleItemOnCanvas(id) {
  if (state.placed.some((p) => p.item_id === id)) {
    state.placed = state.placed.filter((p) => p.item_id !== id);
    if (state.selectedItemId === id) state.selectedItemId = null;
    renderPicker();
    renderCanvas();
    evaluateCanvas();
  } else {
    await addItemToCanvas(id);
  }
}

function renderCanvas() {
  const canvas = $("#outfit-canvas");
  canvas.querySelectorAll(".canvas-piece").forEach((n) => n.remove());
  $("#canvas-empty").classList.toggle("hidden", state.placed.length > 0);

  const sorted = [...state.placed].sort((a, b) => a.z - b.z);
  for (const p of sorted) {
    const it = itemById(p.item_id);
    if (!it) continue;
    const div = document.createElement("div");
    div.className = `canvas-piece ${state.selectedItemId === p.item_id ? "selected" : ""} ${isWishlistItem(it) ? "is-wish" : ""}`;
    div.dataset.id = p.item_id;
    div.style.left = `${p.x * 100}%`;
    div.style.top = `${p.y * 100}%`;
    div.style.zIndex = String(p.z);
    div.style.transform = `translate(-50%, -50%) scale(${p.scale}) rotate(${p.rotation}deg)`;
    const bust = encodeURIComponent(it.provenance?.updated_at || "1");
    div.innerHTML = `<img src="${it.assets.cutout}?v=${bust}" alt="${escapeHtml(it.name)}" />`;

    div.addEventListener("pointerdown", (e) => startDragPiece(e, p.item_id));
    canvas.appendChild(div);
  }
}

$("#outfit-canvas").addEventListener("pointerdown", (e) => {
  if (e.target.id === "outfit-canvas") {
    state.selectedItemId = null;
    renderCanvas();
  }
});

$("#outfit-canvas").addEventListener(
  "wheel",
  (e) => {
    if (!state.selectedItemId) return;
    e.preventDefault();
    const p = state.placed.find((x) => x.item_id === state.selectedItemId);
    if (!p) return;
    p.scale = Math.max(0.3, Math.min(2.6, Number((p.scale * (e.deltaY < 0 ? 1.07 : 0.93)).toFixed(2))));
    renderCanvas();
  },
  { passive: false }
);

function startDragPiece(e, itemId) {
  e.stopPropagation();
  state.selectedItemId = itemId;
  renderCanvas();
  const canvasRect = $("#outfit-canvas").getBoundingClientRect();
  const p = state.placed.find((x) => x.item_id === itemId);
  if (!p) return;
  const startX = e.clientX;
  const startY = e.clientY;
  const origX = p.x;
  const origY = p.y;

  const onMove = (ev) => {
    const dx = (ev.clientX - startX) / canvasRect.width;
    const dy = (ev.clientY - startY) / canvasRect.height;
    p.x = Math.max(0.06, Math.min(0.94, Number((origX + dx).toFixed(3))));
    p.y = Math.max(0.06, Math.min(0.94, Number((origY + dy).toFixed(3))));
    const activeEl = $("#outfit-canvas").querySelector(`.canvas-piece[data-id="${itemId}"]`);
    if (activeEl) {
      activeEl.style.left = `${p.x * 100}%`;
      activeEl.style.top = `${p.y * 100}%`;
    }
  };
  const onUp = () => {
    window.removeEventListener("pointermove", onMove);
    window.removeEventListener("pointerup", onUp);
  };
  window.addEventListener("pointermove", onMove);
  window.addEventListener("pointerup", onUp);
}

function mutateSelected(fn) {
  const p = state.placed.find((x) => x.item_id === state.selectedItemId);
  if (!p) return showToast("先在画布中点选一件单品");
  fn(p);
  renderCanvas();
}

$("#t-shrink").addEventListener("click", () => mutateSelected((p) => (p.scale = Math.max(0.3, Number((p.scale * 0.9).toFixed(2))))));
$("#t-enlarge").addEventListener("click", () => mutateSelected((p) => (p.scale = Math.min(2.6, Number((p.scale * 1.1).toFixed(2))))));
$("#t-rot-l").addEventListener("click", () => mutateSelected((p) => (p.rotation -= 6)));
$("#t-rot-r").addEventListener("click", () => mutateSelected((p) => (p.rotation += 6)));
$("#t-front").addEventListener("click", () => mutateSelected((p) => (p.z = Math.max(...state.placed.map((x) => x.z), 100) + 10)));
$("#t-back").addEventListener("click", () => mutateSelected((p) => (p.z = Math.max(10, Math.min(...state.placed.map((x) => x.z), 100) - 10))));
$("#t-remove").addEventListener("click", () => {
  if (!state.selectedItemId) return;
  state.placed = state.placed.filter((p) => p.item_id !== state.selectedItemId);
  state.selectedItemId = null;
  renderPicker();
  renderCanvas();
  evaluateCanvas();
});
$("#t-clear").addEventListener("click", () => {
  state.placed = [];
  state.selectedItemId = null;
  renderPicker();
  renderCanvas();
  evaluateCanvas();
});
$("#btn-auto-layout").addEventListener("click", async () => {
  if (!state.placed.length) return;
  const res = await api("/api/outfits/auto-layout", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ item_ids: state.placed.map((p) => p.item_id) }),
  });
  state.placed = res.items;
  renderCanvas();
});

// ==========================================================================
// LIVE 3-AXIS CRITIQUE EVALUATION
// ==========================================================================
async function evaluateCanvas() {
  const res = await api("/api/outfits/evaluate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      item_ids: state.placed.map((p) => p.item_id),
      weather: currentWeatherPayload(),
      need_bag: $("#opt-need-bag").checked,
    }),
  });
  state.lastEvaluation = res;

  $("#diag-score").textContent = res.score || "--";
  $("#diag-summary").textContent = res.summary || "";

  // 3-Axis Telemetry
  const sc = res.scores || { wearability: res.score || 0, cohesion: res.score || 0, physique_edge: res.score || 0 };
  const setAxis = (txtSel, barSel, val) => {
    const n = state.placed.length ? Math.max(0, Math.min(100, Number(val || 0))) : 0;
    $(txtSel).textContent = state.placed.length ? `${n}` : "--";
    $(barSel).style.width = `${n}%`;
  };
  setAxis("#ax-wear", "#bar-wear", sc.wearability);
  setAxis("#ax-coh", "#bar-coh", sc.cohesion);
  setAxis("#ax-phys", "#bar-phys", sc.physique_edge);

  // Wishlist Pre-Purchase Delta Card
  const deltaBox = $("#wishlist-delta-card");
  if (res.wishlist_delta && res.wishlist_delta.wishlist_items?.length) {
    const wItems = res.wishlist_delta.wishlist_items;
    const allSpecs = wItems.flatMap((w) => (w.target_specs || []).slice(0, 2));
    deltaBox.innerHTML = `
      <div class="eyebrow">PRE-PURCHASE DELTA · 虚拟添置推演</div>
      <div class="delta-title">含 ${wItems.length} 件待购单品：${wItems.map((w) => escapeHtml(w.name)).join(" + ")}</div>
      <div class="delta-body">${escapeHtml(res.wishlist_delta.summary || wItems[0].unlocks_reason || "")}</div>
      ${allSpecs.length ? `<div class="delta-specs">${allSpecs.map((s) => `<span class="spec-pill">${escapeHtml(s)}</span>`).join("")}</div>` : ""}
    `;
    deltaBox.classList.remove("hidden");
  } else {
    deltaBox.classList.add("hidden");
  }

  // Actionable Styling / Wear Notes
  const notesBox = $("#wear-notes-box");
  const notes = res.styling_notes || [];
  if (notes.length) {
    $("#wear-notes-list").innerHTML = notes.map((n) => `<li>${escapeHtml(n)}</li>`).join("");
    notesBox.classList.remove("hidden");
  } else {
    notesBox.classList.add("hidden");
  }

  // Color Breakdown Bar
  const bar = $("#color-bar");
  const legend = $("#color-legend");
  if (!res.color_breakdown?.length) {
    bar.innerHTML = "";
    legend.innerHTML = `<span class="field-hint">画布暂无单品</span>`;
    $("#color-count-label").textContent = "—";
  } else {
    $("#color-count-label").textContent = `${res.color_breakdown.length} 主色域`;
    bar.innerHTML = res.color_breakdown
      .map((c) => `<div style="width:${Math.round(c.ratio * 100)}%;background:${c.hex}" title="${escapeHtml(c.name)} ${Math.round(c.ratio * 100)}%"></div>`)
      .join("");
    legend.innerHTML = res.color_breakdown
      .map((c) => `<span class="legend-item"><span class="swatch-dot" style="background:${c.hex}"></span>${escapeHtml(c.name)} ${Math.round(c.ratio * 100)}%</span>`)
      .join("");
  }

  // Findings Stream
  const badgeLabel = (c) =>
    c === "multi_source_consensus"
      ? "多博主共识"
      : c === "weather"
      ? "气象温控"
      : c === "personal"
      ? "体态定制"
      : c === "creative_exception"
      ? "高阶破局"
      : "单项法则";

  $("#findings-list").innerHTML = (res.findings || [])
    .map(
      (f) => `
      <div class="finding ${f.status}">
        <div class="finding-top">
          <span class="rule-code">${escapeHtml(f.rule_id)}</span>
          <span class="rule-badge">${badgeLabel(f.consensus)}</span>
        </div>
        <div class="finding-title">${escapeHtml(f.title)}</div>
        <div class="finding-detail">${escapeHtml(f.detail)}</div>
        ${f.action ? `<div class="finding-action">→ ${escapeHtml(f.action)}</div>` : ""}
      </div>`
    )
    .join("");
}

// ==========================================================================
// 4-ROUTE BESPOKE RECOMMENDER
// ==========================================================================
$("#btn-recommend").addEventListener("click", async () => {
  try {
    const res = await api("/api/outfits/recommend", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        target_style: $("#rec-style").value,
        occasion: $("#rec-occasion").value,
        anchor_item_id: state.anchorItemId || null,
        weather: currentWeatherPayload(),
        include_wishlist: $("#opt-include-wishlist").checked,
        need_bag: $("#opt-need-bag").checked,
      }),
    });

    if (!res.recommendations?.length) {
      return showToast("当前条件下没有可组合的搭配，请尝试取消锁定或调整温度");
    }

    state.recommendations = res.recommendations;
    const tabs = $("#rec-tabs");
    tabs.classList.remove("hidden");
    tabs.innerHTML = res.recommendations
      .map((r, i) => {
        const sc = r.scores || r.evaluation?.scores || {};
        const isWish = r.tier === "wishlist_delta" || (r.wishlist_ids && r.wishlist_ids.length > 0);
        return `
          <button class="route-card ${i === 0 ? "active" : ""} ${isWish ? "is-wishlist" : ""}" data-idx="${i}">
            <div class="route-top">
              <span class="route-title">${escapeHtml(r.title)}</span>
              <span class="route-score">${r.score}</span>
            </div>
            <div class="route-sub">${escapeHtml(r.subtitle)}</div>
            ${sc.wearability ? `<div class="route-axes"><span>可穿 ${sc.wearability}</span><span>完成 ${sc.cohesion}</span><span>体格 ${sc.physique_edge}</span></div>` : ""}
          </button>`;
      })
      .join("");

    $$(".route-card", tabs).forEach((b) => {
      b.addEventListener("click", () => {
        $$(".route-card", tabs).forEach((x) => x.classList.remove("active"));
        b.classList.add("active");
        applyRecommendation(Number(b.dataset.idx));
      });
    });

    applyRecommendation(0);
    showToast(`已生成 ${res.recommendations.length} 套差异化定制方案`);
  } catch (err) {
    showToast(err.message);
  }
});

function applyRecommendation(idx) {
  const rec = state.recommendations[idx];
  if (!rec) return;
  state.placed = rec.items.map((p) => ({ ...p }));
  state.selectedItemId = null;
  $("#outfit-title").value = rec.title;
  renderPicker();
  renderCanvas();
  evaluateCanvas();
}

// ==========================================================================
// VISUAL SAVED LOOKBOOK ARCHIVE
// ==========================================================================
function loadOutfitToCanvas(o) {
  if (!o) return;
  state.placed = (o.items || []).map((p) => ({ ...p }));
  state.selectedItemId = null;
  $("#outfit-title").value = o.title || "";
  renderPicker();
  renderCanvas();
  evaluateCanvas();
}

$("#btn-save-outfit").addEventListener("click", async () => {
  if (!state.placed.length) return showToast("画布还是空的");
  const title = $("#outfit-title").value.trim() || `Look ${new Date().toLocaleDateString()}`;
  const res = await api("/api/outfits", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      title,
      occasion: $("#rec-occasion").value,
      items: state.placed,
    }),
  });
  state.outfits = [res.outfit, ...state.outfits.filter((o) => o.id !== res.outfit.id)];
  renderSavedOutfits();
  showToast(`已收入造型画册「${title}」`);
});

function renderSavedOutfits() {
  $("#saved-count").textContent = `${state.outfits.length} 套`;
  const box = $("#saved-list");
  if (!state.outfits.length) {
    box.innerHTML = `<span class="field-hint">暂无已保存造型，搭配好后点「保存造型」存入私人画册。</span>`;
    return;
  }

  box.innerHTML = state.outfits
    .map((o) => {
      const sorted = [...(o.items || [])].sort((a, b) => (a.z || 0) - (b.z || 0));
      const imgs = sorted
        .map((p) => {
          const it = itemById(p.item_id);
          if (!it) return "";
          return `<img src="${it.assets.thumbnail}" style="left:${(p.x ?? 0.5) * 100}%;top:${(p.y ?? 0.5) * 100}%;transform:translate(-50%,-50%) scale(${p.scale ?? 0.9}) rotate(${p.rotation ?? 0}deg);z-index:${p.z ?? 100}" alt="" />`;
        })
        .join("");

      return `
        <article class="look-thumb-card" data-id="${o.id}">
          <button type="button" class="look-del-btn" data-del="${o.id}" title="删除">✕</button>
          <div class="look-mini-collage">${imgs}</div>
          <div class="look-thumb-meta">
            <div class="look-thumb-title">${escapeHtml(o.title)}</div>
            <div class="look-thumb-sub">${o.items.length} PIECES</div>
          </div>
        </article>`;
    })
    .join("");

  $$(".look-thumb-card", box).forEach((card) => {
    card.addEventListener("click", (e) => {
      const del = e.target.closest("[data-del]");
      if (del) {
        e.stopPropagation();
        deleteOutfit(del.dataset.del);
        return;
      }
      const o = state.outfits.find((x) => x.id === card.dataset.id);
      if (o) loadOutfitToCanvas(o);
    });
  });
}

async function deleteOutfit(id) {
  await api(`/api/outfits/${id}`, { method: "DELETE" });
  state.outfits = state.outfits.filter((o) => o.id !== id);
  renderSavedOutfits();
  showToast("已从画册移除");
}

// ==========================================================================
// HIGH-RES EDITORIAL LOOKBOOK PNG EXPORTER
// ==========================================================================
$("#btn-export-png").addEventListener("click", async () => {
  if (!state.placed.length) return showToast("画布为空");
  const W = 1080;
  const H = 1440;
  const cvs = document.createElement("canvas");
  cvs.width = W;
  cvs.height = H;
  const ctx = cvs.getContext("2d");

  // Warm Gallery Alabaster Paper
  ctx.fillStyle = "#F1EEE7";
  ctx.fillRect(0, 0, W, H);

  // Subtle hairline architectural frame
  ctx.strokeStyle = "rgba(20, 19, 18, 0.14)";
  ctx.lineWidth = 2;
  ctx.strokeRect(36, 36, W - 72, H - 72);

  // Top editorial metadata
  ctx.fillStyle = "#767067";
  ctx.font = "500 20px Consolas, monospace";
  ctx.fillText("STYLE COMMANDER · PRIVATE ATELIER", 66, 84);
  const scoreTxt = state.lastEvaluation?.score ? `SCORE ${state.lastEvaluation.score}` : "LOOKBOOK";
  ctx.textAlign = "right";
  ctx.fillText(`${$("#header-weather-text").textContent}  |  ${scoreTxt}`, W - 66, 84);
  ctx.textAlign = "left";

  // Draw garments with soft shadow
  const sorted = [...state.placed].sort((a, b) => a.z - b.z);
  for (const p of sorted) {
    const it = itemById(p.item_id);
    if (!it) continue;
    try {
      const img = await loadImage(it.assets.cutout);
      const drawW = W * 0.43 * p.scale;
      const drawH = (img.height / img.width) * drawW;
      ctx.save();
      ctx.shadowColor = "rgba(20, 18, 15, 0.16)";
      ctx.shadowBlur = 28;
      ctx.shadowOffsetY = 16;
      ctx.translate(p.x * W, 70 + p.y * (H - 210));
      ctx.rotate((p.rotation * Math.PI) / 180);
      ctx.drawImage(img, -drawW / 2, -drawH / 2, drawW, drawH);
      ctx.restore();
    } catch {
      // Skip unreadable asset without failing full export
    }
  }

  // Bottom editorial title + color swatches
  const title = $("#outfit-title").value.trim() || "CURATED SILHOUETTE";
  ctx.fillStyle = "#141312";
  ctx.font = "600 34px Georgia, 'Noto Serif SC', serif";
  ctx.fillText(title, 66, H - 100);

  const cb = state.lastEvaluation?.color_breakdown || [];
  let sx = 66;
  for (const c of cb) {
    ctx.fillStyle = c.hex;
    ctx.beginPath();
    ctx.arc(sx + 10, H - 64, 9, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = "rgba(0,0,0,0.2)";
    ctx.lineWidth = 1;
    ctx.stroke();
    ctx.fillStyle = "#6B655D";
    ctx.font = "500 18px sans-serif";
    const label = `${c.name} ${Math.round(c.ratio * 100)}%`;
    ctx.fillText(label, sx + 26, H - 58);
    sx += ctx.measureText(label).width + 48;
  }

  const a = document.createElement("a");
  a.download = `${title.replace(/\s+/g, "-")}.png`;
  a.href = cvs.toDataURL("image/png");
  a.click();
  showToast("已导出 1080×1440 杂志风画报 PNG");
});

function loadImage(src) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => resolve(img);
    img.onerror = reject;
    img.src = src;
  });
}

// ==========================================================================
// GARMENT INSPECTOR MODAL
// ==========================================================================
function openItemModal(id) {
  const it = state.items.find((x) => x.id === id);
  if (!it) return;
  state.editingItemId = id;
  const bust = encodeURIComponent(it.provenance?.updated_at || Date.now());
  $("#m-img").src = `${it.assets.cutout}?v=${bust}`;
  $("#m-name").value = it.name || "";
  $("#m-group").value = it.category?.group || "top";
  $("#m-layer").value = roleOf(it);
  $("#m-fit").value = it.construction?.fit || "regular";
  $("#m-hem").value = it.construction?.hem_shape || "straight";
  $("#m-leg").value = it.construction?.leg_shape || "";
  $("#m-status").value = it.inventory?.status || "available";
  $("#m-struct").value = it.fabric?.structure ?? 0.5;
  $("#m-struct-val").textContent = $("#m-struct").value;
  $("#m-form").value = it.styling?.formality ?? 0.4;
  $("#m-form-val").textContent = $("#m-form").value;
  $("#m-texture").value = it.fabric?.texture || "fine";
  $("#m-style").value = (it.styling?.styles && it.styling.styles[0]) || "sharp_dark";
  $("#m-notes").value = it.personal_fit?.notes || "";

  const pal = it.appearance?.palette || [];
  $("#m-palette").innerHTML = pal
    .map(
      (c) =>
        `<div class="legend-item"><span class="swatch-dot" style="background:${c.hex}"></span> <strong>${escapeHtml(c.name)}</strong> ${c.hex} (${Math.round(c.ratio * 100)}%)</div>`
    )
    .join("");

  $("#item-modal").classList.remove("hidden");
}

$("#m-struct").addEventListener("input", (e) => ($("#m-struct-val").textContent = e.target.value));
$("#m-form").addEventListener("input", (e) => ($("#m-form-val").textContent = e.target.value));
$("#m-close").addEventListener("click", () => $("#item-modal").classList.add("hidden"));
$("#item-modal").addEventListener("click", (e) => {
  if (e.target.id === "item-modal") $("#item-modal").classList.add("hidden");
});

$("#m-save").addEventListener("click", async () => {
  const id = state.editingItemId;
  if (!id) return;
  const patch = {
    name: $("#m-name").value.trim() || "未命名单品",
    category: { group: $("#m-group").value, type: $("#m-group").value },
    construction: {
      fit: $("#m-fit").value,
      hem_shape: $("#m-hem").value,
      leg_shape: $("#m-leg").value || null,
    },
    fabric: {
      structure: parseFloat($("#m-struct").value),
      texture: $("#m-texture").value,
    },
    styling: {
      layer_role: $("#m-layer").value,
      formality: parseFloat($("#m-form").value),
      styles: [$("#m-style").value],
    },
    inventory: { status: $("#m-status").value },
    personal_fit: { notes: $("#m-notes").value.trim() },
  };
  try {
    const res = await api(`/api/items/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(patch),
    });
    state.items = state.items.map((x) => (x.id === id ? res.item : x));
    renderWardrobe();
    renderPicker();
    if (state.placed.some((p) => p.item_id === id)) evaluateCanvas();
    $("#item-modal").classList.add("hidden");
    showToast("已保存单品属性");
  } catch (err) {
    showToast(err.message);
  }
});

$("#m-delete").addEventListener("click", async () => {
  const id = state.editingItemId;
  if (!id || !confirm("确定从私人衣橱移除这件单品？")) return;
  await api(`/api/items/${id}`, { method: "DELETE" });
  state.items = state.items.filter((x) => x.id !== id);
  state.placed = state.placed.filter((p) => p.item_id !== id);
  $("#item-modal").classList.add("hidden");
  renderWardrobe();
  renderPicker();
  renderCanvas();
  showToast("已删除单品");
});

$("#m-recut-border").addEventListener("click", () => recutActive("border"));
$("#m-recut-orig").addEventListener("click", () => recutActive("original"));

async function recutActive(mode) {
  const id = state.editingItemId;
  if (!id) return;
  showToast("正在重新处理图像与色彩...");
  const res = await api(`/api/items/${id}/recut?mode=${mode}`, { method: "POST" });
  state.items = state.items.map((x) => (x.id === id ? res.item : x));
  openItemModal(id);
  renderWardrobe();
  renderCanvas();
  showToast("已更新图像");
}

$("#m-vlm").addEventListener("click", async () => {
  const id = state.editingItemId;
  if (!id) return;
  showToast("正在调用 VLM 自动识图...");
  try {
    const res = await api(`/api/items/${id}/analyze`, { method: "POST" });
    state.items = state.items.map((x) => (x.id === id ? res.item : x));
    openItemModal(id);
    renderWardrobe();
    showToast("VLM 识图完成");
  } catch (err) {
    showToast(err.message);
  }
});

$("#m-to-canvas").addEventListener("click", async () => {
  const id = state.editingItemId;
  $("#item-modal").classList.add("hidden");
  switchTab("canvas");
  if (!state.placed.some((p) => p.item_id === id)) {
    await addItemToCanvas(id);
  }
});

// ==========================================================================
// TAB 4: CLIENT BIOMETRIC DOSSIER
// ==========================================================================
function renderProfile() {
  const p = state.profile || {};
  $("#p-city").value = p.city || "南通";
  $("#p-height").value = p.height_cm ?? "";
  $("#p-weight").value = p.weight_kg ?? "";
  $("#p-shoulder").value = p.shoulder_cm ?? "";
  $("#p-chest").value = p.chest_cm ?? "";
  $("#p-waist").value = p.waist_cm ?? "";
  $("#p-hip").value = p.hip_cm ?? "";
  $("#p-thigh-cm").value = p.thigh_cm ?? "";
  $("#p-outseam").value = p.outseam_cm ?? "";
  $("#p-inseam").value = p.inseam_cm ?? "";
  $("#p-shoulder-type").value = p.shoulder_type || "balanced";
  $("#p-leg-ratio").value = p.torso_leg_ratio || "balanced";
  $("#p-thigh").value = p.thigh_build || "average";
  $("#p-belly").value = p.belly_note || "flat";
  $("#p-body-notes").value = p.body_notes || "";
  $("#p-skin-tone").value = p.skin_tone || "fair";
  $("#p-undertone").value = p.undertone || "neutral";
  $("#p-contrast").value = p.contrast || "high";
  $("#p-face-lines").value = p.face_lines || "sharp";
  $("#p-face-weight").value = p.facial_weight || "medium";
  $("#p-glasses-hair").value = p.glasses_hair || "";
  $("#p-direction").value = p.preferred_direction || "sharp_dark";
  $("#p-w1").value = p.three_words?.practical || "";
  $("#p-w2").value = p.three_words?.aspirational || "";
  $("#p-w3").value = p.three_words?.emotional || "";
  $("#p-near-ok").value = (p.preferred_near_face_colors || []).join(", ");
  $("#p-near-no").value = (p.avoid_near_face_colors || []).join(", ");
  $("#p-dislikes").value = (p.dislikes || []).join(", ");
  $("#p-ref-top").value = p.reference_garments?.favorite_top || "";
  $("#p-ref-bottom").value = p.reference_garments?.favorite_bottom || "";
  $("#p-ref-outer").value = p.reference_garments?.favorite_outerwear || "";

  if (p.height_cm && p.weight_kg) {
    $("#dossier-headline").textContent = `${p.height_cm} CM · ${p.weight_kg} KG 定制体格档案`;
  }

  const bust = Date.now();
  if (p.photos?.full_body) {
    $("#slot-full-preview").innerHTML = `<img src="${p.photos.full_body}?v=${bust}" alt="体态照" />`;
  }
  if (p.photos?.face_portrait) {
    $("#slot-face-preview").innerHTML = `<img src="${p.photos.face_portrait}?v=${bust}" alt="正脸照" />`;
  }
  renderProfileAnalysis();
}

function renderProfileAnalysis() {
  const a = state.profileAnalysis || {};
  const m = a.metrics || {};
  const p = state.profile || {};
  const tiles = [];
  if (p.shoulder_cm) tiles.push(["肩宽", `${p.shoulder_cm} cm`]);
  if (m.chest_minus_waist_cm != null) tiles.push(["胸腰落差", `${m.chest_minus_waist_cm} cm`]);
  if (m.hip_minus_waist_cm != null) tiles.push(["臀腰落差", `${m.hip_minus_waist_cm} cm`]);
  if (m.thigh_cm != null) tiles.push(["大腿围", `${m.thigh_cm} cm`]);
  if (m.min_pant_thigh_flat_cm != null) tiles.push(["无弹裤腿底线", `≥${Math.max(35.5, m.min_pant_thigh_flat_cm)} cm`]);
  if (m.bmi != null) tiles.push(["BMI", m.bmi]);

  $("#p-metrics").innerHTML = tiles
    .map(([k, v]) => `<div class="t-tile"><div class="k">${k}</div><div class="v">${v}</div></div>`)
    .join("");

  const dirs = a.directives || [];
  $("#p-directives").innerHTML = dirs
    .map((d) => `<div class="directive-card"><strong>${escapeHtml(d.dim)}</strong>${escapeHtml(d.rule)}</div>`)
    .join("");
}

$("#btn-save-profile").addEventListener("click", async () => {
  const split = (s) => s.split(/[,，]/).map((x) => x.trim()).filter(Boolean);
  const num = (sel) => ($(sel).value === "" ? null : Number($(sel).value));
  const payload = {
    city: $("#p-city").value.trim() || "南通",
    height_cm: num("#p-height"),
    weight_kg: num("#p-weight"),
    shoulder_cm: num("#p-shoulder"),
    chest_cm: num("#p-chest"),
    waist_cm: num("#p-waist"),
    hip_cm: num("#p-hip"),
    thigh_cm: num("#p-thigh-cm"),
    outseam_cm: num("#p-outseam"),
    inseam_cm: num("#p-inseam"),
    shoulder_type: $("#p-shoulder-type").value,
    torso_leg_ratio: $("#p-leg-ratio").value,
    thigh_build: $("#p-thigh").value,
    belly_note: $("#p-belly").value,
    body_notes: $("#p-body-notes").value.trim(),
    skin_tone: $("#p-skin-tone").value,
    undertone: $("#p-undertone").value,
    contrast: $("#p-contrast").value,
    face_lines: $("#p-face-lines").value,
    facial_weight: $("#p-face-weight").value,
    glasses_hair: $("#p-glasses-hair").value.trim(),
    preferred_direction: $("#p-direction").value,
    three_words: {
      practical: $("#p-w1").value.trim(),
      aspirational: $("#p-w2").value.trim(),
      emotional: $("#p-w3").value.trim(),
    },
    preferred_near_face_colors: split($("#p-near-ok").value),
    avoid_near_face_colors: split($("#p-near-no").value),
    dislikes: split($("#p-dislikes").value),
    reference_garments: {
      favorite_top: $("#p-ref-top").value.trim(),
      favorite_bottom: $("#p-ref-bottom").value.trim(),
      favorite_outerwear: $("#p-ref-outer").value.trim(),
    },
  };
  const res = await api("/api/profile", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  state.profile = res.profile;
  state.profileAnalysis = res.analysis;
  $("#w-city").value = payload.city;
  syncHeaderWeather();
  renderProfileAnalysis();
  if (state.placed.length) evaluateCanvas();
  showToast("体态档案已保存并重算定制规则");
});

async function uploadPersonalPhoto(slot, file) {
  const fd = new FormData();
  fd.append("file", file);
  const res = await api(`/api/profile/photo/${slot}`, { method: "POST", body: fd });
  state.profile = res.profile;
  renderProfile();
  showToast(`已更新本地参考照 (${slot})`);
}
$("#btn-up-full").addEventListener("click", () => $("#up-photo-full").click());
$("#slot-full-preview").addEventListener("click", () => $("#up-photo-full").click());
$("#up-photo-full").addEventListener("change", (e) => {
  if (e.target.files?.[0]) uploadPersonalPhoto("full_body", e.target.files[0]);
});
$("#btn-up-face").addEventListener("click", () => $("#up-photo-face").click());
$("#slot-face-preview").addEventListener("click", () => $("#up-photo-face").click());
$("#up-photo-face").addEventListener("change", (e) => {
  if (e.target.files?.[0]) uploadPersonalPhoto("face_portrait", e.target.files[0]);
});

// ==========================================================================
// TAB 5: KNOWLEDGE CODEX
// ==========================================================================
$$("#kb-filters .f-tab").forEach((c) => {
  c.addEventListener("click", () => {
    $$("#kb-filters .f-tab").forEach((x) => x.classList.remove("active"));
    c.classList.add("active");
    state.kbFilter = c.dataset.kb;
    renderKnowledge();
  });
});

function renderKnowledge() {
  const rules = state.knowledge?.rules || [];
  const filtered = rules.filter((r) => {
    if (state.kbFilter === "all") return true;
    if (state.kbFilter === "consensus") return r.consensus_level === "multi_source_consensus";
    return r._domain === state.kbFilter;
  });

  $("#rules-grid").innerHTML = filtered
    .map(
      (r) => `
      <article class="rule-card">
        <div class="finding-top">
          <span class="rule-code">${escapeHtml(r.id)}</span>
          <span class="rule-badge">${r.consensus_level === "multi_source_consensus" ? "多博主共识" : "单项技巧"}</span>
          <span class="strip-sub">${(r.source_videos || []).join(", ")}</span>
        </div>
        <h4>${escapeHtml(r.title)}</h4>
        <p>${escapeHtml(r.core_principle || "")}</p>
      </article>`
    )
    .join("");
}

// ==========================================================================
// SETTINGS & AGENT HANDOFF
// ==========================================================================
$("#btn-open-settings").addEventListener("click", async () => {
  const s = await api("/api/settings");
  $("#s-base").value = s.vlm_base_url || "";
  $("#s-model").value = s.vlm_model || "";
  $("#s-key").value = "";
  $("#s-rembg-status").textContent = `本地 rembg：${s.rembg_installed ? "已安装" : "未安装（使用内置快速抠图）"} · VLM Key：${s.has_api_key ? "已配置" : "未配置"}`;
  $("#settings-modal").classList.remove("hidden");
});
$("#s-close").addEventListener("click", () => $("#settings-modal").classList.add("hidden"));
$("#settings-modal").addEventListener("click", (e) => {
  if (e.target.id === "settings-modal") $("#settings-modal").classList.add("hidden");
});
$("#s-save").addEventListener("click", async () => {
  await api("/api/settings", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      vlm_base_url: $("#s-base").value.trim(),
      vlm_model: $("#s-model").value.trim(),
      vlm_api_key: $("#s-key").value.trim(),
    }),
  });
  $("#settings-modal").classList.add("hidden");
  showToast("视觉模型设置已保存");
});

$("#btn-copy-agent").addEventListener("click", async () => {
  const ver = state.knowledge?.active_version || "1.2.0";
  const text = `我已更新 Style Commander 私人衣橱（现有 ${state.items.length} 件，待购推演 ${state.wishlist.length} 件）：\n- 衣橱数据：${state.wardrobePath}\n- 个人体态档案：F:\\大模型项目\\style-commander\\personal\\profile.json\n请按 .agents/skills/fashion-director/SKILL.md (v${ver}) 为我定制四路搭配并评估待购单品 ROI。`;
  try {
    await navigator.clipboard.writeText(text);
    showToast("已复制档案路径与交接指令，直接发给 Codex / Muse");
  } catch {
    prompt("复制下方文本发给 Codex / Muse：", text);
  }
});

bootstrap().catch((err) => showToast(`初始化失败：${err.message}`));
