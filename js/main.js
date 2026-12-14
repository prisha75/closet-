// Page entry point: each HTML page declares its page key on the body.
import { APP_NAME, CATEGORIES, COLORS, COMFORT_OPTIONS, METALS, NAV_ITEMS, OCCASIONS, SEASONS, STYLES } from "./config.js";
import { initCloset } from "./closet.js";
import { outfitsContent, initOutfits } from "./outfitPage.js";
import { addItem, clearAllData, deleteOutfit, getItems, getOutfits, getWearHistory } from "./storage.js";
import { clearPreferences, getPreferences, savePreferences } from "./preferences.js";
import { apiFetch, getAccessToken, getStoredUser, isSignedIn, login, logout, register } from "./api.js";
import { loadBackendPreferences } from "./preferences.js";
import { escapeHTML, releaseCollageImages, renderCollage, renderShell, renderSkeletons, showModal, toast } from "./ui.js";

const page = document.body.dataset.page || "home";
document.title = page === "home" ? `${APP_NAME} — outfits from your own closet` : `${pageTitle(page)} — ${APP_NAME}`;
document.documentElement.dataset.theme = getPreferences().theme;

// Start the selected page and report initialization errors visibly.
async function start() {
  window.__closetmuseSignedIn = isSignedIn();
  if (isSignedIn()) {
    await loadBackendPreferences();
  }
  const content = page === "home" ? homeContent()
    : page === "closet" ? closetContent()
      : page === "outfits" ? outfitsContent()
        : page === "favorites" ? favoritesContent()
          : settingsContent();
  renderShell(page, content, NAV_ITEMS);
  initAccountControls();
  if (page === "home") await initHome();
  if (page === "closet") await initCloset(document.querySelector("#closet-page"), loadSamples);
  if (page === "outfits") await initOutfits();
  if (page === "favorites") await initFavorites();
  if (page === "settings") initSettings();
}

// Sign in, register or sign out without changing the warm-pastel page layout.
function initAccountControls() {
  const button = document.querySelector("[data-auth-action]");
  if (!button) return;
  const user = getStoredUser();
  button.textContent = isSignedIn() ? `Sign out · ${user?.display_name || user?.email || "Account"}` : "Sign in";
  button.addEventListener("click", async () => {
    if (isSignedIn()) {
      if (!window.confirm("Sign out of ClosetMuse on this device?")) return;
      await logout();
      window.location.reload();
      return;
    }
    const mode = await showModal(
      "Sign in to ClosetMuse",
      `<div class="field"><label for="auth-mode">Account action</label><select id="auth-mode" name="mode"><option value="login">Sign in</option><option value="register">Create account</option></select></div>
       <div class="field"><label for="auth-email">Email</label><input id="auth-email" name="email" type="email" required></div>
       <div class="field"><label for="auth-password">Password</label><input id="auth-password" name="password" type="password" minlength="8" required></div>
       <div class="field"><label for="auth-name">Display name (sign-up only)</label><input id="auth-name" name="displayName" type="text" maxlength="60"></div>`,
      "Continue",
    );
    if (!mode) return;
    try {
      if (mode.mode === "register") await register(mode.email, mode.password, mode.displayName);
      else await login(mode.email, mode.password);
      await loadBackendPreferences();
      toast("Signed in. Your account wardrobe is ready.");
      window.location.reload();
    } catch (error) {
      toast(error.message || "Could not sign in.", "error");
    }
  });
}

