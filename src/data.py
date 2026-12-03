"""Download and load the UCI Bike Sharing dataset (hourly data)."""

import io
import zipfile
from pathlib import Path

import pandas as pd
import requests

# Official UCI download link for dataset #275 (Bike Sharing).
DATA_URL = "https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip"

# Paths are built from this file's location, so the code works
# no matter which folder you run it from (notebook, terminal, ...).
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
HOUR_CSV = DATA_DIR / "hour.csv"


def download_data(force: bool = False) -> Path:
    """Download hour.csv once and keep a local copy.

    We cache the file so the notebook does not hit the internet on every run.
    """
    if HOUR_CSV.exists() and not force:
        return HOUR_CSV

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    response = requests.get(DATA_URL, timeout=60)
    response.raise_for_status()

    # The zip holds day.csv, hour.csv and a readme; we only need hour.csv.
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        HOUR_CSV.write_bytes(archive.read("hour.csv"))
    return HOUR_CSV


def load_hour_data() -> pd.DataFrame:
    """Return the hourly dataset with `dteday` parsed as a real date."""
    path = download_data()
    # Parsing the date lets us sort and split by time later.
    return pd.read_csv(path, parse_dates=["dteday"])
