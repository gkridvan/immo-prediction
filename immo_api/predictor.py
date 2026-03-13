"""
predictor.py — Feature mapping + ML prediction logic.

Fully decoupled from Flask: can be imported and tested independently.
"""

import json
import logging
import os
import joblib
import pandas as pd

_logger = logging.getLogger(__name__)

# --------------------------------------------------------------------------- #
# Model loading (singleton)
# --------------------------------------------------------------------------- #

_MODEL = None
_FEATURE_NAMES: list[str] | None = None

_MODEL_PATH    = os.path.join(os.path.dirname(__file__), "models", "model.pkl")
_FEAT_PATH     = os.path.join(os.path.dirname(__file__), "models", "model_metadata.json")


def get_model():
    global _MODEL
    if _MODEL is None:
        _logger.info("Loading model from %s", _MODEL_PATH)
        _MODEL = joblib.load(_MODEL_PATH)
        _logger.info("Model loaded: %s", type(_MODEL).__name__)
    return _MODEL


def get_feature_names() -> list[str]:
    global _FEATURE_NAMES
    if _FEATURE_NAMES is None:
        if os.path.exists(_FEAT_PATH):
            with open(_FEAT_PATH) as f:
                meta = json.load(f)
            _FEATURE_NAMES = meta.get("features", [])
        else:
            # Fall back to model attribute if available
            m = get_model()
            _FEATURE_NAMES = list(getattr(m, "feature_names_in_", []))
    return _FEATURE_NAMES


def get_metadata() -> dict:
    if os.path.exists(_FEAT_PATH):
        with open(_FEAT_PATH) as f:
            return json.load(f)
    return {}


# --------------------------------------------------------------------------- #
# Categorical mappings
# --------------------------------------------------------------------------- #

PEB_MAP = {
    "A++": 0, "A+": 1, "A": 2, "B": 3,
    "C": 4,  "D": 5,  "E": 6, "F": 7, "G": 8,
}
STATE_MAP = {
    "AS_NEW": 0, "GOOD": 1, "TO_BE_DONE_UP": 2,
    "TO_RENOVATE": 3, "TO_RESTORE": 4,
    # Friendly aliases (from UI)
    "New": 0, "Good": 1, "Fair": 2, "Poor": 3, "Needs Renovation": 4,
}
TYPE_MAP = {
    "HOUSE": 0, "APARTMENT": 1, "VILLA": 2, "STUDIO": 3,
    "House": 0, "Apartment": 1, "Villa": 2, "Studio": 3,
}
REGION_MAP = {
    "Flanders": 0, "Wallonia": 1, "Brussels": 2,
    "Flemish Region": 0, "Walloon Region": 1, "Brussels-Capital Region": 2,
}
HEATING_MAP = {
    "GAS": 0, "FUEL_OIL": 1, "ELECTRIC": 2,
    "HEAT_PUMP": 3, "PELLET": 4, "WOOD": 5, "SOLAR": 6,
    "Gas": 0, "Electric": 2, "Heat pump": 3,
}
FLOODING_ZONE_COLS = [
    "FZ_CIRCUMSCRIBED_FLOOD_ZONE",
    "FZ_CIRCUMSCRIBED_WATERSIDE_ZONE",
    "FZ_NON_FLOOD_ZONE",
    "FZ_POSSIBLE_FLOOD_ZONE",
    "FZ_POSSIBLE_N_CIRCUMSCRIBED_FLOOD_ZONE",
    "FZ_POSSIBLE_N_CIRCUMSCRIBED_WATERSIDE_ZONE",
    "FZ_RECOGNIZED_FLOOD_ZONE",
    "FZ_RECOGNIZED_N_CIRCUMSCRIBED_FLOOD_ZONE",
    "FZ_RECOGNIZED_N_CIRCUMSCRIBED_WATERSIDE_FLOOD_ZONE",
]
FLOODING_ZONE_MAP = {v.replace("FZ_", ""): i for i, v in enumerate(FLOODING_ZONE_COLS)}

SALE_COLS = [
    "Sale_annuity_lump_sum",
    "Sale_annuity_monthly_amount",
    "Sale_annuity_without_lump_sum",
    "Sale_homes_to_build",
    "Sale_residential_monthly_rent",
    "Sale_residential_sale",
]
SALE_MAP = {v.replace("Sale_", ""): i for i, v in enumerate(SALE_COLS)}

DEFAULT_VALUES = {
    "BathroomCount": 0,
    "ShowerCount": 0,
    "ToiletCount": 1,
    "GarageCount": 0,
    "GardenArea": 0,
    "SurfaceOfPlot": 0,
    "MonthlyCharges": 0,
    "NumberOfFacades": 2,
    "EPCkWh": 200,
    "FloorNumber": 0,
    "TotalFloors": 1,
    "DistanceToBrussels": 80,
    "MunicipalityAvgPricePerM2": 2500,
    "PostalCode": 1000,
    "Locality": 0,
    "Fireplace": 0,
    "Furnished": 0,
    "Garden": 0,
    "SwimmingPool": 0,
    "Terrace": 0,
    "Kitchen": 0,
    "Garage": 0,
    "Basement": 0,
    "Attic": 0,
    "Lift": 0,
    "HasSolarPanels": 0,
    "DoubleGlazing": 0,
    "BedroomRatio": 0.4,
    "HouseAge": 40,
    "RenovationRecency": 40,
    "PEB_Num": 5,
    "StateOfBuilding_Num": 1,
    "TypeOfProperty_Num": 0,
    "Region_Num": 0,
    "HeatingType_Num": 0,
}


