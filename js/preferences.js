// Small, non-image preferences belong in localStorage; signed-in preferences use the backend too.
import { apiFetch, isSignedIn } from "./api.js";
const PREFERENCES_KEY = "closetmuse-preferences";
export const DEFAULT_PREFERENCES = {
  favoriteColors: [], avoidColors: [], styles: [], comfort: [], metalTone: "none",
  temperatureUnit: "C", theme: "light", city: "", onboardingComplete: false
};

// Read the user's profile and safely merge in new defaults as the app evolves.
export function getPreferences() {
  try {
    const saved = JSON.parse(localStorage.getItem(PREFERENCES_KEY) || "{}");
    return { ...DEFAULT_PREFERENCES, ...saved };
  } catch (error) {
    console.error("Could not read style preferences.", error);
    return { ...DEFAULT_PREFERENCES };
  }
}

// Save the user's profile and apply its theme preference to the current document.
export function savePreferences(preferences) {
  const updated = { ...getPreferences(), ...preferences };
  localStorage.setItem(PREFERENCES_KEY, JSON.stringify(updated));
  document.documentElement.dataset.theme = updated.theme;
  if (isSignedIn()) {
    const payload = {
      favourite_colours: updated.favoriteColors || [],
      avoid_colours: updated.avoidColors || [],
      styles: updated.styles || [],
      comfort: {
        loose_fits: (updated.comfort || []).includes("loose fits"),
        modest_coverage: (updated.comfort || []).includes("modest coverage"),
        no_heels: (updated.comfort || []).includes("no heels"),
        comfortable_shoes: (updated.comfort || []).includes("comfortable shoes"),
        light_layers: (updated.comfort || []).includes("light layers"),
      },
      metal_tone: updated.metalTone || "none",
      units: updated.temperatureUnit === "F" ? "imperial" : "metric",
      default_location: updated.defaultLocation || null,
    };
    apiFetch("/preferences", { method: "PUT", body: JSON.stringify(payload) })
      .catch((error) => console.error("Could not save account preferences.", error));
  }
  return updated;
}

// Load account preferences after sign-in and merge them into the frontend cache.
export async function loadBackendPreferences() {
  if (!isSignedIn()) return getPreferences();
  try {
    const result = await apiFetch("/preferences");
    const data = result.data;
    const comfort = data.comfort || {};
    const updated = {
      ...getPreferences(),
      favoriteColors: data.favourite_colours || [],
      avoidColors: data.avoid_colours || [],
      styles: data.styles || [],
      comfort: [
        comfort.loose_fits ? "loose fits" : null,
        comfort.modest_coverage ? "modest coverage" : null,
        comfort.no_heels ? "no heels" : null,
        comfort.comfortable_shoes ? "comfortable shoes" : null,
        comfort.light_layers ? "light layers" : null,
      ].filter(Boolean),
      metalTone: data.metal_tone || "none",
      temperatureUnit: data.units === "imperial" ? "F" : "C",
      defaultLocation: data.default_location || null,
    };
    localStorage.setItem(PREFERENCES_KEY, JSON.stringify(updated));
    return updated;
  } catch (error) {
    console.error("Could not load account preferences.", error);
    return getPreferences();
  }
}

// Remove only the small preference record after all personal data is deleted.
export function clearPreferences() {
  localStorage.removeItem(PREFERENCES_KEY);
}