// Render the welcoming homepage and a small feature summary.
function homeContent() {
  return `<main id="main-content"><section class="container hero">
    <div class="hero-copy"><span class="eyebrow">A little more you, every day</span>
      <h1>Get dressed with a little more <em>muse.</em></h1>
      <p>${escapeHTML(APP_NAME)} turns the pieces you already own into thoughtful outfits for your day, the weather and your style.</p>
      <div class="row wrap"><a class="button" href="pages/outfits.html">Find my outfit <span aria-hidden="true">→</span></a>
        <a class="button button--secondary" href="pages/closet.html">Explore my closet</a></div>
      <div id="onboarding-card" class="card panel onboarding-card">
        <div class="row wrap"><div><strong>Make it feel like you</strong><p class="onboarding-summary">Set favourite colours, comfort and style preferences.</p></div>
        <button id="start-onboarding" class="button button--small button--soft" type="button">Set my style</button></div>
      </div>
    </div><div class="hero-art"><img class="hero-illustration" src="assets/images/wardrobe.svg" alt="Pastel illustration of clothes hanging in a wardrobe"></div>
  </section><section class="container feature-grid" aria-label="How ClosetMuse helps">
    <article class="feature-card card"><div class="feature-icon" aria-hidden="true">🧺</div><h3>Your wardrobe, organized</h3><p>Keep item photos and details on your device, with simple filters and laundry tracking.</p></article>
    <article class="feature-card card"><div class="feature-icon" aria-hidden="true">☀️</div><h3>Made for today's weather</h3><p>Pair your plans with live conditions so your outfit feels right outside and in.</p></article>
    <article class="feature-card card"><div class="feature-icon" aria-hidden="true">✧</div><h3>Outfits that feel like you</h3><p>Get complete looks with accessories, thoughtful notes and your own style preferences.</p></article>
  </section></main>`;
}

// Render upload controls, closet filters and the item grid.
function closetContent() {
  return `<main id="main-content" class="container page-main"><section id="closet-page">
    <div class="page-header section-heading"><div><span class="eyebrow">Your personal wardrobe</span><h1>My closet</h1>
    <p>Photograph your pieces once. Outfit ideas will always use clothes you own.</p></div><span id="closet-count" class="badge badge--success">Loading…</span></div>
    <div class="card panel stack">
      <div class="upload-zone" id="upload-zone"><div><div class="empty-emoji" aria-hidden="true">📸</div>
        <strong>Drop photos here or choose from your device</strong><p>Images are resized on this device before they are saved.</p>
        <label class="button button--small" for="item-upload">Choose photos</label>
        <input class="sr-only" id="item-upload" type="file" accept="image/*" multiple aria-label="Choose clothing photos"></div></div>
      <label class="check-row"><input id="tag-consent" type="checkbox"><span><strong>Allow optional AI tag suggestions.</strong> If checked, each photo is sent to your local ${escapeHTML(APP_NAME)} tagging server for suggested tags. Otherwise, you can enter all details yourself.</span></label>
      <div id="upload-progress" class="progress hidden" role="progressbar" aria-label="Upload progress"><span></span></div>
    </div>
    <section class="card panel spaced-section"><div class="toolbar">
      <div class="field"><label for="filter-search">Search</label><input id="filter-search" data-filter type="search" placeholder="Try “blue shirt”"></div>
      ${filterSelect("filter-category", "Category", CATEGORIES)}
      ${filterSelect("filter-color", "Colour", COLORS)}
      ${filterSelect("filter-season", "Season", SEASONS)}
      ${filterSelect("filter-occasion", "Occasion", OCCASIONS, true)}
      <div class="field"><label for="filter-sort">Sort</label><select id="filter-sort"><option value="recent">Recently added</option><option value="name">Name</option></select></div>
    </div><div id="closet-grid" class="item-grid" aria-live="polite"></div></section>
  </section></main>`;
}

// Render the saved outfits and a seven-day view of worn looks.
function favoritesContent() {
  return `<main id="main-content" class="container page-main"><section class="page-header"><span class="eyebrow">Your repeat favourites</span><h1>Saved outfits</h1>
    <p>Keep the combinations you love close by, and see what you have worn this week.</p></section>
    <section><div class="section-heading"><h2>Favorites</h2></div><div id="favorite-grid" class="outfit-grid"></div></section>
    <section class="planner-section"><div class="section-heading"><div><h2>Your week</h2><p>Outfits you marked as worn appear here.</p></div></div>
      <div id="weekly-planner" class="planner-grid" aria-label="Weekly outfit planner"></div></section>
  </main>`;
}

