"""Flask integration tests. Run with: pytest -q"""
import os
import re
import importlib
import pytest

pytest.importorskip("flask")


def _csrf(response):
    match = re.search(rb'name="csrf_token" value="([^"]+)"', response.data)
    assert match, "CSRF token missing from rendered form"
    return match.group(1).decode()


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("NEWS_HUB_DB_PATH", str(tmp_path / "integration.sqlite3"))
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-that-is-not-for-production")
    # Keep tests deterministic even when a developer has copied .env.example
    # to .env. load_dotenv() does not override an existing environment value,
    # so the app's test database will always seed this known test credential.
    monkeypatch.setenv("ADMIN_PASSWORD", "Admin123!")
    monkeypatch.setenv("CURRENTS_API_KEY", "")
    monkeypatch.setenv("COOKIE_SECURE", "0")
    import database, analytics
    importlib.reload(database)
    importlib.reload(analytics)
    import app as app_module
    importlib.reload(app_module)
    app_module.app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    with app_module.app.test_client() as test_client:
        yield test_client, app_module


def test_home_search_categories_and_api(client):
    c, _ = client
    assert c.get("/").status_code == 200
    assert c.get("/category/technology").status_code == 200
    assert c.get("/category/not-a-category").status_code == 302
    assert c.get("/search?q=technology").status_code == 200
    assert c.get("/api/news?lang=xx").status_code == 400
    assert c.get("/api/news?category=invalid").status_code == 400
    assert c.get("/api/news?lang=en").status_code == 200


def test_csrf_required_for_mutations(client):
    c, _ = client
    assert c.post("/logout").status_code == 400
    page = c.get("/login")
    assert c.post("/login", data={"email": "x", "password": "x"}).status_code == 400
    assert _csrf(page)


def test_registration_login_favorites_and_logout(client):
    c, app_module = client
    page = c.get("/register")
    token = _csrf(page)
    response = c.post("/register", data={"csrf_token": token, "username": "Tester",
                        "email": "tester@example.com", "password": "password123"}, follow_redirects=True)
    assert response.status_code == 200
    login_page = c.get("/login")
    token = _csrf(login_page)
    response = c.post("/login", data={"csrf_token": token, "email": "tester@example.com",
                     "password": "password123"}, follow_redirects=True)
    assert response.status_code == 200
    with c.session_transaction() as sess:
        assert sess["user"] == "Tester"
    db = app_module.get_db()
    article_id = db.execute("INSERT INTO articles(title_en) VALUES('Saved story')").lastrowid
    db.commit(); db.close()
    response = c.post(f"/favorite/{article_id}", data={"csrf_token": _csrf(c.get("/"))})
    assert response.status_code == 302
    assert c.get("/favorites").status_code == 200
    assert c.post("/logout", data={"csrf_token": _csrf(c.get("/"))}).status_code == 302


def test_admin_access_add_delete_and_dashboard(client):
    c, app_module = client
    assert c.get("/dashboard").status_code == 302
    login_page = c.get("/login")
    token = _csrf(login_page)
    login_response = c.post("/login", data={"csrf_token": token, "email": "admin@newshub.local",
                            "password": "Admin123!"})
    assert login_response.status_code == 302
    assert login_response.headers["Location"].endswith("/dashboard")
    assert c.get("/dashboard").status_code == 200
    dashboard = c.get("/dashboard")
    token = _csrf(dashboard)
    response = c.post("/admin/add", data={"csrf_token": token, "title_en": "Example",
        "title_ar": "مثال", "description_en": "Summary", "description_ar": "ملخص",
        "category": "technology", "url": "https://example.com"})
    assert response.status_code == 302
    db = app_module.get_db()
    article_id = db.execute("SELECT id FROM articles WHERE title_en='Example'").fetchone()["id"]
    db.close()
    dashboard = c.get("/dashboard")
    response = c.post(f"/admin/delete/{article_id}", data={"csrf_token": _csrf(dashboard)})
    assert response.status_code == 302
    assert c.get(f"/article/{article_id}").status_code == 302


def test_external_referrer_is_not_used_for_redirect(client):
    c, _ = client
    response = c.get("/language/ar", headers={"Referer": "https://attacker.example/phishing"})
    assert response.status_code == 302
    assert response.headers["Location"].startswith("/")


def test_admin_rejects_invalid_external_url_scheme(client):
    c, app_module = client
    token = _csrf(c.get("/login"))
    login_response = c.post("/login", data={"csrf_token": token, "email": "admin@newshub.local", "password": "Admin123!"})
    assert login_response.status_code == 302
    assert login_response.headers["Location"].endswith("/dashboard")
    response = c.post("/admin/add", data={"csrf_token": _csrf(c.get("/dashboard")),
        "title_en": "Bad", "title_ar": "سيئ", "description_en": "Summary", "description_ar": "ملخص",
        "category": "technology", "url": "javascript:alert(1)"})
    assert response.status_code == 302
    # get_db is a database helper imported by app.py, not a Flask app method.
    db = app_module.get_db()
    try:
        count = db.execute("SELECT COUNT(*) n FROM articles WHERE title_en='Bad'").fetchone()["n"]
        assert count == 0
    finally:
        db.close()
