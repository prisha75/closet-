// Accessory selection uses the same closet items as the base outfit.
import { getPreferences } from "./preferences.js";

// Return the best-fitting accessory candidates for a base look and context.
export function matchAccessories(items, baseItems, occasion, weather, rules, recentlyWorn = new Set()) {
  const preferences = getPreferences();
  const occupied = new Set(baseItems.map((item) => item.id));
  const candidates = items.filter((item) => !occupied.has(item.id) && !item.laundry);
  const jewelry = preferUnworn(candidates.filter((item) => item.category === "jewellery"), recentlyWorn)
    .sort((a, b) => metalScore(b, preferences.metalTone) - metalScore(a, preferences.metalTone));
  const bags = preferUnworn(candidates.filter((item) => item.category === "bag"), recentlyWorn);
  const shoes = preferUnworn(candidates.filter((item) => item.category === "shoes"), recentlyWorn);
  const extras = preferUnworn(candidates.filter((item) => item.category === "scarf/belt/other accessory"), recentlyWorn);
  const busyBase = baseItems.some((item) => rules.colors.boldPatterns.includes(item.pattern));
  const isSimple = (item) => rules.accessories.simpleJewelleryTypes.some((type) =>
    `${item.subType} ${item.name}`.toLowerCase().includes(type.toLowerCase()));
  const isStatement = (item) => rules.accessories.statementJewelleryKeywords.some((word) =>
    `${item.subType} ${item.name}`.toLowerCase().includes(word));
  const simpleJewelry = jewelry.filter(isSimple);
  const statementJewelry = jewelry.find(isStatement);
  const suggestedJewelry = busyBase ? simpleJewelry.slice(0, 1) : statementJewelry ? [statementJewelry] : jewelry.slice(0, 1);
  const preferredBag = occasion === "formal meeting" || occasion === "wedding/festive"
    ? rules.accessories.formalBagTypes : rules.accessories.casualBagTypes;
  const selectedBag = bags.find((item) => preferredBag.includes(item.subType)) || bags[0];
  const rainExpected = weather.rainy || weather.rainChance >= rules.weather.rainChanceThreshold;
  const closedShoe = rainExpected || weather.temperature < rules.weather.coldBelowCelsius;
  const sportyOccasion = occasion === "gym/sports" || occasion === "travel";
  const selectedShoe = shoes.find((item) => closedShoe && rules.accessories.closedShoeTypes.includes(item.subType))
    || shoes.find((item) => sportyOccasion && rules.accessories.sportyShoeTypes.includes(item.subType)) || shoes[0];
  const selectedExtras = extras.filter((item) => (weather.uvIndex >= rules.weather.highUvThreshold && /hat|scarf|sunglasses/i.test(item.subType || item.name))
    || (weather.rainy && /rain|waterproof/i.test(item.notes || ""))).slice(0, 1);
  return [...(selectedShoe ? [selectedShoe] : []), ...(selectedBag ? [selectedBag] : []), ...suggestedJewelry, ...selectedExtras];
}

// Prefer accessories not worn recently if that category has an alternative.
function preferUnworn(items, recentlyWorn) {
  const unworn = items.filter((item) => !recentlyWorn.has(item.id));
  return unworn.length ? unworn : items;
}

// Score how well an item's metal matches the saved preference.
function metalScore(item, preferredMetal) {
  if (!preferredMetal || preferredMetal === "none") return 0;
  return item.metalTone === preferredMetal ? 2 : item.metalTone === "none" ? 1 : 0;
}

// Suggest useful extras for weather needs not covered by the user's closet.
export function missingWeatherNotes(items, weather, rules) {
  const notes = [];
  const rainExpected = weather.rainy || weather.rainChance >= rules.weather.rainChanceThreshold;
  if (rainExpected && !items.some((item) => item.category === "outerwear" && /rain|waterproof/i.test(`${item.subType} ${item.notes}`))) {
    notes.push("A raincoat would help today.");
  }
  if (weather.uvIndex >= rules.weather.highUvThreshold && !items.some((item) => /hat|sunglasses|scarf/i.test(`${item.subType} ${item.name}`))) {
    notes.push("Sunglasses, a hat or a scarf could add sun protection.");
  }
  if (weather.wind >= rules.weather.strongWindKmh && !items.some((item) => /jacket|coat|secure/i.test(`${item.subType} ${item.notes}`))) {
    notes.push("It's windy; a secure outer layer can help keep loose pieces in place.");
  }
  if (weather.temperature < rules.weather.coldBelowCelsius && !items.some((item) => item.category === "outerwear")) {
    notes.push("A warm outer layer would make this more comfortable.");
  }
  return notes;
}