// Render editable style preferences and privacy controls.
function settingsContent() {
  return `<main id="main-content" class="container page-main"><section class="page-header"><span class="eyebrow">Your style, your rules</span><h1>Style & settings</h1>
    <p>Your preferences are saved in this browser. You can update or remove them any time.</p></section>
    <form id="preferences-form" class="settings-grid">
      <section class="card panel stack"><h2>Colours & vibes</h2>${choiceGroup("Favorite colours", "favoriteColors", COLORS)}
        ${choiceGroup("Colours to avoid", "avoidColors", COLORS)}${choiceGroup("Style vibes", "styles", STYLES)}</section>
      <section class="card panel stack"><h2>Comfort & details</h2>${choiceGroup("Comfort preferences", "comfort", COMFORT_OPTIONS)}
        <div class="field"><label for="metal-tone">Favorite metal tone</label><select name="metalTone" id="metal-tone">${METALS.map((metal) => `<option>${escapeHTML(metal)}</option>`).join("")}</select></div>
        <div class="field"><label for="temperature-unit">Temperature units</label><select name="temperatureUnit" id="temperature-unit"><option value="C">Celsius</option><option value="F">Fahrenheit</option></select></div>
        <div class="field"><label for="theme">Theme</label><select name="theme" id="theme"><option value="light">Warm pastel</option><option value="dark">Warm dark</option></select></div>
        <button class="button" type="submit">Save my style</button></section>
    </form>
    <section class="card panel stack spaced-section"><h2>Your data stays yours</h2>
      <p>Closet photos and items are stored in this browser. Export a copy or permanently remove local app data.</p>
      <div class="row wrap"><button class="button button--secondary" id="export-data" type="button">Export my closet</button>
        <button class="button button--danger" id="delete-data" type="button">Delete all my data</button></div>
    </section></main>`;
}

// Add shared home page counts and a short four-step preferences quiz.
async function initHome() {
  document.querySelector("#start-onboarding").addEventListener("click", runOnboarding);
  const card = document.querySelector("#onboarding-card");
  if (getPreferences().onboardingComplete) card.classList.add("hidden");
  try {
    const items = await getItems();
    const favorites = await getOutfits();
    document.querySelector(".feature-grid").insertAdjacentHTML("beforebegin", `<section class="container stats-grid">
      <article class="stat-card card"><span class="stat-value">${items.length}</span><span class="muted">pieces in your closet</span></article>
      <article class="stat-card card"><span class="stat-value">${favorites.length}</span><span class="muted">saved outfits</span></article>
      <article class="stat-card card"><span class="stat-value">Your style</span><span class="muted">your clothes, your call</span></article>
    </section>`);
  } catch (error) { toast(error.message, "error"); }
}

// Collect the requested four-part style profile and save it locally.
async function runOnboarding() {
  const collected = {};
  const questions = [
    { title: "Colours you love", key: "favoriteColors", options: COLORS, text: "Pick the colours you reach for most." },
    { title: "Colours to avoid", key: "avoidColors", options: COLORS, text: "Choose any colours you'd rather not see." },
    { title: "Your style vibes", key: "styles", options: STYLES, text: "Pick every style that feels like you." },
    { title: "Comfort & finishing touches", key: "comfort", options: COMFORT_OPTIONS, text: "Pick comfort needs, then choose a metal tone." }
  ];
  for (let index = 0; index < questions.length; index += 1) {
    const question = questions[index];
    const field = `<p>${escapeHTML(question.text)}</p><div class="pill-list">${question.options.map((option) => `<label class="choice"><input type="checkbox" name="answer" value="${escapeHTML(option)}"><span>${escapeHTML(option)}</span></label>`).join("")}</div>
      ${index === 3 ? `<div class="field quiz-metal"><label for="quiz-metal">Favorite metal tone</label><select name="metalTone" id="quiz-metal">${METALS.map((metal) => `<option>${escapeHTML(metal)}</option>`).join("")}</select></div>` : ""}`;
    const answer = await showModal(`Your style · ${index + 1} of 4 — ${question.title}`, field, index === 3 ? "Finish" : "Next");
    if (!answer) return;
    collected[question.key] = Array.isArray(answer.answer) ? answer.answer : answer.answer ? [answer.answer] : [];
    if (index === 3) collected.metalTone = answer.metalTone || "none";
  }
  savePreferences({ ...collected, onboardingComplete: true });
  document.querySelector("#onboarding-card").classList.add("hidden");
  toast("Your style profile is ready.");
}

