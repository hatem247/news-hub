import os
import sqlite3
from pathlib import Path
from werkzeug.security import generate_password_hash

DB_PATH = Path(os.getenv("NEWS_HUB_DB_PATH", Path(__file__).with_name("news_hub.db"))).expanduser()

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    db = get_db()
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'user',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS articles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title_en TEXT, title_ar TEXT,
        description_en TEXT, description_ar TEXT,
        category TEXT DEFAULT 'general',
        image_url TEXT, source TEXT, url TEXT,
        published_at TEXT DEFAULT CURRENT_TIMESTAMP,
        views INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS favorites (
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        article_id INTEGER NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(user_id, article_id)
    );
    """)
    # Local demo administrator; change password before presenting publicly.
    admin = db.execute("SELECT id FROM users WHERE email='admin@newshub.local'").fetchone()
    if not admin:
        db.execute("INSERT INTO users(username,email,password_hash,role) VALUES(?,?,?,?)",
                   ("Administrator", "admin@newshub.local",
                    generate_password_hash(os.getenv("ADMIN_PASSWORD", "Admin123!")), "admin"))
    db.commit()
    db.close()
