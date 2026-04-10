"""Load the known planetary moon catalog from the downloaded JPL tables.

The simulation folder includes local copies of two official JPL Solar System
Dynamics tables:
- mean orbital elements
- physical parameters

This module parses those HTML files and returns a compact moon catalog for the
planetary systems from Earth through Neptune. Pluto is intentionally excluded
because the project currently models only the eight major planets.
"""

from __future__ import annotations

from functools import lru_cache
import html
from pathlib import Path
import re

from constants import G


ALLOWED_PARENTS = ("Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
ELEMENTS_PATH = Path(__file__).resolve().parent / "jpl_satellite_mean_elements.html"
PHYSICAL_PATH = Path(__file__).resolve().parent / "jpl_satellite_physical_parameters.html"


def clean_html_cell(cell_html: str) -> str:
    """Strip tags and normalize whitespace from one table cell."""
    text = re.sub(r"<br\s*/?>", " ", cell_html)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    text = text.replace("\xa0", " ")
    return re.sub(r"\s+", " ", text).strip()


def parse_first_float(text: str) -> float | None:
    """Return the first floating-point value found in a cell, if any."""
    match = re.search(r"[-+]?\d+(?:\.\d+)?(?:[Ee][+-]?\d+)?", text)
    if match is None:
        return None
    return float(match.group(0))


def iter_section_rows(document_text: str) -> dict[str, list[list[str]]]:
    """Return cleaned table rows grouped by the parent planet heading."""
    heading_pattern = re.compile(r'<h3 class="panel-title">Satellites of ([A-Za-z]+)</h3>', re.S)
    heading_matches = list(heading_pattern.finditer(document_text))
    grouped_rows: dict[str, list[list[str]]] = {}

    for index, match in enumerate(heading_matches):
        parent_name = match.group(1)
        if parent_name not in ALLOWED_PARENTS:
            continue

        start = match.end()
        end = heading_matches[index + 1].start() if index + 1 < len(heading_matches) else len(document_text)
        section_text = document_text[start:end]
        rows = re.findall(r"<tr>(.*?)</tr>", section_text, re.S)

        cleaned_rows: list[list[str]] = []
        for row_html in rows:
            cells = [clean_html_cell(cell_html) for cell_html in re.findall(r"<td[^>]*>(.*?)</td>", row_html, re.S)]
            if cells:
                cleaned_rows.append(cells)

        grouped_rows[parent_name] = cleaned_rows

    return grouped_rows


def load_mean_elements() -> dict[str, dict[str, float | str | bool]]:
    """Parse the JPL mean-elements table and return orbital moon data."""
    document_text = ELEMENTS_PATH.read_text(encoding="utf-8")
    grouped_rows = iter_section_rows(document_text)
    mean_elements: dict[str, dict[str, float | str | bool]] = {}

    for parent_name, rows in grouped_rows.items():
        for cells in rows:
            if len(cells) < 7:
                continue

            moon_name = cells[0]
            semi_major_axis_km = parse_first_float(cells[2])
            mean_anomaly_deg = parse_first_float(cells[5])
            inclination_deg = parse_first_float(cells[6])
            if semi_major_axis_km is None:
                continue

            mean_elements[moon_name] = {
                "name": moon_name,
                "parent_name": parent_name,
                "orbital_radius_m": semi_major_axis_km * 1000.0,
                "phase_degrees": mean_anomaly_deg if mean_anomaly_deg is not None else 0.0,
                "is_retrograde": bool(inclination_deg is not None and inclination_deg > 90.0),
            }

    return mean_elements


def load_physical_parameters() -> dict[str, dict[str, float]]:
    """Parse the JPL physical-parameters table for moon mass/radius data."""
    document_text = PHYSICAL_PATH.read_text(encoding="utf-8")
    grouped_rows = iter_section_rows(document_text)
    physical_parameters: dict[str, dict[str, float]] = {}

    for rows in grouped_rows.values():
        for cells in rows:
            if len(cells) < 3:
                continue

            moon_name = cells[0]
            gm_km3_s2 = parse_first_float(cells[1])
            mean_radius_km = parse_first_float(cells[2])

            mass_kg = 0.0
            if gm_km3_s2 is not None:
                mass_kg = gm_km3_s2 * 1.0e9 / G

            radius_m = 0.0
            if mean_radius_km is not None:
                radius_m = mean_radius_km * 1000.0

            physical_parameters[moon_name] = {
                "mass_kg": mass_kg,
                "radius_m": radius_m,
            }

    return physical_parameters


@lru_cache(maxsize=1)
def load_planetary_moon_catalog() -> list[dict[str, float | str | bool]]:
    """Return the known moon list for the modeled planets.

    Each item contains:
    - name
    - parent_name
    - orbital_radius_m
    - phase_degrees
    - is_retrograde
    - mass_kg
    - radius_m
    """
    if not ELEMENTS_PATH.exists():
        raise FileNotFoundError(f"Missing JPL mean-elements table: {ELEMENTS_PATH}")

    mean_elements = load_mean_elements()
    physical_parameters = load_physical_parameters() if PHYSICAL_PATH.exists() else {}
    catalog: list[dict[str, float | str | bool]] = []

    for moon_name in sorted(mean_elements, key=lambda name: (mean_elements[name]["parent_name"], name)):
        item = dict(mean_elements[moon_name])
        item.update(physical_parameters.get(moon_name, {"mass_kg": 0.0, "radius_m": 0.0}))
        catalog.append(item)

    return catalog
