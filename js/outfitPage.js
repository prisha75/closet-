// Outfit-page controls combine live weather, editable rules and the user's closet.
import { FALLBACK_WEATHER, OCCASIONS } from "./config.js";
import { generateOutfits } from "./outfitEngine.js";
import { addOutfit, addWearEvent, getItems, getWearHistory } from "./storage.js";
import { getPreferences, savePreferences } from "./preferences.js";
import { formatTemperature, getWeatherForCity, getWeatherForCurrentLocation } from "./weather.js";
import { escapeHTML, releaseCollageImages, renderCollage, toast } from "./ui.js";
import { apiFetch, isSignedIn } from "./api.js";

// Render the weather, occasion and time-of-day controls for outfit planning.
export function outfitsContent() {
  return `<main id="main-content" class="container page-main"><section class="page-header">
    <span class="eyebrow">A look from what you own</span><h1>Outfit ideas</h1>
    <p>Tell us what your day looks like. We’ll mix your closet with the weather and your style.</p></section>
    <section class="card panel stack" aria-label="Outfit preferences">
      <div class="toolbar"><div class="field"><label for="occasion">What's the occasion?</label><select id="occasion">${OCCASIONS.map((o) => `<option>${escapeHTML(o)}</option>`).join("")}<option value="custom">Something else</option></select></div>
        <div class="field"><label for="custom-occasion">Custom occasion</label><input id="custom-occasion" type="text" placeholder="e.g. gallery opening"></div>
        <div class="field"><label for="day-time">Time of day</label><select id="day-time"><option>Morning</option><option>Afternoon</option><option>Evening</option></select></div>
        <div class="field"><label for="outside-time">Time outside</label><select id="outside-time"><option>mostly indoors</option><option>outside for a little while</option><option>outside most of the day</option></select></div>
      </div>
      <div class="weather-card card"><div><span class="eyebrow">Today's weather</span><div id="weather-summary"><strong>Checking your location…</strong></div></div>
        <div class="row wrap"><label class="field"><span class="field-label">City override</span><input id="city-search" type="search" placeholder="Enter city"></label>
        <button class="button button--small button--secondary" id="search-weather" type="button">Search city</button>
        <button class="button button--small button--secondary" id="refresh-weather" type="button">Use my location</button>
        <button class="button button--small button--secondary" id="toggle-unit" type="button" aria-label="Toggle temperature unit">°F</button></div>
      </div>
      <div class="row wrap"><button class="button" id="generate-outfits" type="button">Generate my outfits</button>
        <button class="button button--secondary" id="regenerate-outfits" type="button">Regenerate</button>
        <span id="occasion-note" class="muted"></span></div>
    </section>
    <div id="outfit-message" aria-live="polite" class="outfit-message"></div>
    <section id="outfit-grid" class="outfit-grid outfit-results" aria-live="polite"></section>
  </main>`;
}

