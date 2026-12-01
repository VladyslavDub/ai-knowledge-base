import pytest


@pytest.fixture
def built_frontend(settings, tmp_path):
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text('<div id="root"></div><script src="/static/assets/app.js"></script>', "utf-8")
    settings.FRONTEND_DIST = dist
    return dist


@pytest.mark.parametrize("path", ["/", "/login", "/w/12", "/w/12/c/3"])
def test_app_routes_serve_index_html(client, built_frontend, path):
    response = client.get(path)
    assert response.status_code == 200
    assert b'<div id="root">' in response.content
    assert response["Cache-Control"] == "no-cache"


@pytest.mark.django_db
def test_api_routes_are_not_swallowed_by_the_app(client, built_frontend):
    assert client.get("/api/workspaces/").status_code == 401
    assert client.get("/api/does-not-exist/").status_code == 404
    assert b'<div id="root">' not in client.get("/api/does-not-exist/").content


def test_missing_build_explains_what_to_do(client, settings, tmp_path):
    settings.FRONTEND_DIST = tmp_path / "missing"
    response = client.get("/")
    assert response.status_code == 404
    assert b"npm run build" in response.content


def test_only_safe_methods(client, built_frontend):
    assert client.post("/login").status_code == 405


@pytest.mark.django_db
def test_health_check_needs_no_login(client):
    response = client.get("/api/health/")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
