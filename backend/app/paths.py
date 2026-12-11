"""Repository data locations."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
DESA_FILES = sorted((DATA / "desa").glob("*.geojson"))
PROFILES = DATA / "profiles" / "profiles.json"
CARDS = DATA / "cards"
DRILLS = DATA / "drills"
FIXTURES = DATA / "fixtures" / "magma"
