from __future__ import annotations
import json
from pathlib import Path
from xpagent.models.brief import ExperimentBrief


class LocalBackend:
    def __init__(self, base_dir: Path | str | None = None):
        if base_dir is None:
            self.base_dir = Path(__file__).parent.parent / "experiments"
        else:
            self.base_dir = Path(base_dir) / "experiments"

    def _exp_path(self, exp_id: str) -> Path:
        path = self.base_dir / exp_id
        path.mkdir(parents=True, exist_ok=True)
        return path

    def save_brief(self, brief: ExperimentBrief) -> None:
        path = self._exp_path(brief.exp_id) / "brief.json"
        path.write_text(brief.model_dump_json(indent=2))

    def load_brief(self, exp_id: str) -> ExperimentBrief:
        path = self._exp_path(exp_id) / "brief.json"
        return ExperimentBrief.model_validate_json(path.read_text())

    def save_json(self, exp_id: str, filename: str, data: dict) -> None:
        file_path = self._exp_path(exp_id) / filename
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(json.dumps(data, indent=2, default=str))

    def load_json(self, exp_id: str, filename: str) -> dict:
        path = self._exp_path(exp_id) / filename
        return json.loads(path.read_text())
