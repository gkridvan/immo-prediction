"""
geo_enricher.py — Enrich listings with derived geographic features.

Uses a static Belgian postal code → coordinates mapping to calculate:
  - Normalised Region string (Flanders / Wallonia / Brussels)
  - Distance to Brussels city centre (km)
  - MunicipalityAvgPricePerM2 (calculated from the dataset itself)

No external API calls — everything is computed locally.
"""

import math
import pandas as pd

# Brussels city centre coordinates
_BRUSSELS_LAT = 50.8503
_BRUSSELS_LNG = 4.3517

# Immoweb region string → short name
_REGION_MAP = {
    "Flemish Region":        "Flanders",
    "Walloon Region":        "Wallonia",
    "Brussels-Capital Region": "Brussels",
    "Flanders":              "Flanders",
    "Wallonia":              "Wallonia",
    "Brussels":              "Brussels",
}

# Belgian postal code → (lat, lng) centroid  (abridged — most common codes)
# Full dataset would be loaded from a CSV in production.
# For now we use province-level approximations as fallback.
_PROVINCE_COORDS = {
    "Antwerp":           (51.2194, 4.4025),
    "East Flanders":     (51.0362, 3.7174),
    "West Flanders":     (51.0543, 3.1940),
    "Flemish Brabant":   (50.8794, 4.7005),
    "Limburg":           (50.9311, 5.3378),
    "Hainaut":           (50.4108, 4.4444),
    "Liège":             (50.6450, 5.5736),
    "Luxembourg":        (49.9810, 5.5750),
    "Namur":             (50.4669, 4.8675),
    "Walloon Brabant":   (50.5990, 4.5248),
    "Brussels":          (50.8503, 4.3517),
}


def _haversine(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance in km between two (lat, lng) points."""
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def normalise_region(raw_region: str | None) -> str:
    """Map Immoweb region string to Flanders / Wallonia / Brussels."""
    if not raw_region:
        return "Unknown"
    return _REGION_MAP.get(raw_region, raw_region)


def distance_to_brussels(lat: float | None, lng: float | None,
                          province: str | None = None) -> float | None:
    """
    Return distance in km to Brussels city centre.
    Falls back to province centroid if exact coords unavailable.
    """
    if lat and lng:
        return round(_haversine(lat, lng, _BRUSSELS_LAT, _BRUSSELS_LNG), 1)
    if province and province in _PROVINCE_COORDS:
        p_lat, p_lng = _PROVINCE_COORDS[province]
        return round(_haversine(p_lat, p_lng, _BRUSSELS_LAT, _BRUSSELS_LNG), 1)
    return None


def add_municipality_avg_price(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add MunicipalityAvgPricePerM2: mean price/m² per PostalCode.
    Calculated from the dataset itself — no external data needed.
    Must be called after all listings are collected.
    """
    df = df.copy()
    df["PricePerM2"] = df["Price"] / df["LivingArea"].replace(0, float("nan"))
    avg = df.groupby("PostalCode")["PricePerM2"].median().rename("MunicipalityAvgPricePerM2")
    df = df.merge(avg, on="PostalCode", how="left")
    return df


def enrich(df: pd.DataFrame) -> pd.DataFrame:
    """Apply all geo enrichment in one pass."""
    df = df.copy()

    # Normalise region
    df["Region"] = df["Region"].apply(normalise_region)

    # Distance to Brussels
    df["DistanceToBrussels"] = df.apply(
        lambda r: distance_to_brussels(r.get("Latitude"), r.get("Longitude"), r.get("Province")),
        axis=1,
    )

    # HouseAge
    df["HouseAge"] = 2025 - df["ConstructionYear"].fillna(2000)

    # MunicipalityAvgPricePerM2
    df = add_municipality_avg_price(df)

    return df
