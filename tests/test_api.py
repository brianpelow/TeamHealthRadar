"""Tests for TeamHealthRadar FastAPI endpoints."""

import pytest
from fastapi.testclient import TestClient

from teamhealth.api import main
from teamhealth.api.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_github_token(monkeypatch: pytest.MonkeyPatch) -> None:
    """Run the API on the labeled sample path regardless of the test environment."""
    monkeypatch.setattr(main.config, "github_token", "")


def test_sample_data_is_labeled() -> None:
    data = client.get("/teams/payments-team/score").json()
    assert data["source"] == "sample"


def test_github_failure_returns_502(monkeypatch: pytest.MonkeyPatch) -> None:
    from teamhealth.collectors.github import CollectorError, GitHubCollector

    def boom(self, repos, lookback_days=30):
        raise CollectorError("GitHub returned 404 for /repos/org/payments-service")

    monkeypatch.setattr(main.config, "github_token", "t")
    monkeypatch.setattr(GitHubCollector, "collect_dora", boom)
    response = client.get("/teams/payments-team/score")
    assert response.status_code == 502
    assert "404" in response.json()["detail"]


def test_health_endpoint() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["version"] == "0.2.0"


def test_list_teams_endpoint() -> None:
    response = client.get("/teams")
    assert response.status_code == 200
    data = response.json()
    assert "teams" in data
    assert len(data["teams"]) == 3


def test_get_team_score_valid() -> None:
    response = client.get("/teams/payments-team/score")
    assert response.status_code == 200
    data = response.json()
    assert data["team"] == "payments-team"
    assert 0 <= data["score"] <= 100
    assert data["band"] in ("elite", "high", "medium", "low")


def test_get_team_score_not_found() -> None:
    response = client.get("/teams/nonexistent-team/score")
    assert response.status_code == 404


def test_get_team_metrics_valid() -> None:
    response = client.get("/teams/payments-team/metrics")
    assert response.status_code == 200
    data = response.json()
    assert "dora" in data
    assert "space" in data
    assert "dora_bands" in data


def test_get_benchmarks() -> None:
    response = client.get("/benchmarks")
    assert response.status_code == 200
    data = response.json()
    assert "bands" in data
    assert len(data["bands"]) == 4
