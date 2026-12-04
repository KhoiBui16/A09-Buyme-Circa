"""Locate the repository inputs and the YAML used by the optional UI and EDA."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config.yaml"
