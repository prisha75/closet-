// Outfit suggestions are assembled from available closet items, then ranked by editable rules.
import { matchAccessories, missingWeatherNotes } from "./accessories.js";
import { OUTFIT_OPTION_COUNT, WEAR_HISTORY_DAYS } from "./config.js";
import { getPreferences } from "./preferences.js";

// Generate up to three distinct outfits that fit the occasion and live weather.
export function generateOutfits(items, weather, occasion, rules, history = [], count = OUTFIT_OPTION_COUNT) {
  const available = items.filter((item) => !item.laundry);
  const occasionRule = rules.occasions[occasion] || rules.occasions.custom;
  const recent = recentItemIds(history);
  const tops = available.filter((item) => item.category === "top" || item.category === "ethnic wear");
  const bottoms = available.filter((item) => item.category === "bottom");
  const dresses = available.filter((item) => item.category === "dress");
  const ethnicSets = available.filter((item) => item.category === "ethnic wear" && /set|suit/i.test(item.subType || ""));
  const layers = available.filter((item) => item.category === "outerwear");
  const combinations = [];
  tops.forEach((top) => bottoms.forEach((bottom) => combinations.push([top, bottom])));
  dresses.forEach((dress) => combinations.push([dress]));
  ethnicSets.forEach((set) => combinations.push([set]));
  const scored = combinations.map((base) => {
    const layer = chooseLayer(layers, weather, base, rules, recent);
    const core = layer ? [...base, layer] : base;
    const accessories = matchAccessories(available, core, occasion, weather, rules, recent);
    const fullItems = [...core, ...accessories];
    const parts = scoreOutfit(core, fullItems, weather, occasionRule, rules, recent);
    return {
      id: createId(), items: fullItems, score: parts.total,
      explanation: explainOutfit(fullItems, weather, occasion),
      notes: missingWeatherNotes(fullItems, weather, rules), createdAt: new Date().toISOString()
    };
  });
  const nonRepeated = scored.filter((outfit) => !outfit.items.some((item) => recent.has(item.id)));
  const candidates = nonRepeated.length ? nonRepeated : scored;
  const unique = candidates.sort((a, b) => b.score - a.score).filter((outfit, index, list) =>
    list.findIndex((other) => sameItems(other.items, outfit.items)) === index);
  return unique.slice(0, count);
}

// Find one layer when current temperatures make it useful or rain protection matters.
function chooseLayer(layers, weather, baseItems, rules, recentlyWorn) {
  const rainExpected = weather.rainy || weather.rainChance >= rules.weather.rainChanceThreshold;
  const layerOptions = preferUnworn(layers, recentlyWorn);
  if (!layerOptions.length || weather.temperature > rules.weather.warmAboveCelsius && !rainExpected) return null;
  const selected = layerOptions.find((item) => rainExpected && /rain|waterproof/i.test(`${item.subType} ${item.notes}`))
    || layerOptions.find((item) => weather.temperature < rules.weather.coolBelowCelsius && item.warmth >= 3)
    || (weather.temperature < rules.weather.coolBelowCelsius ? layerOptions[0] : null);
  return baseItems.some((item) => item.id === selected?.id) ? null : selected;
}