# --------------------------------------------------------------------------- #
# Core predict function
# --------------------------------------------------------------------------- #

def predict(inp: dict) -> float:
    """
    Map a user-supplied dict to the model's feature space and return a price.

    Parameters
    ----------
    inp : dict
        Keys match the API schema (snake_case or PascalCase both accepted).
        Required: room_count, living_area, number_of_facades, bedroom_count.

    Returns
    -------
    float — predicted price in EUR
    """
    model = get_model()
    feature_names = get_feature_names()

    # Start from defaults
    data: dict = dict(DEFAULT_VALUES)

    # --- Map incoming snake_case to PascalCase ---
    alias = {
        "room_count":          "RoomCount",
        "living_area":         "LivingArea",
        "number_of_facades":   "NumberOfFacades",
        "bedroom_count":       "BedroomCount",
        "bathroom_count":      "BathroomCount",
        "shower_count":        "ShowerCount",
        "toilet_count":        "ToiletCount",
        "garage_count":        "GarageCount",
        "construction_year":   "ConstructionYear",
        "renovation_year":     "RenovationYear",
        "monthly_charges":     "MonthlyCharges",
        "garden_area":         "GardenArea",
        "surface_of_plot":     "SurfaceOfPlot",
        "postal_code":         "PostalCode",
        "floor_number":        "FloorNumber",
        "total_floors":        "TotalFloors",
        "epc_kwh":             "EPCkWh",
        "distance_to_brussels":"DistanceToBrussels",
        "municipality_avg":    "MunicipalityAvgPricePerM2",
        "fireplace":           "Fireplace",
        "furnished":           "Furnished",
        "garden":              "Garden",
        "swimming_pool":       "SwimmingPool",
        "terrace":             "Terrace",
        "kitchen":             "Kitchen",
        "garage":              "Garage",
        "basement":            "Basement",
        "attic":               "Attic",
        "lift":                "Lift",
        "has_solar_panels":    "HasSolarPanels",
        "double_glazing":      "DoubleGlazing",
        "peb":                 "_peb",
        "state_of_building":   "_state",
        "type_of_property":    "_type",
        "region":              "_region",
        "heating_type":        "_heating",
        "flooding_zone":       "_flooding",
        "type_of_sale":        "_sale",
    }

    for k, v in inp.items():
        mapped = alias.get(k, k)
        if mapped.startswith("_"):
            data[mapped] = v  # raw categoricals — handled below
        else:
            data[mapped] = int(v) if isinstance(v, bool) else v

    # --- Encode categoricals ---
    if "_peb" in data:
        data["PEB_Num"] = PEB_MAP.get(str(data.pop("_peb")), 5)

    if "_state" in data:
        raw = str(data.pop("_state")).strip()
        data["StateOfBuilding_Num"] = STATE_MAP.get(raw, STATE_MAP.get(raw.upper(), 1))

    if "_type" in data:
        raw = str(data.pop("_type")).strip()
        data["TypeOfProperty_Num"] = TYPE_MAP.get(raw, TYPE_MAP.get(raw.upper(), 0))

    if "_region" in data:
        raw = str(data.pop("_region")).strip()
        data["Region_Num"] = REGION_MAP.get(raw, 0)

    if "_heating" in data:
        raw = str(data.pop("_heating")).strip()
        data["HeatingType_Num"] = HEATING_MAP.get(raw, HEATING_MAP.get(raw.upper(), 0))

    # One-hot FloodingZone
    fz_raw = data.pop("_flooding", "NON_FLOOD_ZONE")
    fz_idx = FLOODING_ZONE_MAP.get(str(fz_raw), FLOODING_ZONE_MAP.get("NON_FLOOD_ZONE", 2))
    for i, col in enumerate(FLOODING_ZONE_COLS):
        data[col] = 1 if i == fz_idx else 0

    # One-hot TypeOfSale
    sale_raw = data.pop("_sale", "residential_sale")
    sale_idx = SALE_MAP.get(str(sale_raw), SALE_MAP.get("residential_sale", 5))
    for i, col in enumerate(SALE_COLS):
        data[col] = 1 if i == sale_idx else 0

    # Derived features
    construction_year = data.get("ConstructionYear", 2000 - data.get("HouseAge", 40))
    data["HouseAge"] = max(0, 2025 - int(construction_year))
    renovation_year  = data.get("RenovationYear", None)
    data["RenovationRecency"] = (2025 - int(renovation_year)) if renovation_year else data["HouseAge"]
    room_count   = max(data.get("RoomCount", 1), 1)
    bedroom_count = data.get("BedroomCount", 0)
    data["BedroomRatio"] = bedroom_count / room_count

    # Fill any remaining features the model expects with 0
    if feature_names:
        for feat in feature_names:
            if feat not in data:
                data[feat] = 0
        df_row = pd.DataFrame([data], columns=feature_names)
    else:
        df_row = pd.DataFrame([data])

    result = model.predict(df_row)
    return float(result[0])
