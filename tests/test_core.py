"""Unit tests for database, news normalization, and analytics."""
import importlib
from pathlib import Path

import pytest


@pytest.fixture()
def isolated_db(tmp_path, monkeypatch):
    db_path = tmp_path / "test_news_hub.sqlite3"
    monkeypatch.setenv("NEWS_HUB_DB_PATH", str(db_path))
    # This sandbox lacks Flask/Werkzeug. When running the full suite in a
    # normal environment, use the real Werkzeug password hashing functions.
    import importlib.util
    if importlib.util.find_spec("werkzeug") is None:
        import sys, types, hashlib
        security = types.ModuleType("werkzeug.security")
        security.generate_password_hash = lambda value: "testhash$" + hashlib.sha256(value.encode()).hexdigest()
        werkzeug = types.ModuleType("werkzeug")
        werkzeug.security = security
        monkeypatch.setitem(sys.modules, "werkzeug", werkzeug)
        monkeypatch.setitem(sys.modules, "werkzeug.security", security)
    import database
    import analytics
    importlib.reload(database)
    importlib.reload(analytics)
    database.init_db()
    yield database, analytics, db_path


def test_database_initializes_schema_and_demo_admin(isolated_db):
    database, _, db_path = isolated_db
    assert db_path.exists()
    conn = database.get_db()
    tables = {r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    admin = conn.execute("SELECT username, role, password_hash FROM users WHERE email=?",
                         ("admin@newshub.local",)).fetchone()
    conn.close()
    assert {"users", "articles", "favorites"}.issubset(tables)
    assert admin["role"] == "admin"
    assert admin["password_hash"] != "Admin123!"


def test_foreign_keys_and_favorite_uniqueness(isolated_db):
    database, _, _ = isolated_db
    conn = database.get_db()
    user_id = conn.execute("SELECT id FROM users WHERE email=?", ("admin@newshub.local",)).fetchone()["id"]
    article_id = conn.execute("INSERT INTO articles(title_en) VALUES(?)", ("Test",)).lastrowid
    conn.execute("INSERT INTO favorites(user_id, article_id) VALUES(?,?)", (user_id, article_id))
    with pytest.raises(Exception):
        conn.execute("INSERT INTO favorites(user_id, article_id) VALUES(?,?)", (user_id, article_id))
    conn.execute("DELETE FROM articles WHERE id=?", (article_id,))
    assert conn.execute("SELECT COUNT(*) n FROM favorites WHERE article_id=?", (article_id,)).fetchone()["n"] == 0
    conn.close()


def test_news_service_normalizes_and_caches_api_items(monkeypatch):
    import news_service

    class Response:
        def raise_for_status(self):
            pass
        def json(self):
            return {"news": [{"id": "abc", "title": "Title", "description": "Summary",
                              "category": ["technology"], "image": "https://example.com/a.jpg",
                              "author": "Publisher", "url": "https://example.com/story",
                              "published": "2026-12-01"}]}

    def fake_get(url, headers, params, timeout):
        assert headers["Authorization"] == "test-key"
        assert params["language"] == "en"
        return Response()

    monkeypatch.setattr(news_service.requests, "get", fake_get)
    news_service.NEWS_CACHE.clear()
    result = news_service.fetch_news("test-key", language="en")
    assert result[0]["id"] == "api-abc"
    assert result[0]["title_en"] == "Title"
    assert news_service.get_cached_article("api-abc")["url"] == "https://example.com/story"


def test_news_service_uses_search_endpoint_and_query(monkeypatch):
    import news_service
    captured = {}
    class Response:
        def raise_for_status(self): pass
        def json(self): return {"news": []}
    def fake_get(url, **kwargs):
        captured.update(url=url, **kwargs)
        return Response()
    monkeypatch.setattr(news_service.requests, "get", fake_get)
    news_service.fetch_news("key", query="climate", category="science", language="ar")
    assert captured["url"].endswith("/search")
    assert captured["params"]["keywords"] == "climate"
    assert captured["params"]["category"] == "science"


def test_analytics_handles_empty_and_populated_database(isolated_db):
    database, analytics, _ = isolated_db
    stats = analytics.build_analytics()
    assert stats["average"] >= 0
    assert Path(analytics.CHART_DIR, "categories.png").exists()
    conn = database.get_db()
    conn.execute("INSERT INTO articles(title_en, category, views, published_at) VALUES(?,?,?,?)",
                 ("A", "technology", 12, "2026-12-12"))
    conn.execute("INSERT INTO articles(title_en, category, views, published_at) VALUES(?,?,?,?)",
                 ("B", "technology", 8, "2026-12-12"))
    conn.commit(); conn.close()
    stats = analytics.build_analytics()
    assert stats["average"] == 10.0
    assert stats["maximum"] == 12
    assert stats["categories"]["technology"] == 2
