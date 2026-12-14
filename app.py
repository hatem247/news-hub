import os
import secrets
from datetime import datetime, timezone
from urllib.parse import urlsplit
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, abort
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash, check_password_hash
from database import init_db, get_db
from news_service import fetch_news, SAMPLE_NEWS, get_cached_article
from analytics import build_analytics

load_dotenv()
app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY") or secrets.token_hex(32)
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "0") == "1",
)
app.config["NEWS_API_KEY"] = os.getenv("CURRENTS_API_KEY", "")
init_db()


def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


@app.before_request
def protect_post_requests():
    if request.method == "POST":
        submitted = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
        expected = session.get("csrf_token", "")
        if not expected or not submitted or not secrets.compare_digest(submitted, expected):
            abort(400)


@app.context_processor
def inject_csrf():
    return {"csrf_token": csrf_token}

CATEGORIES = {
    "general": {"en": "Top Stories", "ar": "أهم الأخبار"},
    "world": {"en": "World", "ar": "العالم"},
    "nation": {"en": "Egypt", "ar": "مصر"},
    "business": {"en": "Business", "ar": "الاقتصاد"},
    "technology": {"en": "Technology", "ar": "التكنولوجيا"},
    "sports": {"en": "Sports", "ar": "الرياضة"},
    "health": {"en": "Health", "ar": "الصحة"},
    "science": {"en": "Science", "ar": "العلوم"},
}

def safe_return_url(default_endpoint="index"):
    """Only redirect to a relative URL or this application's own host."""
    target = request.referrer or url_for(default_endpoint)
    parsed = urlsplit(target)
    if parsed.scheme and parsed.scheme not in ("http", "https"):
        return url_for(default_endpoint)
    if parsed.netloc and parsed.netloc != request.host:
        return url_for(default_endpoint)
    return target


def lang():
    return session.get("lang", "en")

def t(en, ar):
    return ar if lang() == "ar" else en

