"""Where things live on disk. Everything is relative to the repo root."""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = REPO_ROOT / "data"
LANDING_DIR = DATA_DIR / "landing"
CACHE_DIR = DATA_DIR / ".cache"
TRANSFORM_DIR = REPO_ROOT / "transform"
CONTRACTS_DIR = REPO_ROOT / "contracts"
