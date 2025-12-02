"""Constants and configuration values for warranty data generation."""

from typing import List

# Default row counts for each table
DEFAULT_OEM_CUSTOMERS_COUNT: int = 8
DEFAULT_SPACECRAFT_MODELS_COUNT: int = 35
DEFAULT_PARTS_COUNT: int = 100
DEFAULT_PRODUCTION_BATCHES_COUNT: int = 500
DEFAULT_WARRANTY_CLAIMS_COUNT: int = 3000

# OEM names
OEM_NAMES: List[str] = [
    "Orion Dynamics",
    "NovaForge Shipyards",
    "StellarWorks",
    "Titan Aerospace",
    "Helios Interstellar",
    "Quantum Shipyards",
    "Aether Industries",
    "Voidcraft Systems",
    "Nebula Manufacturing",
    "Cosmic Engineering",
]

# Regions
REGIONS: List[str] = [
    "Sol System",
    "Core Worlds",
    "Outer Rim",
    "Deep Space Colonies",
    "Alpha Centauri Sector",
    "Proxima Colonies",
]

# Ship roles
SHIP_ROLES: List[str] = [
    "Freighter",
    "Shuttle",
    "Explorer",
    "Patrol",
    "Colony Transport",
    "Mining Vessel",
    "Research Ship",
    "Military Cruiser",
    "Passenger Liner",
    "Cargo Hauler",
]

# Part categories
PART_CATEGORIES: List[str] = [
    "Propulsion",
    "FTL Drive",
    "Life Support",
    "Power System",
    "Navigation",
    "Hull & Structure",
    "Environmental Control",
    "Sensor Suite",
]

# Failure modes by part category
FAILURE_MODES_BY_CATEGORY: dict[str, List[str]] = {
    "Propulsion": [
        "Thrust Vector Failure",
        "Fuel Injector Malfunction",
        "Combustion Chamber Overheat",
        "Nozzle Erosion",
        "Ignition System Failure",
    ],
    "FTL Drive": [
        "Quantum Field Instability",
        "Jump Core Overload",
        "Navigation Matrix Failure",
        "Energy Conduit Breach",
        "Dimensional Rift Anomaly",
    ],
    "Life Support": [
        "Oxygen Generator Failure",
        "CO2 Scrubber Malfunction",
        "Atmospheric Pressure Loss",
        "Water Reclamation System Failure",
        "Temperature Control Failure",
    ],
    "Power System": [
        "Reactor Core Instability",
        "Power Distribution Failure",
        "Energy Storage Degradation",
        "Cooling System Failure",
        "Electrical Surge Damage",
    ],
    "Navigation": [
        "Stellar Compass Malfunction",
        "Inertial Guidance Failure",
        "Sensor Array Degradation",
        "Communication Array Failure",
        "Navigation Computer Error",
    ],
    "Hull & Structure": [
        "Hull Breach",
        "Structural Fatigue",
        "Shield Generator Failure",
        "Ablative Armor Degradation",
        "Frame Stress Fracture",
    ],
    "Environmental Control": [
        "Climate Control Failure",
        "Radiation Shielding Degradation",
        "Gravity Generator Malfunction",
        "Waste Management System Failure",
        "Air Filtration System Failure",
    ],
    "Sensor Suite": [
        "Long-Range Scanner Failure",
        "Proximity Sensor Malfunction",
        "Spectroscopic Analyzer Error",
        "Radar Array Degradation",
        "Telescopic Array Failure",
    ],
}

# Production facilities
PRODUCTION_FACILITIES: List[str] = [
    "Orbital Yard A",
    "Luna Plant B",
    "Mars Dome C",
    "Station K-12",
    "Titan Facility Delta",
    "Europa Station Gamma",
    "Asteroid Belt Complex",
    "Ganymede Manufacturing Hub",
]

# Shift codes
SHIFT_CODES: List[str] = ["Alpha", "Beta", "Gamma", "Delta"]

# Claim statuses
CLAIM_STATUSES: List[str] = ["Approved", "Rejected", "Pending"]

# Date ranges
START_SERVICE_YEAR_MIN: int = 2220
START_SERVICE_YEAR_MAX: int = 2240
CURRENT_YEAR: int = 2245
PRODUCTION_YEARS_BACK: int = 10
COMMISSION_DATE_YEARS_BACK: int = 15

# Production quantities
QUANTITY_PRODUCED_MIN: int = 50
QUANTITY_PRODUCED_MAX: int = 5000

# Flight hours
FLIGHT_HOURS_MIN: int = 50
FLIGHT_HOURS_MAX: int = 50000

# Cost ranges (in credits)
LABOR_COST_MIN: float = 100.0
LABOR_COST_MAX: float = 50000.0
MATERIAL_COST_MIN: float = 50.0
MATERIAL_COST_MAX: float = 25000.0

# Service station codes prefix
SERVICE_STATION_PREFIX: str = "SS-"
ORBITAL_STATION_PREFIX: str = "ORB-"

# Gemini API configuration
GEMINI_MODEL: str = "gemini-2.5-flash"
GEMINI_THINKING_BUDGET_SIMPLE: int = 0
GEMINI_THINKING_BUDGET_COMPLEX: int = 5
GEMINI_TEMPERATURE: float = 0.8

# Retry configuration
MAX_RETRY_ATTEMPTS: int = 5
RETRY_WAIT_MIN: int = 4
RETRY_WAIT_MAX: int = 60

# Batch sizes for LLM requests
LLM_BATCH_SIZE: int = 50  # Increased for better performance
LLM_MAX_WORKERS: int = 15  # Increased parallelism for LLM calls

# Part number prefix
PART_NUMBER_PREFIX: str = "SP-"

# Hull ID format components
HULL_ID_PREFIXES: List[str] = ["HX", "ST", "NV", "QT", "AE"]
HULL_ID_SEGMENTS: List[str] = ["ALPHA", "BETA", "GAMMA", "DELTA", "OMEGA"]
