// Closet upload, tagging, filtering and item management live together for easy editing.
import { CATEGORIES, COLORS, COVERAGE_OPTIONS, FIT_OPTIONS, IMAGE_JPEG_QUALITY, IMAGE_MAX_WIDTH, LOW_CONFIDENCE_THRESHOLD, METALS, PATTERNS, SEASONS, STYLES, SUB_TYPES, TAGGING_URL } from "./config.js";
import { addItem, deleteItem, getItems, updateItem } from "./storage.js";
import { escapeHTML, renderSkeletons, showModal, toast } from "./ui.js";

let activeObjectUrls = [];

// Compress a supported image in the browser and return a JPEG blob and dimensions.
export async function compressImage(file) {
  if (!file.type.startsWith("image/")) throw new Error(`${file.name} is not a supported image.`);
  const imageUrl = URL.createObjectURL(file);
  try {
    const image = await new Promise((resolve, reject) => {
      const element = new Image();
      element.onload = () => resolve(element);
      element.onerror = () => reject(new Error(`Could not read ${file.name}.`));
      element.src = imageUrl;
    });
    const scale = Math.min(1, IMAGE_MAX_WIDTH / image.width);
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(image.width * scale);
    canvas.height = Math.round(image.height * scale);
    canvas.getContext("2d").drawImage(image, 0, 0, canvas.width, canvas.height);
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", IMAGE_JPEG_QUALITY));
    if (!blob) throw new Error(`Could not compress ${file.name}.`);
    return { blob, width: canvas.width, height: canvas.height };
  } finally {
    URL.revokeObjectURL(imageUrl);
  }
}

// Request optional vision tags from the local server only after the user has consented.
async function requestAutoTags(blob) {
  const form = new FormData();
  form.append("image", blob, "closet-item.jpg");
  const response = await fetch(TAGGING_URL, { method: "POST", body: form });
  if (!response.ok) throw new Error("Auto-tagging is unavailable.");
  return response.json();
}

// Create the editable tag form for an item and return the user's completed fields.
async function editTags(item) {
  const fields = [
    ["name", "Item name", item.name || "", "text"],
    ["category", "Category", item.category || "top", "select", CATEGORIES],
    ["subType", "Subtype", item.subType || "t-shirt", "select", SUB_TYPES],
    ["color", "Main colour", item.color || "black", "select", COLORS],
    ["secondaryColor", "Secondary colour", item.secondaryColor || "", "select", ["", ...COLORS]],
    ["pattern", "Pattern", item.pattern || "solid", "select", PATTERNS],
    ["formality", "Formality (1–5)", item.formality || 2, "number"],
    ["season", "Season", item.season || "all", "select", SEASONS],
    ["warmth", "Warmth (1–5)", item.warmth || 2, "number"],
    ["fit", "Fit", item.fit || "unknown", "select", FIT_OPTIONS],
    ["coverage", "Coverage", item.coverage || "unknown", "select", COVERAGE_OPTIONS],
    ["waterproof", "Waterproof", String(Boolean(item.waterproof)), "select", ["false", "true"]],
    ["metalTone", "Metal tone", item.metalTone || "none", "select", METALS],
    ["notes", "Notes", item.notes || "", "text"]
  ];
  const body = `<div class="settings-grid">${fields.map(([name, label, value, type, options]) => {
    const control = type === "select"
      ? `<select name="${name}">${options.map((option) => `<option value="${escapeHTML(option)}"${String(value) === String(option) ? " selected" : ""}>${escapeHTML(option || "None")}</option>`).join("")}</select>`
      : `<input name="${name}" type="${type}" value="${escapeHTML(value)}"${type === "number" ? ' min="1" max="5" step="1"' : ""}${name === "name" ? " required" : ""}>`;
    return `<div class="field"><label for="tag-${name}">${escapeHTML(label)}</label>${control.replace(`name="${name}"`, `id="tag-${name}" name="${name}"`)}</div>`;
  }).join("")}
    <fieldset class="field choice-fieldset grid-wide"><legend class="field-label">Style tags</legend><div class="pill-list">
      ${STYLES.map((style) => `<label class="choice"><input type="checkbox" name="styles" value="${escapeHTML(style)}"${(item.styles || []).includes(style) ? " checked" : ""}><span>${escapeHTML(style)}</span></label>`).join("")}
    </div></fieldset></div>`;
  const result = await showModal(item.id ? "Edit closet item" : "Review item details", body, item.id ? "Save changes" : "Add to closet");
  if (!result) return null;
  return {
    ...result,
    formality: Number(result.formality), warmth: Number(result.warmth),
    waterproof: result.waterproof === "true",
    styles: Array.isArray(result.styles) ? result.styles : result.styles ? [result.styles] : []
  };
}

