// Open-Meteo provides weather and geocoding without an API key.
import { GEOCODING_URL, RAIN_WEATHER_CODES, TEMPERATURE_BANDS, WEATHER_CODES, WEATHER_TIMEOUT_MS, WEATHER_URL } from "./config.js";
import { getPreferences, savePreferences } from "./preferences.js";

// Fetch JSON with a timeout and a clear error for offline or unavailable responses.
async function fetchJSON(url) {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), WEATHER_TIMEOUT_MS);
  try {
    const response = await fetch(url, { signal: controller.signal });
    if (!response.ok) throw new Error(`Weather service returned ${response.status}.`);
    return await response.json();
  } catch (error) {
    if (error.name === "AbortError") throw new Error("Weather lookup took too long. Try again or enter a city.");
    throw new Error("Weather is unavailable. Check your connection or enter a city.");
  } finally {
    window.clearTimeout(timeout);
  }
}

// Convert a city name into coordinates using Open-Meteo's public geocoder.
export async function findCity(city) {
  const url = new URL(GEOCODING_URL);
  url.search = new URLSearchParams({ name: city, count: "1", language: "en", format: "json" });
  const result = await fetchJSON(url);
  if (!result.results?.length) throw new Error(`No city found for "${city}".`);
  const match = result.results[0];
  return { latitude: match.latitude, longitude: match.longitude, name: [match.name, match.country].filter(Boolean).join(", ") };
}

// Load the current conditions and today's rain chance at a location.
export async function getWeather(latitude, longitude, placeName = "Your location") {
  const url = new URL(WEATHER_URL);
  url.search = new URLSearchParams({
    latitude: String(latitude), longitude: String(longitude),
    current: "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m",
    daily: "precipitation_probability_max,uv_index_max", timezone: "auto", forecast_days: "1"
  });
  const result = await fetchJSON(url);
  const current = result.current;
  const temperature = current.temperature_2m;
  const profile = TEMPERATURE_BANDS.find((band) => temperature <= band.max)?.profile || "breathable fabrics";
  const rainy = RAIN_WEATHER_CODES.includes(current.weather_code);
  return {
    place: placeName, temperature, feelsLike: current.apparent_temperature,
    humidity: current.relative_humidity_2m, wind: current.wind_speed_10m,
    condition: WEATHER_CODES[current.weather_code] || "Variable conditions",
    rainChance: result.daily?.precipitation_probability_max?.[0] ?? 0,
    uvIndex: result.daily?.uv_index_max?.[0] ?? null,
    profile, rainy, fetchedAt: Date.now()
  };
}

// Ask for browser location only after the user initiates weather lookup.
export function getCurrentCoordinates() {
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation) {
      reject(new Error("Location is not supported here. Enter a city instead."));
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (position) => resolve({
        latitude: position.coords.latitude, longitude: position.coords.longitude, name: "Your location"
      }),
      () => reject(new Error("Location permission was not available. Enter a city instead.")),
      { enableHighAccuracy: false, timeout: WEATHER_TIMEOUT_MS, maximumAge: 600000 }
    );
  });
}

// Format a temperature value using the user's saved unit selection.
export function formatTemperature(celsius, unit = getPreferences().temperatureUnit) {
  const value = unit === "F" ? (celsius * 9) / 5 + 32 : celsius;
  return `${Math.round(value)}°${unit}`;
}

// Fetch weather by city and remember the city override for later visits.
export async function getWeatherForCity(city) {
  const location = await findCity(city);
  savePreferences({ city: location.name });
  return getWeather(location.latitude, location.longitude, location.name);
}

// Fetch weather for the current browser location.
export async function getWeatherForCurrentLocation() {
  const location = await getCurrentCoordinates();
  return getWeather(location.latitude, location.longitude, location.name);
}
