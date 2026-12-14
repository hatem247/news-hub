# NEWS HUB

A bilingual (English/Arabic) Flask news website with SQLite persistence, user accounts, favorites, an admin dashboard, Currents API integration, and data analytics using NumPy, Pandas, and Matplotlib.

This repository is the single consolidated project. The duplicate/alternate CSV-based news-site project has intentionally not been included.

## 1. Requirements

- Python 3.10 or newer (Python 3.11/3.12 recommended).
- pip.
- Internet access and a Currents API key for live news. The site can run without a key using its clearly labelled sample stories.

## 2. Install and run on Windows

Open PowerShell in the folder containing `app.py`:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and set a persistent secret key and a strong admin password. Add your Currents key if available:

```dotenv
SECRET_KEY=replace-this-with-a-long-random-secret
ADMIN_PASSWORD=Choose-A-Strong-Local-Password
CURRENTS_API_KEY=your_currents_api_key
COOKIE_SECURE=0
```

Generate a secret key with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Start the application:

```powershell
python app.py
```

Open <http://127.0.0.1:5000>.

## 3. Install and run on macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your SECRET_KEY, ADMIN_PASSWORD and optional CURRENTS_API_KEY
python app.py
```

## 4. Demo account

On the first database initialization, the application creates this local administrator if the account does not already exist:

- Email: `admin@newshub.local`
- Password: the value of `ADMIN_PASSWORD` at the first initialization. If it is not set, the local development fallback is `Admin123!`.

Set a unique `ADMIN_PASSWORD` in `.env` before the first run. If the database has already been created, changing this environment variable does not reset the existing password. To update the existing admin password without deleting users or articles, first set the desired value in `.env`, then run this from the project directory:

```powershell
python -c "from dotenv import load_dotenv; load_dotenv(); import os; from werkzeug.security import generate_password_hash; from database import get_db; db=get_db(); db.execute('UPDATE users SET password_hash=? WHERE email=?', (generate_password_hash(os.environ['ADMIN_PASSWORD']), 'admin@newshub.local')); db.commit(); print('Admin password updated:', db.total_changes > 0); db.close()"
```

The tests use a separate temporary database and a test-only password; they do not read or modify your real `news_hub.db`. Do not expose the demo credentials or the development server to the public internet.

## 5. Main features and usage examples

1. **Browse news:** open `/` and select a category from the navigation.
2. **Switch language:** use the language control to switch between English and Arabic.
3. **Search:** enter a topic in the search field. Example: `technology`.
4. **Create an account:** open `/register`, provide a username, email, and password (minimum 8 characters), then sign in.
5. **Save a story:** sign in and use the save control on a locally stored article. Favorites are persisted in SQLite.
6. **Admin dashboard:** sign in as the administrator and open `/dashboard`. Add or delete locally managed articles and inspect analytics.

### Read-only JSON API examples

Get the latest news in English:

```bash
curl "http://127.0.0.1:5000/api/news?lang=en"
```

Get Arabic technology news:

```bash
curl "http://127.0.0.1:5000/api/news?category=technology&lang=ar"
```

Search for a topic:

```bash
curl "http://127.0.0.1:5000/api/news?q=climate&lang=en"
```

Invalid categories or language codes return HTTP 400 with a JSON error.

## 6. Project structure

```text
NEWS_HUB/
├── app.py                 # Flask routes, sessions, authorization and CSRF
├── database.py            # SQLite schema and connection helpers
├── news_service.py        # Currents API client and in-memory API article cache
├── analytics.py           # NumPy/Pandas calculations and Matplotlib charts
├── templates/             # Jinja HTML templates
├── static/                # CSS, JavaScript and generated charts
├── tests/                 # Unit and Flask integration tests
├── requirements.txt
├── requirements-dev.txt
├── .env.example
└── README.md
```

## 7. Testing

Install development dependencies:

```bash
pip install -r requirements-dev.txt
```

Run all tests:

```bash
pytest -q
```

The suite includes:

- **Unit tests:** database schema, foreign-key behavior, unique favorites, news API normalization/cache, query parameters, analytics statistics, and chart generation.
- **Integration tests:** home/category/search/API routes, CSRF rejection, registration/login/logout, favorites, admin authorization, article creation/deletion, invalid article URL rejection, and dashboard rendering.

The integration suite uses Flask's test client and requires the full dependencies in `requirements.txt`. No live Currents API key is needed; API behavior is mocked in unit tests. The integration fixture sets its own isolated database, secret key, and admin test password before importing the app. This prevents a developer's local `.env` values from changing the test credentials or causing false authentication failures.

## 8. Configuration and data

- `.env` is local configuration and must not be committed.
- `news_hub.db` is created automatically beside the application by default.
- Set `NEWS_HUB_DB_PATH` to use a different SQLite database file (useful for tests or a custom local data directory).
- `SECRET_KEY` must remain stable between restarts to preserve sessions.
- Set `COOKIE_SECURE=1` only when the application is served over HTTPS.
- API articles are cached in process memory and are not persisted; saved favorites currently apply to local SQLite articles only.

## 9. Important limitations and production guidance

This is a student/classroom project, not a production-hardened news platform. Before public deployment, add rate limiting, password reset and email verification, database migrations, persistent caching for API articles, robust outbound URL allow-listing, centralized logging, backups, and a production WSGI server behind HTTPS. The built-in Flask development server is for local development only.

The app displays summaries and links to publisher pages; it does not reproduce full publisher articles. Follow the Currents API terms and publishers' copyright requirements.
