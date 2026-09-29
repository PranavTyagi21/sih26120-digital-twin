import json
from pathlib import Path
from typing import Any


DATA_FILE = Path(__file__).resolve().parents[2] / "data" / "wells.json"


def load_wells() -> list[dict[str, Any]]:
    with DATA_FILE.open(encoding="utf-8") as file:
        dataset = json.load(file)

    return dataset["wells"]


def get_well_by_id(well_id: str) -> dict[str, Any] | None:
    wells = load_wells()

    for well in wells:
        if well["well_id"] == well_id:
            return well

    return None


def get_all_wells() -> list[dict[str, Any]]:
    return load_wells()