// Render the closet cards and revoke any old preview URLs before rebuilding them.
export async function renderCloset(grid, items) {
  activeObjectUrls.forEach((url) => URL.revokeObjectURL(url));
  activeObjectUrls = [];
  if (!items.length) {
    grid.innerHTML = `<div class="empty-state card grid-wide">
      <div><div class="empty-emoji" aria-hidden="true">🧺</div><h2>Your closet is ready for its first piece</h2>
      <p>Add a few favourites to start building outfits from what you own.</p>
      <button class="button button--soft" type="button" data-load-samples>Load sample closet</button></div></div>`;
    return;
  }
  grid.innerHTML = items.map((item) => {
    const color = colorHex(item.color);
    let image = `<div class="item-image" style="--item-color:${color}" role="img" aria-label="${escapeHTML(item.name)} preview">${categoryEmoji(item.category)}</div>`;
    if (item.thumbUrl) {
      image = `<div class="item-image"><img src="${escapeHTML(item.thumbUrl)}" alt="${escapeHTML(item.name)}"></div>`;
    }
    if (item.image instanceof Blob) {
      const url = URL.createObjectURL(item.image);
      activeObjectUrls.push(url);
      image = `<div class="item-image"><img src="${url}" alt="${escapeHTML(item.name)}"></div>`;
    }
    return `<article class="item-card card" data-item-id="${escapeHTML(item.id)}">
      ${image}<div class="item-content"><div class="row wrap">
        <h3>${escapeHTML(item.name)}</h3>${item.needsReview ? '<span class="badge badge--warning">Needs review</span>' : ""}
        ${item.laundry ? '<span class="badge badge--quiet">In laundry</span>' : ""}
      </div><p>${escapeHTML(item.color)} · ${escapeHTML(item.category)} · ${escapeHTML(item.season)}</p>
      <div class="item-actions"><button class="button button--small button--secondary" type="button" data-edit>Edit</button>
      <button class="button button--small button--secondary" type="button" data-laundry>${item.laundry ? "Ready to wear" : "Laundry"}</button>
      <button class="button button--small button--danger" type="button" data-delete>Delete</button></div>
      </div></article>`;
  }).join("");
}

