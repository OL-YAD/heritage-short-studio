"""Heritage Short production pipeline package."""

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT_DIR / "schema" / "storyboard.schema.json"
STORYBOARD_PATH = ROOT_DIR / "storyboard.json"
OUTPUTS_DIR = ROOT_DIR / "outputs"
RUNS_LOG_PATH = ROOT_DIR / "runs.jsonl"


def rel_path(path: Path) -> str:
    """Return POSIX path relative to ROOT_DIR when inside repo, else full POSIX path."""
    try:
        return path.resolve().relative_to(ROOT_DIR.resolve()).as_posix()
    except ValueError:
        return path.as_posix()