@app.context_processor
def inject_globals():
    return {"lang": lang(), "is_rtl": lang() == "ar", "categories": CATEGORIES,
            "current_user": session.get("user"), "t": t}

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user"):
            flash(t("Please sign in first.", "يرجى تسجيل الدخول أولاً."), "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if session.get("role") != "admin":
            flash(t("Admin access required.", "هذه الصفحة للمسؤول فقط."), "warning")
            return redirect(url_for("index"))
        return fn(*args, **kwargs)
    return wrapper

def article_by_id(article_id):
    db = get_db()
    row = db.execute("SELECT * FROM articles WHERE id = ?", (article_id,)).fetchone()
    db.close()
    return dict(row) if row else None

def all_news(query=None, category=None, language=None):
    api_key = app.config["NEWS_API_KEY"]
    if api_key:
        try:
            return fetch_news(api_key, query=query, category=category, language=language or lang())
        except Exception as exc:
            app.logger.warning("News API unavailable: %s", exc)
    # Use stored articles first, then clearly-labelled demo fallback.
    db = get_db()
    sql = "SELECT * FROM articles"
    params = []
    clauses = []
    if category and category in CATEGORIES:
        clauses.append("category = ?")
        params.append(category)
    if query:
        clauses.append("(title_en LIKE ? OR title_ar LIKE ? OR description_en LIKE ? OR description_ar LIKE ?)")
        params.extend([f"%{query}%"] * 4)
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY published_at DESC LIMIT 40"
    rows = [dict(r) for r in db.execute(sql, params).fetchall()]
    db.close()
    if rows:
        return rows
    demo = [dict(x) for x in SAMPLE_NEWS if (not category or x["category"] == category)]
    if query:
        needle = query.casefold()
        demo = [x for x in demo if needle in " ".join(str(x.get(k, "")) for k in
                ("title", "title_en", "title_ar", "description", "description_en", "description_ar")).casefold()]
    return demo

@app.route("/")
def index():
    news = all_news(language=lang())
    return render_template("index.html", news=news, page_title=t("Latest News", "آخر الأخبار"))

@app.route("/language/<code>")
def change_language(code):
    if code in ("en", "ar"):
        session["lang"] = code
    return redirect(safe_return_url())

@app.route("/category/<category>")
def category(category):
    if category not in CATEGORIES:
        return redirect(url_for("index"))
    news = all_news(category=category, language=lang())
    return render_template("category.html", news=news, category=category,
                           page_title=CATEGORIES[category][lang()])

@app.route("/search")
def search():
    q = request.args.get("q", "").strip()
    news = all_news(query=q, language=lang()) if q else []
    return render_template("search.html", news=news, q=q,
                           page_title=t("Search", "بحث"))

@app.route("/article/<article_id>")
def article(article_id):
    item = article_by_id(article_id)
    if not item:
        # API articles are cached after a successful feed/search request.
        item = get_cached_article(article_id)
    if not item:
        item = next((x for x in SAMPLE_NEWS if x["id"] == article_id), None)
    if not item:
        flash(t("Article not found.", "الخبر غير موجود."), "warning")
        return redirect(url_for("index"))
    if item.get("id") and str(item["id"]).isdigit():
        db = get_db()
        db.execute("UPDATE articles SET views = views + 1 WHERE id = ?", (item["id"],))
        db.commit()
        db.close()
    return render_template("article.html", article=item, page_title=item.get("title_" + lang()) or item.get("title"))

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if (not username or len(username) > 80 or not email or len(email) > 254
                or email.count("@") != 1 or email.startswith("@") or email.endswith("@")
                or len(password) < 8):
            flash(t("Enter a valid username and email. Password must be at least 8 characters.",
                    "أدخل اسم مستخدم وبريداً صحيحاً، ويجب ألا تقل كلمة المرور عن 8 أحرف."), "danger")
        else:
            db = get_db()
            try:
                db.execute("INSERT INTO users(username,email,password_hash) VALUES(?,?,?)",
                           (username, email, generate_password_hash(password)))
                db.commit()
                flash(t("Account created. Please sign in.", "تم إنشاء الحساب. سجل الدخول الآن."), "success")
                return redirect(url_for("login"))
            except Exception:
                flash(t("Email is already registered.", "البريد الإلكتروني مسجل بالفعل."), "danger")
            finally:
                db.close()
    return render_template("auth.html", mode="register", page_title=t("Create account", "إنشاء حساب"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        db.close()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user"] = user["username"]
            session["user_id"] = user["id"]
            session["role"] = user["role"]
            return redirect(url_for("admin") if user["role"] == "admin" else url_for("index"))
        flash(t("Incorrect email or password.", "البريد الإلكتروني أو كلمة المرور غير صحيحة."), "danger")
    return render_template("auth.html", mode="login", page_title=t("Sign in", "تسجيل الدخول"))

@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/favorites")
@login_required
def favorites():
    db = get_db()
    rows = db.execute("""SELECT a.* FROM articles a JOIN favorites f ON a.id=f.article_id
                         WHERE f.user_id=? ORDER BY f.created_at DESC""",
                      (session["user_id"],)).fetchall()
    db.close()
    return render_template("favorites.html", news=[dict(r) for r in rows],
                           page_title=t("Saved stories", "الأخبار المحفوظة"))

@app.route("/favorite/<int:article_id>", methods=["POST"])
@login_required
def favorite(article_id):
    db = get_db()
    exists = db.execute("SELECT 1 FROM favorites WHERE user_id=? AND article_id=?",
                        (session["user_id"], article_id)).fetchone()
    if exists:
        db.execute("DELETE FROM favorites WHERE user_id=? AND article_id=?",
                   (session["user_id"], article_id))
    else:
        db.execute("INSERT OR IGNORE INTO favorites(user_id,article_id) VALUES(?,?)",
                   (session["user_id"], article_id))
    db.commit()
    db.close()
    return redirect(safe_return_url())

@app.route("/dashboard")
@admin_required
def admin():
    db = get_db()
    total = db.execute("SELECT COUNT(*) n FROM articles").fetchone()["n"]
    users = db.execute("SELECT COUNT(*) n FROM users").fetchone()["n"]
    views = db.execute("SELECT COALESCE(SUM(views),0) n FROM articles").fetchone()["n"]
    rows = [dict(r) for r in db.execute("SELECT * FROM articles ORDER BY id DESC LIMIT 8").fetchall()]
    db.close()
    stats = build_analytics()
    return render_template("dashboard.html", total=total, users=users, views=views,
                           latest=rows, stats=stats, page_title=t("Analytics dashboard", "لوحة التحليلات"))

@app.route("/admin/add", methods=["POST"])
@admin_required
def add_article():
    form = request.form
    title_en = (form.get("title_en") or "").strip()
    title_ar = (form.get("title_ar") or "").strip()
    description_en = (form.get("description_en") or "").strip()
    description_ar = (form.get("description_ar") or "").strip()
    category_value = (form.get("category") or "general").strip()
    image_url = (form.get("image_url") or "").strip()
    article_url = (form.get("url") or "").strip()
    if (not all((title_en, title_ar, description_en, description_ar))
            or category_value not in CATEGORIES
            or (image_url and not image_url.startswith(("https://", "http://")))
            or (article_url and not article_url.startswith(("https://", "http://")))):
        flash(t("Please provide valid article details and HTTP(S) URLs.",
                "يرجى إدخال بيانات صحيحة وروابط تبدأ بـ HTTP أو HTTPS."), "danger")
        return redirect(url_for("admin"))
    db = get_db()
    db.execute("""INSERT INTO articles(title_en,title_ar,description_en,description_ar,category,
                  image_url,source,url,published_at) VALUES(?,?,?,?,?,?,?,?,?)""",
               (title_en, title_ar, description_en, description_ar, category_value, image_url,
                (form.get("source") or "NEWS HUB").strip()[:120], article_url or "#",
                datetime.now(timezone.utc).isoformat()))
    db.commit()
    db.close()
    flash(t("Article added.", "تمت إضافة الخبر."), "success")
    return redirect(url_for("admin"))

@app.route("/admin/delete/<int:article_id>", methods=["POST"])
@admin_required
def delete_article(article_id):
    db = get_db()
    db.execute("DELETE FROM favorites WHERE article_id=?", (article_id,))
    db.execute("DELETE FROM articles WHERE id=?", (article_id,))
    db.commit()
    db.close()
    flash(t("Article deleted.", "تم حذف الخبر."), "success")
    return redirect(url_for("admin"))

@app.route("/api/news")
def api_news():
    requested_category = request.args.get("category")
    if requested_category and requested_category not in CATEGORIES:
        return jsonify({"error": "Invalid category"}), 400
    requested_language = request.args.get("lang", lang())
    if requested_language not in ("en", "ar"):
        return jsonify({"error": "Invalid language"}), 400
    query = (request.args.get("q") or "").strip()[:200]
    return jsonify(all_news(query=query, category=requested_category,
                            language=requested_language))

if __name__ == "__main__":
    app.run(debug=False)
