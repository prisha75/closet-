"""Deterministic server-side outfit generation."""

import random
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Item, Preference, WearLog, WearLogItem
from app.services.colour import hex_to_hue, pair_score


def get_preferences(db: Session, user_id: int) -> dict[str, Any]:
    """Load saved preferences or return conservative defaults."""
    preference = db.execute(
        select(Preference).where(Preference.user_id == user_id)
    ).scalar_one_or_none()
    if preference is None:
        return {
            "favourite_colours": [],
            "avoid_colours": [],
            "styles": [],
            "comfort": {},
            "metal_tone": "none",
            "units": "metric",
            "default_location": None,
        }
    return preference.data


def find_band(rules: Any, feels_like_c: float) -> dict[str, Any]:
    """Find the one temperature band for a feel-like temperature."""
    for band in rules.temperature_bands:
        if band.min_c <= feels_like_c <= band.max_c:
            return band.model_dump()
    return rules.temperature_bands[-1].model_dump()


def map_slot(item: Item, rules: Any) -> str:
    """Map a database item to an outfit slot."""
    category_slot = rules.slot_map.get(item.category)
    if category_slot:
        if item.category == "ethnic wear" and "set" in (item.sub_type or "").lower():
            return "ethnic_set"
        if item.category == "top":
            return "top"
        if item.category == "bottom":
            return "bottom"
        if item.category == "dress":
            return "dress"
        return category_slot
    return "extra"


def recent_item_ids(db: Session, user_id: int, recent_days: int) -> set[int]:
    """Return item IDs worn within the configured recent period."""
    cutoff = datetime.now(UTC).date() - timedelta(days=recent_days)
    rows = db.execute(
        select(WearLogItem.item_id)
        .join(WearLog, WearLog.id == WearLogItem.wear_log_id)
        .where(WearLog.user_id == user_id, WearLog.worn_on >= cutoff)
    ).all()
    return {row.item_id for row in rows}