// Load closet data and rules, then connect weather and outfit actions.
export async function initOutfits() {
  const rules = await fetch("../data/rules.json").then((response) => {
    if (!response.ok) throw new Error("Outfit rules could not be loaded.");
    return response.json();
  });
  const items = await getItems();
  const history = await getWearHistory();
  let weather = null;
  let currentOutfits = [];
  const message = document.querySelector("#outfit-message");
  const grid = document.querySelector("#outfit-grid");
  const unitButton = document.querySelector("#toggle-unit");
  unitButton.textContent = getPreferences().temperatureUnit === "C" ? "°F" : "°C";
  const showWeather = (report) => {
    weather = report;
    const unit = getPreferences().temperatureUnit;
    document.querySelector("#weather-summary").innerHTML = `<div><span class="weather-temp">${formatTemperature(report.temperature, unit)}</span> <strong>${escapeHTML(report.condition)}</strong></div>
      <div class="weather-details"><span>Feels ${formatTemperature(report.feelsLike, unit)}</span><span>Wind ${Math.round(report.wind)} km/h</span>
      <span>Humidity ${report.humidity}%</span><span>Rain ${report.rainChance}%</span><span>UV ${report.uvIndex ?? "—"}</span><span>${escapeHTML(report.profile)}</span></div>
      <small>${escapeHTML(report.place)}</small>`;
  };
  const getLocationWeather = async () => {
    document.querySelector("#weather-summary").innerHTML = "<strong>Checking your location…</strong>";
    try { showWeather(await getWeatherForCurrentLocation()); }
    catch (error) {
      document.querySelector("#weather-summary").innerHTML = `<strong>${escapeHTML(error.message)}</strong>`;
      toast(error.message, "error");
    }
  };
  document.querySelector("#refresh-weather").addEventListener("click", getLocationWeather);
  document.querySelector("#search-weather").addEventListener("click", async () => {
    const city = document.querySelector("#city-search").value.trim();
    if (!city) { toast("Enter a city name first.", "error"); return; }
    try { showWeather(await getWeatherForCity(city)); }
    catch (error) { toast(error.message, "error"); }
  });
  document.querySelector("#toggle-unit").addEventListener("click", () => {
    const unit = getPreferences().temperatureUnit === "C" ? "F" : "C";
    savePreferences({ temperatureUnit: unit });
    document.querySelector("#toggle-unit").textContent = unit === "C" ? "°F" : "°C";
    if (weather) showWeather(weather);
  });
  const makeLooks = async () => {
    if (!items.length) {
      message.innerHTML = `<div class="empty-state card"><div><h2>Your closet needs a few pieces first</h2><p>Add items or load the sample closet to get outfit ideas.</p><a class="button" href="closet.html">Open my closet</a></div></div>`;
      return;
    }
    if (!weather) {
      weather = { ...FALLBACK_WEATHER };
      message.innerHTML = `<p class="badge badge--warning">Using a mild-weather fallback because live weather is unavailable.</p>`;
    } else message.innerHTML = "";
    const selected = document.querySelector("#occasion").value;
    const customText = document.querySelector("#custom-occasion").value.trim();
    const occasion = selected === "custom" ? (customText || "custom") : selected;
    const ruleKey = rules.occasions[occasion] ? occasion : "custom";
    document.querySelector("#occasion-note").textContent = rules.occasions[ruleKey].notes;
    const dayTime = document.querySelector("#day-time").value.toLowerCase();
    const outsideTime = document.querySelector("#outside-time").value.toLowerCase();
    if (isSignedIn()) {
      try {
        const result = await apiFetch("/outfits/generate", {
          method: "POST",
          body: JSON.stringify({
            weather: {
              temp_c: weather.temperature,
              feels_like_c: weather.feelsLike,
              condition: weather.condition,
              rain_chance_pct: weather.rainChance,
              wind_kmh: weather.wind,
              uv_index: weather.uvIndex ?? 0,
              humidity_pct: weather.humidity,
            },
            occasion,
            time_of_day: dayTime,
            count: 3,
          }),
        });
        currentOutfits = result.outfits.map((outfit) => {
          const slotValues = Object.values(outfit.slots);
          const itemsInOutfit = slotValues.flatMap((value) => Array.isArray(value) ? value : value ? [value] : [])
            .map(mapApiItem);
          return {
            id: outfit.temp_id,
            items: itemsInOutfit,
            score: outfit.score,
            breakdown: outfit.breakdown,
            explanation: `${outfit.explanation} Planned for ${dayTime}, ${outsideTime}.`,
            notes: outfit.notes,
          };
        });
      } catch (error) {
        message.innerHTML = `<div class="empty-state card"><h2>Could not generate outfits</h2><p>${escapeHTML(error.message)}</p></div>`;
        toast(error.message, "error");
        currentOutfits = [];
      }
    } else {
      currentOutfits = generateOutfits(items, weather, occasion, rules, history).map((outfit) => ({
        ...outfit, explanation: `${outfit.explanation} Planned for ${dayTime}, ${outsideTime}.`
      }));
    }
    const reused = sessionStorage.getItem("closetmuse-reuse");
    if (reused) {
      try {
        const saved = JSON.parse(reused);
        currentOutfits.unshift({ ...saved, id: createId(), favoriteId: saved.id, explanation: "A favorite you saved earlier, ready to wear again." });
        sessionStorage.removeItem("closetmuse-reuse");
      } catch (error) { console.error("Could not restore a saved outfit.", error); }
    }
    renderOutfits(grid, currentOutfits);
    if (!currentOutfits.length) message.innerHTML = `<div class="empty-state card"><div><h2>We need a few more outfit pieces</h2><p>Add a top with a bottom or a dress to get started.</p></div></div>`;
  };
  document.querySelector("#generate-outfits").addEventListener("click", makeLooks);
  document.querySelector("#regenerate-outfits").addEventListener("click", makeLooks);
  grid.addEventListener("click", async (event) => {
    const card = event.target.closest("[data-outfit-id]");
    if (!card) return;
    const outfit = currentOutfits.find((entry) => entry.id === card.dataset.outfitId);
    try {
      if (event.target.closest("[data-save]")) {
        await addOutfit({ ...outfit, savedAt: new Date().toISOString() });
        toast("Outfit saved to your favorites.");
      } else if (event.target.closest("[data-wore]")) {
        await addWearEvent({ id: createId(), outfitId: outfit.favoriteId || outfit.id, itemIds: outfit.items.map((item) => item.id), items: outfit.items, wornAt: new Date().toISOString() });
        toast("Added to your weekly planner.");
      } else if (event.target.closest("[data-swap]")) {
        let changed = outfit;
        if (isSignedIn()) {
          const original = [...outfit.items].reverse()[0];
          const slot = original.category === "top" || original.category === "bottom" || original.category === "dress"
            ? "base" : original.category === "outerwear" ? "layer"
              : original.category === "shoes" ? "shoes" : original.category === "bag" ? "bag"
                : original.category === "jewellery" ? "jewellery" : "extras";
          const result = await apiFetch("/outfits/swap", {
            method: "POST",
            body: JSON.stringify({
              item_ids: outfit.items.map((item) => Number(item.id)),
              slot,
              occasion: document.querySelector("#occasion").value,
              weather: {
                temp_c: weather.temperature,
                feels_like_c: weather.feelsLike,
                condition: weather.condition,
                rain_chance_pct: weather.rainChance,
                wind_kmh: weather.wind,
                uv_index: weather.uvIndex ?? 0,
                humidity_pct: weather.humidity,
              },
            }),
          });
          const replacement = mapApiItem(result.item);
          changed = {
            ...outfit,
            items: outfit.items.map((item) => item.category === original.category ? replacement : item),
          };
        } else {
          changed = swapOutfitItem(outfit, items);
        }
        currentOutfits = currentOutfits.map((entry) => entry.id === outfit.id ? changed : entry);
        renderOutfits(grid, currentOutfits);
        toast(changed === outfit ? "No alternate item of that type is available yet." : "One item swapped.");
      }
    } catch (error) { toast(error.message || "That action could not be saved.", "error"); }
  });
  const savedCity = getPreferences().city;
  if (savedCity) {
    document.querySelector("#city-search").value = savedCity;
    try { showWeather(await getWeatherForCity(savedCity)); }
    catch (error) { document.querySelector("#weather-summary").innerHTML = `<strong>${escapeHTML(error.message)}</strong>`; }
  } else await getLocationWeather();
}