// Load favorites and fill in each day with wear events from local history.
async function initFavorites() {
  const grid = document.querySelector("#favorite-grid");
  const planner = document.querySelector("#weekly-planner");
  renderSkeletons(grid);
  renderSkeletons(planner, 7);
  const [favorites, history] = await Promise.all([getOutfits(), getWearHistory()]);
  releaseCollageImages();
  grid.innerHTML = favorites.length ? favorites.map((outfit) => `<article class="outfit-card card" data-favorite-id="${escapeHTML(outfit.id)}">
    ${renderCollage(outfit.items, "Saved outfit collage")}
    <div class="outfit-body"><h2>Favorite look</h2><div class="outfit-items">${outfit.items.map((item) => `<div class="outfit-item">${escapeHTML(item.name)}</div>`).join("")}</div>
    <p>Saved ${new Date(outfit.savedAt || outfit.createdAt).toLocaleDateString()}${lastWornDate(history, outfit.id) ? ` · Last worn ${lastWornDate(history, outfit.id)}` : ""}</p>
    <div class="outfit-actions"><button class="button button--small" data-reuse type="button">Wear this again</button><button class="button button--small button--danger" data-remove type="button">Remove</button></div>
    </div></article>`).join("") : `<div class="empty-state card grid-wide"><div><div class="empty-emoji">♡</div><h2>No saved outfits yet</h2><p>Save a look you love from Outfit ideas.</p><a class="button" href="outfits.html">Find an outfit</a></div></div>`;
  grid.addEventListener("click", async (event) => {
    const card = event.target.closest("[data-favorite-id]");
    if (!card) return;
    const favorite = favorites.find((item) => item.id === card.dataset.favoriteId);
    if (event.target.closest("[data-remove]")) {
      await deleteOutfit(favorite.id); card.remove(); toast("Favorite removed.");
    }
    if (event.target.closest("[data-reuse]")) {
      sessionStorage.setItem("closetmuse-reuse", JSON.stringify(favorite));
      window.location.href = "outfits.html";
    }
  });
  const today = new Date();
  const start = new Date(today);
  start.setDate(today.getDate() - ((today.getDay() + 6) % 7));
  planner.innerHTML = Array.from({ length: 7 }, (_, index) => {
    const date = new Date(start); date.setDate(start.getDate() + index);
    const event = history.find((entry) => new Date(entry.wornAt).toDateString() === date.toDateString());
    return `<article class="planner-day"><strong>${date.toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" })}</strong>
      ${event ? `<span class="badge badge--success">Worn</span><p>${event.items.map((item) => escapeHTML(item.name)).join(", ")}</p>` : '<span class="muted">Nothing planned</span>'}</article>`;
  }).join("");
}

// Set up the preferences form and user-controlled data export and deletion.
function initSettings() {
  const preferences = getPreferences();
  const form = document.querySelector("#preferences-form");
  form.querySelectorAll('input[type="checkbox"]').forEach((input) => {
    input.checked = (preferences[input.name] || []).includes(input.value);
  });
  form.elements.metalTone.value = preferences.metalTone;
  form.elements.temperatureUnit.value = preferences.temperatureUnit;
  form.elements.theme.value = preferences.theme;
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const values = {};
    ["favoriteColors", "avoidColors", "styles", "comfort"].forEach((name) => {
      values[name] = [...form.querySelectorAll(`input[name="${name}"]:checked`)].map((input) => input.value);
    });
    savePreferences({ ...values, metalTone: form.elements.metalTone.value, temperatureUnit: form.elements.temperatureUnit.value, theme: form.elements.theme.value });
    toast("Your preferences have been saved.");
  });
  document.querySelector("#export-data").addEventListener("click", exportCloset);
  document.querySelector("#delete-data").addEventListener("click", async () => {
    if (!window.confirm("Delete your ClosetMuse account and all stored data? This cannot be undone.")) return;
    try {
      if (isSignedIn()) {
        const password = window.prompt("Enter your account password to confirm deletion.");
        if (!password) return;
        await apiFetch("/account", { method: "DELETE", body: JSON.stringify({ password }) });
        localStorage.removeItem("closetmuse-access-token");
        localStorage.removeItem("closetmuse-refresh-token");
        localStorage.removeItem("closetmuse-user");
        clearPreferences();
        toast("Your account and data have been deleted.");
        window.location.href = "../index.html";
        return;
      }
      await clearAllData(); clearPreferences(); toast("All ClosetMuse data has been deleted.");
      window.location.href = "../index.html";
    } catch (error) { toast(error.message || "Could not delete the data.", "error"); }
  });
}

