"""
Test API Routes

Integration-style tests for the finalized mobile-compatible Flask endpoints.
"""

from __future__ import annotations

import json
import os
import sys
import uuid

import pytest

# Add backend API server to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend", "api-server"))


@pytest.fixture
def app():
    """Create test Flask application."""
    from app.main import create_app

    flask_app = create_app("testing")
    flask_app.config["TESTING"] = True
    return flask_app


@pytest.fixture
def client(app):
    """Create test client."""
    return app.test_client()


class TestHealthEndpoint:
    """Tests for health endpoint used by mobile app."""

    def test_health_check(self, client):
        response = client.get("/health")

        assert response.status_code == 200
        data = json.loads(response.data)
        assert data["status"] == "ok"
        assert data["service"] == "rtnai-mobile-compat"


class TestGraphWarmEndpoint:
    def test_graph_warm_async_accepted(self, client):
        response = client.post(
            "/graph/warm",
            data=json.dumps({"lat": 21.0077, "lng": 75.5626}),
            content_type="application/json",
        )
        assert response.status_code == 202
        data = json.loads(response.data)
        assert data.get("status") == "accepted"


class TestMapEndpoints:
    """Tests for geocoding and map helper endpoints."""

    def test_geocode_success(self, client):
        response = client.post(
            "/map/geocode",
            data=json.dumps({"query": "jalgaon bus stand"}),
            content_type="application/json",
        )

        assert response.status_code == 200
        data = json.loads(response.data)
        assert isinstance(data.get("results"), list)
        assert len(data["results"]) > 0

    def test_geocode_short_query_returns_empty(self, client):
        response = client.post(
            "/map/geocode",
            data=json.dumps({"query": "a"}),
            content_type="application/json",
        )

        assert response.status_code == 200
        data = json.loads(response.data)
        assert data["results"] == []

    def test_autocomplete_success(self, client):
        response = client.get("/map/autocomplete?query=jalgaon")

        assert response.status_code == 200
        data = json.loads(response.data)
        assert isinstance(data.get("results"), list)

    def test_reverse_geocode_success(self, client):
        response = client.post(
            "/map/reverse-geocode",
            data=json.dumps({"lat": 21.0077, "lng": 75.5626}),
            content_type="application/json",
        )

        assert response.status_code == 200
        data = json.loads(response.data)
        assert "formatted_address" in data
        assert "location" in data


class TestRouteEndpoint:
    """Tests for final route planning endpoint."""

    def test_route_plan_success(self, client):
        request_data = {
            "source": "21.0047,75.5619",
            "destination": "21.0077,75.5626",
            "stops": ["jalgaon bus stand"],
            "optimize": True,
            "alternatives": True,
        }

        response = client.post(
            "/route/plan",
            data=json.dumps(request_data),
            content_type="application/json",
        )

        assert response.status_code == 200
        data = json.loads(response.data)
        assert "ordered_stops" in data
        assert "options" in data
        assert len(data["options"]) >= 1

    def test_route_plan_missing_required_fields(self, client):
        response = client.post(
            "/route/plan",
            data=json.dumps({"source": "21.00,75.56"}),
            content_type="application/json",
        )

        assert response.status_code == 400


class TestAssistantEndpoints:
    """Tests for assistant planning and chat endpoints."""

    def test_assistant_plan_success(self, client):
        response = client.post(
            "/assistant/plan",
            data=json.dumps(
                {
                    "input": "From station to d-mart via bus stand",
                    "source": "21.0047,75.5619",
                }
            ),
            content_type="application/json",
        )

        assert response.status_code == 200
        data = json.loads(response.data)
        assert data.get("module") == "navigation_assistant"
        assert "destination" in data
        route = data.get("route") or {}
        assert "options" in route
        assert len(route["options"]) >= 1

    def test_assistant_chat_success(self, client):
        response = client.post(
            "/assistant/chat",
            data=json.dumps({"query": "enable traffic"}),
            content_type="application/json",
        )

        assert response.status_code == 200
        data = json.loads(response.data)
        ui_cfg = data.get("ui_config", {})
        assert ui_cfg.get("active_map_mode") == "traffic"


class TestSavedLocationsEndpoints:
    """Tests for saved location CRUD endpoints."""

    def test_saved_location_crud(self, client):
        unique_name = f"Home-{uuid.uuid4().hex[:8]}"

        create_response = client.post(
            "/saved",
            data=json.dumps(
                {
                    "name": unique_name,
                    "lat": 21.01,
                    "lng": 75.56,
                    "category": "Favorite",
                }
            ),
            content_type="application/json",
        )

        assert create_response.status_code == 200
        created = json.loads(create_response.data)
        location_id = created["id"]

        list_response = client.get("/saved")
        assert list_response.status_code == 200
        listed = json.loads(list_response.data)
        assert any(item.get("id") == location_id for item in listed)

        patch_response = client.patch(
            f"/saved/{location_id}",
            data=json.dumps({"category": "Work"}),
            content_type="application/json",
        )
        assert patch_response.status_code == 200
        patched = json.loads(patch_response.data)
        assert patched["category"] == "Work"

        delete_response = client.delete(f"/saved/{location_id}")
        assert delete_response.status_code == 200
        deleted = json.loads(delete_response.data)
        assert deleted["deleted"] is True


class TestErrorHandling:
    """Tests for common API error behavior."""

    def test_not_found(self, client):
        response = client.get("/nonexistent-endpoint")
        assert response.status_code == 404

    def test_method_not_allowed(self, client):
        response = client.get("/route/plan")
        assert response.status_code == 405


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
