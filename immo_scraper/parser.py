"""
parser.py — Immoweb listing JSON parser.

Immoweb embeds full property data as `window.classified = {...}` in each
listing detail page. This module extracts and normalises that payload into
a flat dict ready for CSV export.
"""

import re
import json
import logging

_logger = logging.getLogger(__name__)

# Regex to extract window.classified JSON from page HTML
_WC_RE = re.compile(r'window\.classified\s*=\s*(\{.*?\});\s*\n', re.DOTALL)


def extract_classified(html: str) -> dict | None:
    """Return the raw window.classified dict, or None if not found."""
    m = _WC_RE.search(html)
    if not m:
        return None
    try:
        return json.loads(m.group(1))
    except json.JSONDecodeError as e:
        _logger.debug("JSON parse error: %s", e)
        return None


def _safe(d: dict, *keys, default=None):
    """Safely traverse nested dict with dot-path keys."""
    for key in keys:
        if not isinstance(d, dict):
            return default
        d = d.get(key, default)
    return d if d is not None else default


def parse_listing(classified: dict) -> dict:
    """
    Flatten a window.classified dict into a single-level record.
    All fields use the same names as the training schema.
    Missing values are left as None (will be filled/dropped in cleaning step).
    """
    prop = classified.get("property", {})
    trans = classified.get("transaction", {})
    loc = classified.get("property", {}).get("location", {})
    energy = prop.get("energy", {})
    build = prop.get("building", {})
    land = prop.get("land", {})

    # ---- Core ----
    record = {
        "PropertyId":       classified.get("id"),
        "Price":            _safe(trans, "sale", "price"),
        "TypeOfProperty":   prop.get("type"),            # HOUSE / APARTMENT
        "SubtypeOfProperty": prop.get("subtype"),
        "TypeOfSale":       _safe(trans, "sale", "type"),

        # ---- Location ----
        "PostalCode":       _safe(loc, "postalCode"),
        "Locality":         _safe(loc, "locality"),
        "District":         _safe(loc, "district"),
        "Province":         _safe(loc, "province"),
        "Region":           _safe(loc, "region"),        # "Flemish Region" etc.
        "Latitude":         _safe(loc, "latitude"),
        "Longitude":        _safe(loc, "longitude"),

        # ---- Size ----
        "LivingArea":       prop.get("netHabitableSurface"),
        "SurfaceOfPlot":    _safe(land, "surface"),
        "NumberOfFacades":  build.get("facadeCount"),

        # ---- Rooms ----
        "RoomCount":        prop.get("roomCount"),
        "BedroomCount":     prop.get("bedroomCount"),
        "BathroomCount":    prop.get("bathroomCount"),
        "ShowerCount":      prop.get("showerRoomCount"),
        "ToiletCount":      prop.get("toiletCount"),

        # ---- Building ----
        "ConstructionYear": build.get("constructionYear"),
        "RenovationYear":   build.get("renovationYear"),
        "StateOfBuilding":  build.get("condition"),      # AS_NEW / GOOD / FAIR etc.
        "TotalFloors":      build.get("floorCount"),
        "FloorNumber":      prop.get("floor"),

        # ---- Energy ----
        "PEB":              energy.get("epcScore"),       # A / B / C / ...
        "EPCkWh":           energy.get("primaryEnergyConsumptionPerSqm"),
        "HeatingType":      energy.get("heatingType"),
        "HasSolarPanels":   energy.get("hasSolarPanels"),
        "DoubleGlazing":    energy.get("hasDoubleGlazing"),

        # ---- Features (bool) ----
        "Fireplace":        prop.get("fireplaceExists"),
        "Furnished":        _safe(trans, "rental", "isFurnished"),
        "Lift":             build.get("hasLift"),
        "Garage":           prop.get("parkingCountIndoor", 0) > 0 if prop.get("parkingCountIndoor") else False,
        "GarageCount":      prop.get("parkingCountIndoor"),
        "Basement":         prop.get("hasBasement"),
        "Attic":            prop.get("hasAttic"),
        "SwimmingPool":     prop.get("hasSwimmingPool"),
        "Terrace":          prop.get("hasTerrace"),
        "Garden":           prop.get("hasGarden"),
        "GardenArea":       prop.get("gardenSurface"),
        "Kitchen":          prop.get("kitchen", {}).get("type") not in (None, "NOT_INSTALLED", "USA_UNINSTALLED"),

        # ---- Financial ----
        "MonthlyCharges":   _safe(trans, "rental", "monthlyCharges"),
        "FloodingZone":     _safe(loc, "floodZoneType"),

        # ---- URL (for debugging) ----
        "URL":              classified.get("url"),
    }

    return record
