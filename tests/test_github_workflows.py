import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS_DIR = REPO_ROOT / ".github" / "workflows"


def test_polisen_github_action_workflow():
    workflow_path = WORKFLOWS_DIR / "polisen_fetcher.yml"
    assert workflow_path.exists(), "Missing .github/workflows/polisen_fetcher.yml"
    content = workflow_path.read_text(encoding="utf-8")

    assert 'cron: "0 */2 * * *"' in content
    assert "workflow_dispatch:" in content
    assert "group: lakehouse-data-ingestion" in content
    assert "python ingestion/polisen_fetcher.py" in content
    assert "git add data/polisen/ data/ingestion_metadata.db" in content


def test_smhi_forecast_github_action_workflow():
    workflow_path = WORKFLOWS_DIR / "smhi_forecast_fetcher.yml"
    assert workflow_path.exists(), "Missing .github/workflows/smhi_forecast_fetcher.yml"
    content = workflow_path.read_text(encoding="utf-8")

    assert 'cron: "0 */3 * * *"' in content
    assert "workflow_dispatch:" in content
    assert "group: lakehouse-data-ingestion" in content
    assert "python ingestion/smhi_forecast_fetcher.py" in content
    assert "python ingestion/trafikverket_fetcher.py" in content
    assert "git add data/smhi/forecasts/ data/ingestion_metadata.db" in content
    assert "data/trafikverket/" in content


def test_unregister_local_tasks_script_exists():
    script_path = REPO_ROOT / "scripts" / "unregister_local_tasks.ps1"
    assert script_path.exists(), "Missing scripts/unregister_local_tasks.ps1"
    content = script_path.read_text(encoding="utf-8")

    for task_name in ("PolisenDataFetcher", "SMHIForecastFetcher", "Polisen Ingestion Daemon"):
        assert task_name in content
    assert "Unregister-ScheduledTask" in content
    assert "Stop-ScheduledTask" in content


def test_daily_pipeline_github_action_workflow():
    workflow_path = WORKFLOWS_DIR / "daily_pipeline.yml"
    assert workflow_path.exists(), "Missing .github/workflows/daily_pipeline.yml"
    content = workflow_path.read_text(encoding="utf-8")

    assert 'cron: "30 5 * * *"' in content
    assert "workflow_dispatch:" in content
    assert "group: lakehouse-data-ingestion" in content
    assert "dbt seed --profiles-dir ." in content
    assert "dbt run --profiles-dir ." in content
    assert "python -m models.train_predictor" in content
    assert "python -m models.inference" in content
    assert "python -m visualization.export_static_map" in content
    assert "docs/index.html docs/manifest.json" in content
    assert "if [ ! -f data/calendar/swedish_calendar_county.parquet ]" in content
    assert "git pull --rebase --autostash" in content


def test_ci_github_action_workflow():
    workflow_path = WORKFLOWS_DIR / "ci.yml"
    assert workflow_path.exists(), "Missing .github/workflows/ci.yml"
    content = workflow_path.read_text(encoding="utf-8")

    assert "dbt seed --profiles-dir ." in content
    assert "dbt run --profiles-dir ." in content
    assert "dbt test --profiles-dir ." in content
    assert "python -m pytest tests -q" in content
