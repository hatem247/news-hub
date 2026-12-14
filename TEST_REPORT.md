# NEWS HUB — Verification Report

## Scope

One consolidated project is retained: the bilingual Flask/SQLite NEWS HUB. The separate CSV-based `news_site` implementation is not part of this package.

## Findings from the first Windows integration run

The first run supplied by the project owner reported **9 passed, 2 failed**. Both failures were in the admin integration scenarios:

- The test expected the seeded demo admin password `Admin123!`, but the project folder's copied `.env` file contained `ADMIN_PASSWORD=replace-with-a-strong-password`.
- `app.py` calls `load_dotenv()` before the database seed runs. Since the integration fixture had not overridden `ADMIN_PASSWORD`, the local `.env` value took precedence over the fallback password. The login POST therefore did not establish an admin session; the following dashboard request redirected to the home page, and the second failing test could not obtain a dashboard CSRF token.

This was a test-isolation defect: integration tests were unintentionally dependent on the developer's local `.env` file. The app's password check correctly rejected a password different from the one used to seed that database.

## Changes applied

- The integration fixture now sets `ADMIN_PASSWORD=Admin123!` before importing/reloading the Flask app, so the isolated test database receives the known test credential.
- The fixture also overrides `NEWS_HUB_DB_PATH`, `SECRET_KEY`, `CURRENTS_API_KEY`, and `COOKIE_SECURE` so a developer's `.env` cannot change the test database, session behavior, or trigger a live API request.
- Both admin tests now assert that the login request redirects to `/dashboard` before proceeding, making an authentication setup problem explicit at the point it occurs.
- README documentation explains that tests use their own temporary database and do not use or overwrite the developer's real database.

## Latest Windows run and follow-up correction

The owner supplied a Windows run reporting **10 passed, 1 failed**. The remaining failure was in the test assertion, not the application route: the invalid `javascript:` URL submission returned the expected redirect, but the test then called `c.application.get_db()`. `c.application` is the Flask application object and does not expose the imported database helper.

The test now retrieves the connection through `app_module.get_db()` (the database helper imported by `app.py`), asserts that the invalid article was not inserted, and closes the connection in a `finally` block. This preserves the intended security assertion while fixing the test's incorrect object reference.

I also replaced deprecated `datetime.utcnow()` with timezone-aware `datetime.now(timezone.utc)` to remove the Python deprecation warning seen in the owner's run.

| Check | Result | Evidence |
|---|---|---|
| Owner's Windows integration run before this correction | PARTIAL | **10 passed, 1 failed**; remaining exception was `AttributeError: 'Flask' object has no attribute 'get_db'` from the test. |
| Integration test correction | APPLIED | `tests/test_web_integration.py` uses `app_module.get_db()` and closes the connection reliably. |
| UTC timestamp warning | FIXED | `app.py` now writes timezone-aware UTC timestamps. |
| Syntax compilation in this build container | PASS | `python -m compileall -q app.py database.py news_service.py analytics.py tests` |
| Unit tests in this build container | PASS | `pytest -q`: **5 passed**. |
| Flask integration tests in this build container | NOT RUN | Flask/Werkzeug are not installed here; outbound package access is unavailable, so the integration test module is skipped. |
| Full integration rerun after this correction | PENDING | Must be confirmed in the owner's Windows environment where the dependencies are installed. |

## Run the complete suite on Windows

From the project directory with the virtual environment activated:

```powershell
python -m compileall -q app.py database.py news_service.py analytics.py tests
pytest -q
```

The test fixture uses a temporary SQLite database and a deterministic test administrator. It does not use or overwrite the developer's normal `news_hub.db`.
