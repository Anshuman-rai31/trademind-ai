"""Tests for the regime detection API routes."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from trademind.api.main import app

client = TestClient(app)


class TestRegimeFit:
    def test_missing_symbol_404(self) -> None:
        resp = client.post(
            "/api/regime/fit",
            json={"symbol": "NOPE", "method": "kmeans", "n_clusters": 3},
        )
        assert resp.status_code == 404

    def test_fit_kmeans_returns_timeline(self) -> None:
        client.post(
            "/api/data/ingest/synthetic",
            json={"symbol": "RGKM", "n_bars": 300, "seed": 42},
        )
        resp = client.post(
            "/api/regime/fit",
            json={"symbol": "RGKM", "method": "kmeans", "n_clusters": 3},
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["symbol"] == "RGKM"
        assert data["method"] == "kmeans"
        assert data["n_bars"] > 0
        assert isinstance(data["timeline"], list)
        assert len(data["timeline"]) > 0
        # Each point has timestamp + label.
        for point in data["timeline"][:5]:
            assert "timestamp" in point
            assert "label" in point

    def test_fit_hmm_returns_timeline(self) -> None:
        client.post(
            "/api/data/ingest/synthetic",
            json={"symbol": "RGHMM", "n_bars": 300, "seed": 5},
        )
        resp = client.post(
            "/api/regime/fit",
            json={"symbol": "RGHMM", "method": "hmm", "n_clusters": 3},
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["method"] == "hmm"
        assert "cluster_stats" in data

    def test_fit_idempotent(self) -> None:
        """Fitting twice on the same symbol+method should succeed (upsert)."""
        client.post(
            "/api/data/ingest/synthetic",
            json={"symbol": "RGIDEM", "n_bars": 300, "seed": 7},
        )
        for _ in range(2):
            resp = client.post(
                "/api/regime/fit",
                json={"symbol": "RGIDEM", "method": "kmeans", "n_clusters": 3},
            )
            assert resp.status_code == 200

    def test_cluster_stats_non_empty(self) -> None:
        client.post(
            "/api/data/ingest/synthetic",
            json={"symbol": "RGSTAT", "n_bars": 300, "seed": 9},
        )
        resp = client.post(
            "/api/regime/fit",
            json={"symbol": "RGSTAT", "method": "kmeans", "n_clusters": 3},
        )
        assert resp.status_code == 200
        stats = resp.json()["cluster_stats"]
        assert len(stats) > 0
        # Each entry should have descriptive stats.
        for label, s in stats.items():
            assert "count" in s
            assert "mean_return" in s
            assert "mean_vol" in s


class TestRegimeTimeline:
    def test_missing_symbol_404(self) -> None:
        resp = client.get("/api/regime/NOPE/timeline?method=kmeans")
        assert resp.status_code == 404

    def test_timeline_after_fit(self) -> None:
        client.post(
            "/api/data/ingest/synthetic",
            json={"symbol": "RGTL", "n_bars": 300, "seed": 11},
        )
        client.post(
            "/api/regime/fit",
            json={"symbol": "RGTL", "method": "kmeans", "n_clusters": 3},
        )
        resp = client.get("/api/regime/RGTL/timeline?method=kmeans")
        assert resp.status_code == 200
        data = resp.json()
        assert data["n_bars"] > 0
        assert len(data["timeline"]) > 0

    def test_range_filter(self) -> None:
        client.post(
            "/api/data/ingest/synthetic",
            json={"symbol": "RGRANGE", "n_bars": 300, "seed": 12},
        )
        fit_resp = client.post(
            "/api/regime/fit",
            json={"symbol": "RGRANGE", "method": "kmeans", "n_clusters": 3},
        )
        assert fit_resp.status_code == 200
        tl = fit_resp.json()["timeline"]
        if len(tl) < 5:
            pytest.skip("Not enough bars for range test")
        start = tl[5]["timestamp"]
        end = tl[10]["timestamp"]
        resp = client.get(
            f"/api/regime/RGRANGE/timeline/range?method=kmeans&start={start}&end={end}"
        )
        assert resp.status_code == 200
        sliced = resp.json()["timeline"]
        assert all(start <= p["timestamp"] <= end for p in sliced)


class TestRegimeCurrent:
    def test_current_regime_after_fit(self) -> None:
        client.post(
            "/api/data/ingest/synthetic",
            json={"symbol": "RGCUR", "n_bars": 300, "seed": 13},
        )
        client.post(
            "/api/regime/fit",
            json={"symbol": "RGCUR", "method": "hmm", "n_clusters": 3},
        )
        resp = client.get("/api/regime/RGCUR/current?method=hmm")
        assert resp.status_code == 200
        data = resp.json()
        assert "label" in data
        assert "timestamp" in data

    def test_current_missing_symbol_404(self) -> None:
        resp = client.get("/api/regime/NOPE999/current?method=hmm")
        assert resp.status_code == 404
