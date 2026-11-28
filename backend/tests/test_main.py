
from fastapi.testclient import TestClient

import main


# =====================================================
# APPLICATION METADATA
# =====================================================

def test_application_metadata():
    assert main.app.title == "GapFinder AI"

    assert main.app.description == (
        "AI-powered diagnostic study assistant"
    )

    assert main.app.version == "1.0.0"


# =====================================================
# ROOT AND HEALTH ENDPOINTS
# =====================================================

def test_home_endpoint(monkeypatch):
    monkeypatch.setattr(main, "init_db", lambda: None)

    with TestClient(main.app) as client:
        response = client.get("/")

    assert response.status_code == 200

    assert response.json() == {
        "message": "GapFinder AI API is running",
        "status": "healthy",
    }


def test_health_endpoint(monkeypatch):
    monkeypatch.setattr(main, "init_db", lambda: None)

    with TestClient(main.app) as client:
        response = client.get("/health")

    assert response.status_code == 200

    assert response.json() == {
        "status": "ok"
    }


# =====================================================
# DATABASE STARTUP
# =====================================================

def test_startup_initializes_database(monkeypatch):
    calls = []

    monkeypatch.setattr(
        main,
        "init_db",
        lambda: calls.append("initialized"),
    )

    with TestClient(main.app):
        pass

    assert calls == ["initialized"]


# =====================================================
# API ROUTER REGISTRATION
# =====================================================

def test_all_api_routers_are_registered():
    registered_paths = set(
        main.app.openapi()["paths"]
    )

    expected_paths = {
        "/documents/upload",
        "/documents/search",
        "/topics/",
        "/topics/generate",
        "/quiz/generate",
        "/quiz/submit",
        "/quiz/history",
        "/quiz/analysis",
    }

    assert expected_paths.issubset(registered_paths)


# =====================================================
# CORS CONFIGURATION
# =====================================================

def test_cors_allows_frontend_origin(monkeypatch):
    monkeypatch.setattr(main, "init_db", lambda: None)

    with TestClient(main.app) as client:
        response = client.options(
            "/health",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
            },
        )

    assert response.status_code == 200

    assert response.headers[
        "access-control-allow-origin"
    ] == "http://localhost:5173"


def test_cors_rejects_unconfigured_origin(monkeypatch):
    monkeypatch.setattr(main, "init_db", lambda: None)

    with TestClient(main.app) as client:
        response = client.options(
            "/health",
            headers={
                "Origin": "http://example.com",
                "Access-Control-Request-Method": "GET",
            },
        )

    assert (
        "access-control-allow-origin"
        not in response.headers
    )
