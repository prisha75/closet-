// EDIT HERE: names, API endpoints, categories and temperature bands used throughout the app.
export const APP_NAME = "ClosetMuse";
export const WEATHER_URL = "https://api.open-meteo.com/v1/forecast";
export const GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search";
export const TAGGING_URL = "http://127.0.0.1:3001/api/tag";
// EDIT HERE: change this only when the Python API is hosted somewhere else.
export const API_BASE_URL = "http://127.0.0.1:8000/api/v1";
export const IMAGE_MAX_WIDTH = 800;
export const IMAGE_JPEG_QUALITY = 0.8;
export const WEATHER_TIMEOUT_MS = 9000;
export const LOW_CONFIDENCE_THRESHOLD = 0.65;
export const OUTFIT_OPTION_COUNT = 3;
export const WEAR_HISTORY_DAYS = 3;
export const FALLBACK_WEATHER = {
  temperature: 20, feelsLike: 20, wind: 0, humidity: 50, uvIndex: 0,
  rainChance: 0, rainy: false, profile: "light layers",
  condition: "Weather unavailable", place: "Weather not available"
};
export const TEMPERATURE_BANDS = [
  { max: 9, profile: "heavy layers" },
  { max: 17, profile: "layers" },
  { max: 25, profile: "light layers" },
  { max: Infinity, profile: "breathable fabrics" }
];
export const CATEGORIES = [
  "top", "bottom", "dress", "ethnic wear", "outerwear", "shoes",
  "bag", "jewellery", "scarf/belt/other accessory"
];
export const SUB_TYPES = [
  "t-shirt", "shirt", "blouse", "sweater", "jeans", "trousers", "skirt",
  "dress", "kurta", "ethnic set", "jacket", "coat", "raincoat", "sneakers",
  "flats", "heels", "boots", "sandals", "tote", "handbag", "backpack",
  "earrings", "necklace", "bracelet", "ring", "scarf", "belt", "other"
];
export const COLORS = [
  "black", "white", "cream", "beige", "brown", "grey", "navy", "blue",
  "green", "sage", "red", "pink", "blush", "orange", "yellow", "purple", "multi"
];
export const PATTERNS = ["solid", "striped", "floral", "checked", "printed"];
export const SEASONS = ["summer", "monsoon", "winter", "all"];
export const STYLES = ["casual", "classy", "minimal", "streetwear", "ethnic/traditional", "sporty", "boho"];
export const COMFORT_OPTIONS = ["loose fits", "modest coverage", "no heels", "comfortable shoes", "light layers"];
export const FIT_OPTIONS = ["unknown", "loose", "regular", "fitted"];
export const COVERAGE_OPTIONS = ["unknown", "standard", "modest"];
export const METALS = ["gold", "silver", "rose gold", "none"];
export const RAIN_WEATHER_CODES = [51, 53, 55, 61, 63, 65, 80, 81, 82, 95, 96, 99];
export const OCCASIONS = [
  "casual day", "college/office", "formal meeting", "date", "party/night out",
  "wedding/festive", "gym/sports", "travel", "religious/cultural event"
];
export const WEATHER_CODES = {
  0: "Clear sky", 1: "Mostly clear", 2: "Partly cloudy", 3: "Overcast",
  45: "Foggy", 48: "Foggy", 51: "Light drizzle", 53: "Drizzle", 55: "Heavy drizzle",
  61: "Light rain", 63: "Rain", 65: "Heavy rain", 71: "Light snow", 73: "Snow",
  75: "Heavy snow", 80: "Rain showers", 81: "Showers", 82: "Heavy showers",
  95: "Thunderstorm", 96: "Thunderstorm", 99: "Thunderstorm"
};
export const NAV_ITEMS = [
  { label: "Home", href: "index.html", icon: "⌂", page: "home" },
  { label: "My closet", href: "pages/closet.html", icon: "▤", page: "closet" },
  { label: "Outfits", href: "pages/outfits.html", icon: "✧", page: "outfits" },
  { label: "Saved", href: "pages/favorites.html", icon: "♡", page: "favorites" },
  { label: "Style", href: "pages/settings.html", icon: "☼", page: "settings" }
];
