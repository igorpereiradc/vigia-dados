"""Normalização compartilhada pelos importadores."""

import re

COMPASS = "N NNE NE ENE E ESE SE SSE S SSW SW WSW W WNW NW NNW".split()


def driving_direction(value):
    value = (value or "").strip().upper().removesuffix("°")
    try:
        degrees = float(value)
    except ValueError:
        if value not in COMPASS:
            return None
        degrees = COMPASS.index(value) * 22.5
    return (degrees + 180) % 360 if 0 <= degrees <= 360 else None


def speed_limit(value):
    match = re.fullmatch(r"(\d{1,3})(?:\s*(km/h|kmh|kph|mph))?", (value or "").strip(), re.I)
    if match is None:
        return None
    number = int(match[1])
    if (match[2] or "").lower() == "mph":
        number = int(number * 1.609344 + 0.5)
    return number if 1 <= number <= 250 else None