// Render outfit cards with a score, explanation, accessory list and actions.
function renderOutfits(grid, outfits) {
  releaseCollageImages();
  grid.innerHTML = outfits.map((outfit, index) => `<article class="outfit-card card" data-outfit-id="${escapeHTML(outfit.id)}">
    ${renderCollage(outfit.items, `Outfit ${index + 1} preview`)}
    <div class="outfit-body"><div class="row outfit-card-heading"><h2>Look ${index + 1}</h2><span class="score">${outfit.score ?? "Saved"}${outfit.score !== undefined ? "%" : ""}</span></div>
      <div class="outfit-items">${outfit.items.map((item) => `<div class="outfit-item"><span aria-hidden="true">${categoryEmoji(item.category)}</span><span><strong>${escapeHTML(item.name)}</strong> · ${escapeHTML(item.category)}</span></div>`).join("")}</div>
      <p class="outfit-explanation">${escapeHTML(outfit.explanation)}</p>${(outfit.notes || []).map((note) => `<p class="badge badge--warning">${escapeHTML(note)}</p>`).join("")}
      <div class="outfit-actions"><button class="button button--small" data-save type="button">♡ Save</button>
      <button class="button button--small button--secondary" data-swap type="button">↻ Swap one</button>
      <button class="button button--small button--soft" data-wore type="button">✓ I wore this</button></div>
    </div></article>`).join("");
}

// Replace the first outfit piece with an unused piece from the same category.
function swapOutfitItem(outfit, items) {
  const available = items.filter((item) => !item.laundry);
  for (let index = outfit.items.length - 1; index >= 0; index -= 1) {
    const original = outfit.items[index];
    const replacement = available.find((item) => item.category === original.category
      && item.id !== original.id && !outfit.items.some((current) => current.id === item.id));
    if (replacement) {
      return { ...outfit, items: outfit.items.map((item, itemIndex) => itemIndex === index ? replacement : item) };
    }
  }
  return outfit;
}

// Convert signed-in API item fields to the existing outfit-card shape.
function mapApiItem(item) {
  return {
    id: String(item.id),
    name: item.notes || item.sub_type || "Clothing item",
    category: item.category,
    subType: item.sub_type,
    color: item.main_colour,
    secondaryColor: item.secondary_colour || "",
    pattern: item.pattern,
    formality: item.formality,
    season: item.season,
    warmth: item.warmth,
    waterproof: item.waterproof,
    metalTone: item.metal_tone || "none",
    laundry: item.in_laundry,
    notes: item.notes || "",
    thumbUrl: item.thumb_url,
  };
}

// Choose a small visual symbol for each clothing category in text-first outfit cards.
function categoryEmoji(category) {
  return ({ top: "👕", bottom: "👖", dress: "👗", "ethnic wear": "🧣", outerwear: "🧥", shoes: "👟", bag: "👜", jewellery: "💍" })[category] || "🧺";
}

// Make a unique identifier for a reused favorite or wear-history record.
function createId() {
  return globalThis.crypto?.randomUUID?.() || `record-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}
