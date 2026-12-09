"""Locations of pilot fixtures and release files, relative to the repository."""
from pathlib import Path

from preference_expiry import runtime

PILOT = Path(__file__).resolve().parent
RUNTIME = Path(runtime.__file__).resolve().parent
ROOT = PILOT.parents[1]
PREDICTIONS = ROOT / "data/pilot/predictions"
NEW_PREDICTIONS = PILOT / "outputs"
OUTPUT = ROOT / "reproduced/pilot"


def prediction_directory(run_id):
    """Resolve a recorded run or a locally generated run with a new identifier."""
    recorded = PREDICTIONS / run_id
    return recorded if recorded.is_dir() else NEW_PREDICTIONS / run_id


def recorded_runtime_file(name):
    """Source used for the archived pilot generations."""
    archived = RUNTIME / "provenance" / name
    return archived if archived.is_file() else RUNTIME / name