// Export closet tags and compressed image data as a downloadable JSON file.
async function exportCloset() {
  try {
    if (isSignedIn()) {
      const response = await apiFetch("/account/export");
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "closetmuse-account.zip";
      link.click();
      URL.revokeObjectURL(url);
      toast("Your account export is ready.");
      return;
    }
    const items = await getItems();
    const records = await Promise.all(items.map(async (item) => ({
      ...item, image: item.image ? await blobToDataUrl(item.image) : null
    })));
    const url = URL.createObjectURL(new Blob([JSON.stringify({ exportedAt: new Date().toISOString(), items: records }, null, 2)], { type: "application/json" }));
    const link = document.createElement("a");
    link.href = url; link.download = "closetmuse-export.json"; link.click();
    URL.revokeObjectURL(url);
    toast("Your closet export is ready.");
  } catch (error) { toast(error.message || "Could not export your closet.", "error"); }
}

// Convert a stored image blob to a data URL for a portable export.
function blobToDataUrl(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(new Error("Could not read an image for export."));
    reader.readAsDataURL(blob);
  });
}

// Add sample closet records if the user confirms the sample action.
async function loadSamples() {
  try {
    const response = await fetch(fetchPath("data/sampleItems.json"));
    if (!response.ok) throw new Error("Sample wardrobe data could not be loaded.");
    const samples = await response.json();
    const currentIds = new Set((await getItems()).map((item) => item.id));
    for (const item of samples) if (!currentIds.has(item.id)) await addItem({ ...item, createdAt: new Date().toISOString(), needsReview: false });
    toast("Your sample closet is ready to explore.");
  } catch (error) { toast(error.message || "Could not load sample items.", "error"); }
}

// Load same-origin JSON whether the current document is home or inside /pages.
// Resolve project-root resource paths from either the home page or a nested page.
function fetchPath(path) {
  return page === "home" ? path : `../${path}`;
}

// Render an optional filter select with editable labels and values.
function filterSelect(id, label, options, occasion = false) {
  const occasionRanges = { "casual day": [1, 3], "college/office": [2, 4], "formal meeting": [4, 5], date: [2, 4], "party/night out": [3, 5], "wedding/festive": [4, 5], "gym/sports": [1, 2], travel: [1, 3], "religious/cultural event": [2, 5] };
  return `<div class="field"><label for="${id}">${label}</label><select id="${id}" data-filter><option value="">All</option>${options.map((value) => `<option value="${occasion ? escapeHTML(JSON.stringify(occasionRanges[value] || [1, 5])) : escapeHTML(value)}">${escapeHTML(value)}</option>`).join("")}</select></div>`;
}

// Render reusable multi-select checkboxes for settings and onboarding.
function choiceGroup(label, name, options) {
  return `<fieldset class="field choice-fieldset"><legend class="field-label">${escapeHTML(label)}</legend>
    <div class="pill-list">${options.map((option) => `<label class="choice"><input type="checkbox" name="${name}" value="${escapeHTML(option)}"><span>${escapeHTML(option)}</span></label>`).join("")}</div></fieldset>`;
}

// Make a contextual section heading for each file-backed page.
function pageTitle(key) {
  return ({ closet: "My closet", outfits: "Outfit ideas", favorites: "Saved outfits", settings: "Your style" })[key] || APP_NAME;
}

// Find the most recent wear date for a favorite in the local history.
function lastWornDate(history, outfitId) {
  const lastWorn = history
    .filter((event) => event.outfitId === outfitId)
    .sort((first, second) => new Date(second.wornAt) - new Date(first.wornAt))[0];
  return lastWorn ? new Date(lastWorn.wornAt).toLocaleDateString() : "";
}

// Build a predictable icon for clothes that do not have a photograph.
function categoryEmoji(category) {
  return ({ top: "👕", bottom: "👖", dress: "👗", "ethnic wear": "🧣", outerwear: "🧥", shoes: "👟", bag: "👜", jewellery: "💍" })[category] || "🧺";
}

// Make unique identifiers for local outfit and wear-history records.
function createId() {
  return globalThis.crypto?.randomUUID?.() || `record-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

// Load initial page content and expose any fatal setup errors in the interface.
start().catch((error) => {
  document.querySelector("#app").innerHTML = `<main class="container page-main"><div class="card panel"><h1>We couldn't start ClosetMuse</h1><p>${escapeHTML(error.message)}</p><p>Please open the folder through VS Code Live Server so local JSON and ES modules can load.</p></div></main>`;
});
