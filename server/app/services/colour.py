"""Colour harmony calculations."""

import colorsys


def hex_to_hue(hex_value: str) -> float:
    """Convert a HEX string to a hue in degrees."""
    value = hex_value.lstrip("#")
    red, green, blue = (int(value[index:index + 2], 16) / 255 for index in (0, 2, 4))
    hue, _saturation, _lightness = colorsys.rgb_to_hls(red, green, blue)
    return hue * 360


def pair_score(hue_a: float, hue_b: float) -> float:
    """Score one pair of hues according to ClosetMuse colour rules."""
    distance = abs(hue_a - hue_b)
    distance = min(distance, 360 - distance)
    if distance <= 30:
        return 1.0
    if 150 <= distance <= 180:
        return 0.9
    if 100 <= distance < 150:
        return 0.6
    return 0.4
