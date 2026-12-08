// Small, non-image preferences belong in localStorage rather than the wardrobe database.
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
  return updated;
}

// Remove only the small preference record after all personal data is deleted.
export function clearPreferences() {
  localStorage.removeItem(PREFERENCES_KEY);
}