// Score the outfit across editable weather, occasion, colour, preference and variety weights.
function scoreOutfit(base, fullItems, weather, occasionRule, rules, recentlyWorn) {
  const preferences = getPreferences();
  const weights = rules.scoringWeights;
  const model = rules.scoringModel;
  const average = (values) => values.length ? values.reduce((sum, value) => sum + value, 0) / values.length : model.emptyFitScore;
  const weatherFit = average(base.map((item) => {
    let score = model.weatherBase;
    if (weather.temperature < rules.weather.coolBelowCelsius && item.warmth >= 3) score += model.weatherLayerBonus;
    if (weather.temperature > rules.weather.warmAboveCelsius && item.season === "summer") score += model.summerFabricBonus;
    if ((weather.rainy || weather.rainChance >= rules.weather.rainChanceThreshold) && item.waterproof) score += model.waterproofBonus;
    if (weather.temperature > rules.weather.warmAboveCelsius && item.warmth >= 4) score -= model.tooWarmPenalty;
    if (weather.wind >= rules.weather.strongWindKmh && /skirt|dupatta/i.test(`${item.subType} ${item.notes}`)) score -= model.windPenalty;
    return clamp(score);
  }));
  const formalityFit = average(base.map((item) => {
    const [minimum, maximum] = occasionRule.formality;
    return item.formality >= minimum && item.formality <= maximum ? model.formalityMatch
      : Math.max(model.formalityMinimum, model.formalityMatch - Math.abs(item.formality - (minimum + maximum) / 2) * model.formalityDistancePenalty);
  }));
  const colorFit = colorHarmony(fullItems, rules);
  const preferenceFit = average(fullItems.map((item) => {
    let score = model.preferenceBase;
    if (preferences.favoriteColors.includes(item.color)) score += model.favoriteColorBonus;
    if (preferences.avoidColors.includes(item.color)) score -= model.avoidColorPenalty;
    if (preferences.styles.some((style) => (item.styles || []).includes(style))) score += model.styleBonus;
    if (preferences.comfort.includes("loose fits") && item.fit === "loose") score += model.looseFitBonus;
    if (preferences.comfort.includes("modest coverage") && item.coverage === "modest") score += model.modestCoverageBonus;
    if (preferences.comfort.includes("comfortable shoes") && item.category === "shoes"
      && rules.accessories.comfortableShoeTypes.includes(item.subType)) score += model.comfortableShoeBonus;
    if (preferences.comfort.includes("light layers") && item.category === "outerwear" && item.warmth <= 3) score += model.lightLayerPreferenceBonus;
    if (preferences.comfort.includes("no heels") && item.category === "shoes" && /heel/i.test(item.subType)) score -= model.heelPenalty;
    return clamp(score);
  }));
  const varietyFit = average(fullItems.map((item) => recentlyWorn.has(item.id) ? model.recentItemScore : model.novelItemScore));
  const total = Math.round((weatherFit * weights.weather + formalityFit * weights.occasion
    + colorFit * weights.color + preferenceFit * weights.preferences + varietyFit * weights.variety)
    / Object.values(weights).reduce((sum, weight) => sum + weight, 0));
  return { total, weatherFit, formalityFit, colorFit, preferenceFit, varietyFit };
}

// Favor neutrals, simple palettes and pairs explicitly listed in the rules.
function colorHarmony(items, rules) {
  const model = rules.scoringModel;
  const colors = [...new Set(items.map((item) => item.color).filter(Boolean))];
  const nonNeutral = colors.filter((color) => !rules.colors.neutrals.includes(color));
  let score = nonNeutral.length > model.nonNeutralColorLimit ? model.tooManyColorsBase : model.neutralBase;
  if (nonNeutral.length <= 1) score += model.simplePaletteBonus;
  for (let first = 0; first < nonNeutral.length; first += 1) {
    for (let second = first + 1; second < nonNeutral.length; second += 1) {
      const pair = [nonNeutral[first], nonNeutral[second]];
      if (rules.colors.complementary.some((match) => pair.every((color) => match.includes(color)))
        || rules.colors.analogous.some((match) => pair.every((color) => match.includes(color)))) score += model.colorPairBonus;
    }
  }
  const boldCount = items.filter((item) => rules.colors.boldPatterns.includes(item.pattern)).length;
  if (boldCount > 1) score -= model.competingPatternPenalty * (boldCount - 1);
  return clamp(score);
}

// Create the plain-language reason displayed beneath a suggested outfit.
function explainOutfit(items, weather, occasion) {
  const fabrics = items.filter((item) => item.category === "top" || item.category === "dress").map((item) => item.name);
  const fabricText = fabrics[0] ? `${fabrics[0]}` : "your chosen pieces";
  return `${fabricText} suits ${Math.round(weather.temperature)}°C, and this look feels right for ${occasion}.`;
}

// Collect worn item IDs from the latest three days of recorded outfit history.
function recentItemIds(history) {
  const cutoff = Date.now() - WEAR_HISTORY_DAYS * 24 * 60 * 60 * 1000;
  return new Set(history.filter((event) => new Date(event.wornAt).getTime() >= cutoff).flatMap((event) => event.itemIds || []));
}

// Prefer closet items not worn recently, while retaining a fallback when all choices were worn.
function preferUnworn(items, recentlyWorn) {
  const unworn = items.filter((item) => !recentlyWorn.has(item.id));
  return unworn.length ? unworn : items;
}

// Compare outfit item sets independent of order.
function sameItems(first, second) {
  const firstIds = first.map((item) => item.id).sort().join("|");
  const secondIds = second.map((item) => item.id).sort().join("|");
  return firstIds === secondIds;
}

// Keep candidate scoring within the displayed 0-100 range.
function clamp(score) {
  return Math.max(0, Math.min(100, score));
}

// Create a unique identifier for local closet records.
function createId() {
  return globalThis.crypto?.randomUUID?.() || `outfit-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}