// Initialize uploads, filters, sample data and edit actions for the closet page.
export async function initCloset(root, loadSamples) {
  const grid = root.querySelector("#closet-grid");
  const picker = root.querySelector("#item-upload");
  const dropZone = root.querySelector("#upload-zone");
  const progress = root.querySelector("#upload-progress");
  const countLabel = root.querySelector("#closet-count");
  renderSkeletons(grid);
  let allItems = await getItems();
  const refresh = async () => {
    allItems = await getItems();
    countLabel.textContent = `${allItems.length} ${allItems.length === 1 ? "piece" : "pieces"}`;
    applyFilters(root, grid, allItems);
  };
  const uploadFiles = async (files) => {
    const selected = [...files];
    if (!selected.length) return;
    const consent = root.querySelector("#tag-consent").checked;
    progress.classList.remove("hidden");
    const bar = progress.querySelector("span");
    bar.style.width = "0%";
    progress.setAttribute("aria-valuemin", "0");
    progress.setAttribute("aria-valuemax", "100");
    progress.setAttribute("aria-valuenow", "0");
    for (let index = 0; index < selected.length; index += 1) {
      try {
        const compressed = await compressImage(selected[index]);
        const fallbackName = selected[index].name.replace(/\.[^.]+$/, "");
        let tags = { name: fallbackName, category: "top", color: "black", pattern: "solid", confidence: 0 };
        if (consent) {
          try { tags = { ...tags, ...(await requestAutoTags(compressed.blob)) }; }
          catch (error) { toast("Auto-tagging isn't available; please add the details manually.", "error"); }
        }
        tags.name = tags.name || fallbackName;
        const record = {
          ...tags, id: createId(), image: compressed.blob, width: compressed.width, height: compressed.height,
          formality: Number(tags.formality) || 2, warmth: Number(tags.warmth) || 2,
          season: tags.season || "all", subType: tags.subType || "other", metalTone: tags.metalTone || "none",
          waterproof: tags.waterproof === true || tags.waterproof === "yes", createdAt: new Date().toISOString(), laundry: false,
          needsReview: Number(tags.confidence || 0) < LOW_CONFIDENCE_THRESHOLD
        };
        const details = await editTags(record);
        if (details) await addItem({ ...record, ...details });
      } catch (error) {
        toast(error.message || "This photo could not be added.", "error");
      }
      const progressValue = Math.round(((index + 1) / selected.length) * 100);
      bar.style.width = `${progressValue}%`;
      progress.setAttribute("aria-valuenow", String(progressValue));
    }
    progress.classList.add("hidden");
    picker.value = "";
    await refresh();
  };
  picker.addEventListener("change", (event) => uploadFiles(event.target.files));
  dropZone.addEventListener("dragover", (event) => { event.preventDefault(); dropZone.classList.add("is-dragging"); });
  dropZone.addEventListener("dragleave", () => dropZone.classList.remove("is-dragging"));
  dropZone.addEventListener("drop", (event) => {
    event.preventDefault(); dropZone.classList.remove("is-dragging"); uploadFiles(event.dataTransfer.files);
  });
  root.querySelectorAll("[data-filter]").forEach((control) => control.addEventListener("input", () => applyFilters(root, grid, allItems)));
  grid.addEventListener("click", async (event) => {
    if (event.target.closest("[data-load-samples]")) {
      try { await loadSamples(); await refresh(); }
      catch (error) { toast(error.message || "Could not load sample items.", "error"); }
      return;
    }
    const card = event.target.closest("[data-item-id]");
    if (!card) return;
    const item = allItems.find((entry) => entry.id === card.dataset.itemId);
    try {
      if (event.target.closest("[data-delete]")) {
        if (window.confirm(`Delete "${item.name}" from your closet?`)) await deleteItem(item.id);
      } else if (event.target.closest("[data-laundry]")) {
        await updateItem({ ...item, laundry: !item.laundry });
      } else if (event.target.closest("[data-edit]")) {
        const changes = await editTags(item);
        if (changes) await updateItem({ ...item, ...changes });
      }
      await refresh();
    } catch (error) {
      toast(error.message || "The closet could not be updated.", "error");
    }
  });
  await refresh();
}

// Apply text, category, colour, season, occasion and sort selections to closet cards.
function applyFilters(root, grid, items) {
  const search = root.querySelector("#filter-search").value.toLowerCase();
  const category = root.querySelector("#filter-category").value;
  const color = root.querySelector("#filter-color").value;
  const season = root.querySelector("#filter-season").value;
  let occasion = null;
  try { occasion = JSON.parse(root.querySelector("#filter-occasion").value || "null"); }
  catch (error) { console.error("Could not read occasion filter.", error); }
  const filtered = items.filter((item) => {
    const text = `${item.name} ${item.subType} ${item.notes}`.toLowerCase();
    const formality = item.formality || 1;
    return text.includes(search) && (!category || item.category === category)
      && (!color || item.color === color) && (!season || item.season === season)
      && (!occasion || formality >= occasion[0] && formality <= occasion[1]);
  });
  const sort = root.querySelector("#filter-sort").value;
  filtered.sort((a, b) => sort === "name" ? a.name.localeCompare(b.name) : b.createdAt.localeCompare(a.createdAt));
  renderCloset(grid, filtered);
}

// Map common color labels to presentation-safe CSS values.
function colorHex(color = "") {
  return ({
    black: "var(--swatch-black)", white: "var(--swatch-white)", cream: "var(--swatch-cream)", beige: "var(--swatch-beige)",
    brown: "var(--swatch-brown)", grey: "var(--swatch-grey)", navy: "var(--swatch-navy)", blue: "var(--swatch-blue)",
    green: "var(--swatch-green)", sage: "var(--swatch-sage)", red: "var(--swatch-red)", pink: "var(--swatch-pink)",
    blush: "var(--swatch-blush)", orange: "var(--swatch-orange)", yellow: "var(--swatch-yellow)", purple: "var(--swatch-purple)", multi: "var(--swatch-multi)"
  })[color] || "var(--peach)";
}

// Choose a simple category symbol when an item has no uploaded photo.
function categoryEmoji(category) {
  return ({ top: "👕", bottom: "👖", dress: "👗", "ethnic wear": "🧣", outerwear: "🧥", shoes: "👟", bag: "👜", jewellery: "💍" })[category] || "🧺";
}

// Make a stable-enough unique identifier for local records.
function createId() {
  return globalThis.crypto?.randomUUID?.() || `item-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}