def generate_outfits(
    db: Session,
    rules: Any,
    user_id: int,
    weather: dict[str, Any],
    occasion: str,
    count: int,
    exclude_item_ids: list[int],
    locked_item_ids: list[int],
    seed: int | None,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Generate bounded, deterministic outfit candidates for one user."""
    rng = random.Random(seed)
    preferences = get_preferences(db, user_id)
    recent = recent_item_ids(
        db,
        user_id,
        int(rules.variety.get("recent_days", 3)),
    )
    items = db.execute(
        select(Item).where(Item.user_id == user_id, Item.in_laundry.is_(False))
    ).scalars().all()
    items = [item for item in items if item.id not in set(exclude_item_ids)]

    avoid = set(preferences["avoid_colours"])
    comfort = preferences.get("comfort", {})
    active_comfort = {
        flag
        for flag, enabled in comfort.items()
        if enabled and not isinstance(enabled, dict)
    }
    if isinstance(comfort, dict):
        comfort_names = set()
        for key, enabled in comfort.items():
            if enabled:
                comfort_names.add(
                    "loose fits" if key == "loose_fits"
                    else "modest coverage" if key == "modest_coverage"
                    else "no heels" if key == "no_heels"
                    else "comfortable shoes" if key == "comfortable_shoes"
                    else "light layers" if key == "light_layers"
                    else key
                )
        active_comfort = comfort_names

    reject_subtypes: set[str] = set()
    for flag in active_comfort:
        reject_subtypes.update(rules.comfort_flags.get(flag, {}).get("reject_sub_types", []))

    occasion_rule = rules.occasions.get(occasion) or rules.occasions.get("custom")
    if occasion_rule is None:
        occasion_rule = {"formality": [1, 5]}
    else:
        occasion_rule = occasion_rule.model_dump()
    minimum, maximum = occasion_rule["formality"]

    notes: list[str] = []
    eligible = []
    for item in items:
        if item.main_colour in avoid:
            continue
        if item.sub_type in reject_subtypes:
            continue
        if item.category in {"top", "bottom", "dress", "ethnic wear", "shoes"}:
            if not minimum - 1 <= item.formality <= maximum + 1:
                continue
        if weather["rain_chance_pct"] >= 60 and item.sub_type in rules.rain_unsuitable_sub_types:
            continue
        eligible.append(item)

    if not eligible:
        eligible = [
            item for item in items
            if item.main_colour not in avoid
            and item.sub_type not in reject_subtypes
        ]
        notes.append("Formal and rain restrictions were relaxed.")

    band = find_band(rules, weather["feels_like_c"])
    base_items = []
    tops = [item for item in eligible if map_slot(item, rules) == "top"]
    bottoms = [item for item in eligible if map_slot(item, rules) == "bottom"]
    dresses = [item for item in eligible if map_slot(item, rules) == "dress"]
    ethnic_sets = [item for item in eligible if map_slot(item, rules) == "ethnic_set"]

    for dress in dresses:
        base_items.append([dress])
    for ethnic_set in ethnic_sets:
        base_items.append([ethnic_set])
    for top in tops:
        for bottom in bottoms:
            base_items.append([top, bottom])
    locked_ids = set(locked_item_ids)
    if locked_ids:
        base_items = [
            base for base in base_items
            if locked_ids.intersection({item.id for item in base})
            or not any(
                item.id in locked_ids
                for item in eligible
                if map_slot(item, rules) in {"top", "bottom", "dress", "ethnic_set"}
            )
        ]

    if not base_items:
        return [], ["CLOSET_TOO_SMALL"]

    weather_target_lo, weather_target_hi = band["target_warmth"]
    candidates: list[dict[str, Any]] = []
    for base in base_items[:30]:
        outfit_warmth = sum(item.warmth for item in base) / len(base)
        weather_score = 1.0
        if outfit_warmth < weather_target_lo:
            outside = weather_target_lo - outfit_warmth
            weather_score = max(0.0, 1.0 - outside / 2.0)
        elif outfit_warmth > weather_target_hi:
            outside = outfit_warmth - weather_target_hi
            weather_score = max(0.0, 1.0 - outside / 2.0)

        occasion_score = sum(
            1.0 if minimum <= item.formality <= maximum
            else max(0.0, 1.0 - 0.35 * abs(item.formality - ((minimum + maximum) / 2)))
            for item in base
        ) / len(base)

        full_items = list(base)
        layer_items = [item for item in eligible if map_slot(item, rules) == "layer"]
        layer = None
        locked_layers = [item for item in layer_items if item.id in set(locked_item_ids)]
        if locked_layers:
            layer = locked_layers[0]
        elif band["needs_layer"] or weather["rain_chance_pct"] >= 50 or weather["wind_kmh"] >= 35:
            layer_items.sort(key=lambda item: item.warmth + rng.random() * 0.01, reverse=True)
            layer = layer_items[0] if layer_items else None
        if layer:
            full_items.append(layer)
            outfit_warmth += 0.5 * layer.warmth

        shoes = [item for item in eligible if map_slot(item, rules) == "shoes"]
        shoe = next((item for item in shoes if item.id in set(locked_item_ids)), None)
        if shoe is None:
            shoes.sort(key=lambda item: item.formality + rng.random() * 0.01, reverse=True)
            shoe = shoes[0] if shoes else None
        if shoe:
            full_items.append(shoe)

        bags = [item for item in eligible if map_slot(item, rules) == "bag"]
        bag = next((item for item in bags if item.id in set(locked_item_ids)), None)
        if bag is None:
            bags.sort(key=lambda item: (
                item.main_colour in {"black", "white", "cream", "beige", "brown", "grey", "navy"}
            ) + rng.random() * 0.01, reverse=True)
            bag = bags[0] if bags else None
        if bag:
            full_items.append(bag)

        jewellery = [item for item in eligible if map_slot(item, rules) == "jewellery"]
        jewellery.sort(key=lambda item: (
            item.metal_tone == preferences["metal_tone"], rng.random()
        ), reverse=True)
        locked_jewellery = [item for item in jewellery if item.id in set(locked_item_ids)]
        chosen_jewellery = locked_jewellery[:1] if locked_jewellery else jewellery[:1]
        full_items.extend(chosen_jewellery)

        extras = [item for item in eligible if map_slot(item, rules) == "extra"]
        locked_extras = [item for item in extras if item.id in set(locked_item_ids)]
        chosen_extras = locked_extras[:1] if locked_extras else extras[:1]
        full_items.extend(chosen_extras)

        # Colour harmony from the colour palette.
        non_neutral = []
        patterned_count = 0
        for item in full_items:
            entry = rules.colour_palette.get(item.main_colour, {})
            if not entry.get("neutral", False):
                non_neutral.append(item)
            if item.pattern != "solid":
                patterned_count += 1
        if len(set(item.main_colour for item in non_neutral)) > 3:
            colour_score = 0.2
        elif not non_neutral:
            colour_score = 0.9
        else:
            hues = [
                hex_to_hue(rules.colour_palette[item.main_colour]["hex"])
                for item in non_neutral
                if item.main_colour in rules.colour_palette
            ]
            if len(hues) < 2:
                colour_score = 0.9
            else:
                scores = [pair_score(hues[i], hues[j])
                          for i in range(len(hues)) for j in range(i + 1, len(hues))]
                colour_score = sum(scores) / len(scores)
            if patterned_count >= 2:
                colour_score *= 0.6

        favourite = set(preferences["favourite_colours"])
        preference_match = sum(
            1.0 if item.main_colour in favourite else 0.0
            for item in full_items
        ) / max(1, len(full_items))
        for style in preferences["styles"]:
            profile = rules.style_profiles.get(style, {})
            if any(item.sub_type in profile.get("preferred_sub_types", []) for item in full_items):
                preference_match = min(1.0, preference_match + 0.15)

        variety_score = 1.0
        for item in full_items:
            if item.id in recent:
                variety_score -= float(rules.variety.get("repeat_item_penalty", 0.35))
        variety_score = max(0.0, variety_score)

        weather_component = weather_score
        if weather["rain_chance_pct"] >= 50:
            if layer and layer.waterproof:
                weather_component = min(1.0, weather_component + 0.1)
            if shoe and shoe.sub_type not in {"sneakers", "boots", "flats"}:
                weather_component = max(0.0, weather_component - 0.15)
        if weather["wind_kmh"] >= 35:
            sensitive = sum(
                1 for item in full_items
                if item.sub_type in rules.wind_sensitive_sub_types
            )
            weather_component = max(0.0, weather_component - 0.1 * sensitive)

        breakdown = {
            "weather": weather_component,
            "occasion": occasion_score,
            "colour": colour_score,
            "preference": preference_match,
            "variety": variety_score,
        }
        weights = rules.weights
        score = round(sum(breakdown[key] * float(weights[key]) for key in weights) / 100 * 100, 1)
        explanation = (
            f"This look is scored for {occasion} and "
            f"{weather['condition'].lower()}, with a weather fit of "
            f"{breakdown['weather']:.0%}."
        )

        slot_items: dict[str, Any] = {
            "base": [item for item in base],
            "layer": layer,
            "shoes": shoe,
            "bag": bag,
            "jewellery": chosen_jewellery,
            "extras": chosen_extras,
        }
        candidates.append({
            "temp_id": f"outfit-{seed if seed is not None else 'auto'}-{len(candidates) + 1}",
            "score": score,
            "breakdown": breakdown,
            "slots": slot_items,
            "explanation": explanation,
            "notes": list(notes),
        })

    candidates.sort(key=lambda candidate: candidate["score"], reverse=True)
    chosen: list[dict[str, Any]] = []
    for candidate in candidates:
        slots = candidate["slots"]
        candidate_ids = set()
        for value in slots.values():
            if isinstance(value, list):
                candidate_ids.update(item.id for item in value)
            elif value is not None:
                candidate_ids.add(value.id)
        if any(
            len(candidate_ids & existing_ids) / max(1, len(candidate_ids | existing_ids)) > 0.6
            for existing_ids in [
                set(
                    item.id
                    for value in chosen_candidate["slots"].values()
                    for item in ([value] if isinstance(value, Item) else value)
                    if item is not None
                )
                for chosen_candidate in chosen
            ]
        ):
            continue
        chosen.append(candidate)
        if len(chosen) >= count:
            break
    if len(chosen) < count:
        notes.append("Fewer than requested distinct outfits could be built.")
    return chosen, notes
