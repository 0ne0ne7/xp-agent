import json
import tempfile
from pathlib import Path
import pytest
from xpagent.storage import LocalBackend
from xpagent.models.brief import ExperimentBrief


@pytest.fixture
def backend(tmp_path):
    return LocalBackend(base_dir=tmp_path)


def test_save_and_load_brief(backend):
    brief = ExperimentBrief(
        exp_id="exp_001",
        hypothesis="test hypothesis",
        primary_metric="conversion_rate",
        guardrail_metrics=["arpu"],
        mde=0.05,
        sample_size_per_variant=10000,
        estimated_runtime_days=14,
    )
    backend.save_brief(brief)
    loaded = backend.load_brief("exp_001")
    assert loaded.exp_id == "exp_001"
    assert loaded.primary_metric == "conversion_rate"


def test_save_and_load_json(backend):
    backend.save_json("exp_001", "analysis_report.json", {"status": "VALID"})
    data = backend.load_json("exp_001", "analysis_report.json")
    assert data["status"] == "VALID"


def test_save_health_report(backend):
    backend.save_json("exp_001", "health_reports/2026-05-25.json", {"overall_status": "GREEN"})
    data = backend.load_json("exp_001", "health_reports/2026-05-25.json")
    assert data["overall_status"] == "GREEN"


def test_exp_path_creates_dirs(backend, tmp_path):
    backend.save_json("exp_new", "health_reports/2026-05-25.json", {"x": 1})
    assert (tmp_path / "experiments" / "exp_new" / "health_reports" / "2026-05-25.json").exists()
