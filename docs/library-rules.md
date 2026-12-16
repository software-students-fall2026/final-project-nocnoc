# Library rules

Mistakes agents make with the packages we use, and what to do instead. Checked against official docs and release notes on 2026-12-11. Versions: Flask 3.1, Werkzeug 3.1, Jinja2 3.1, gunicorn 27, htmx 2.0, pymongo 4.20, pydantic 2.14, PyYAML 6.0, mongomock 4.3.

Never guess a function name or an import path. Check the installed version and the docs. Doc indexes written for agents: [PyMongo](https://www.mongodb.com/docs/languages/python/pymongo-driver/current/llms.txt), [pydantic](https://docs.pydantic.dev/latest/llms.txt), [Docker](https://docs.docker.com/llms.txt), [GitHub](https://docs.github.com/llms.txt). For htmx use [htmx.org/docs](https://htmx.org/docs/) only, because `four.htmx.org/llms.txt` describes htmx 4.

## Flask and Werkzeug

- Never `from flask import Markup, escape`. Do `from markupsafe import Markup, escape`.
- Never use `before_first_request`, `FLASK_ENV`, `app.env` or `json_encoder`. They were removed.
- Never call `app.run()` or set `DEBUG` in code. Use `flask --debug run` only on your own machine.
- Never write a secret key in code or fall back to a default. Do `app.config["SECRET_KEY"] = os.environ["SECRET_KEY"]`, so a missing key stops the app.
- Never leave the cookie settings at their defaults. Do set `SESSION_COOKIE_NAME="__Host-session"`, `SESSION_COOKIE_SECURE=True`, `SESSION_COOKIE_HTTPONLY=True` and `SESSION_COOKIE_SAMESITE="Lax"`, and never set `SESSION_COOKIE_DOMAIN` or `SESSION_COOKIE_PATH`, which the `__Host-` prefix forbids.
- Never expect `PERMANENT_SESSION_LIFETIME` to apply by itself. Do set `session.permanent = True` at sign-in.
- Never use a global app or test client. Do make a fixture with `create_app({"TESTING": True})` and `app.test_client()`. Fake a signed-in player with the `sign_in` fixture, which also creates the player, or with `client.session_transaction()`.
- Never write `app = ProxyFix(app)` or import from `werkzeug.contrib`. Do `from werkzeug.middleware.proxy_fix import ProxyFix` and `app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1)`. Keep `x_proto` at 1, because the AWS load balancer is the only proxy, never trust `x_host` or `x_for`, because it passes on a visitor's own, and use it only in game-web.

## gunicorn

- Never rely on the default bind. Do pass `--bind 0.0.0.0:8000`.
- Never add a global `app` just for gunicorn. Do `gunicorn 'app:create_app()'`.
- Never put `flask run` or `--reload` in a Dockerfile. Do use gunicorn with explicit `--workers`.
- Never keep a player's state in a module-level variable. Workers are separate processes and threads share memory. Do keep it in MongoDB or the signed session.
- Never set `--forwarded-allow-ips='*'`. ProxyFix already handles it.

## Jinja2

- Never use `|safe`, `Markup()` or `{% autoescape false %}` on anything from a request, an upload or the database.
- Never use `render_template_string`. Do use `render_template` with a file named `*.html`. Flask only escapes `.html`, `.htm`, `.xml`, `.xhtml` and `.svg`.
- Never write inline `<script>`, `style=` or `onclick=`. The CSP blocks them. Put code in `static/`.

## htmx 2

- Never load htmx from a CDN or install `htmx.org@next`, which is version 4. Do vendor `htmx.min.js` 2.0.x into `static/`.
- Never ship the default config. Do add `<meta name="htmx-config" content='{"includeIndicatorStyles":false,"allowEval":false,"allowScriptTags":false,"selfRequestsOnly":true}'>`.
- Never use `hx-on`, `js:` in `hx-vals`, `[condition]` trigger filters, or htmx 1.x syntax such as `hx-sse` and `hx-ws`. They need eval or no longer exist. Put the logic on the server.
- Never return an error page and expect it to show. htmx does not swap 4xx and 5xx. Do handle `htmx:responseError` in `static/game.js`.
- Never poll without a way to stop. Do return status 286 when a Lounge is finished, closed or gone.
- Never let a poll replace a button the player may be clicking. Do give it `hx-preserve` and an `id` that changes when the button should.

## Security headers

- Never rely on the load balancer for headers. It adds none. Do set HSTS, `X-Content-Type-Options`, `Referrer-Policy` and the CSP from [deployment.md](deployment.md#security) on every response in game-web.
- Never add `'unsafe-inline'` or `'unsafe-eval'` to the CSP.

## Passwords (werkzeug.security)

- Never hash a password with `hashlib`, add a password package, or pass `method=` to `generate_password_hash`. Do `from werkzeug.security import generate_password_hash, check_password_hash` and keep the default, scrypt.
- Never compare hashes with `==`. Do `check_password_hash(stored_hash, password)`.
- Never skip the hash check for an unknown username. Do check the password against a fixed dummy hash, so an unknown name takes as long and gets the same message as a wrong password.
- Never store, log, flash or put a password in the session. Keep only `username` and `session_token` in the session.
- Never send `password_hash` or `session_token` to a template or the browser. Build a view with only the fields shown.
- Never trust the session on its own. `login_required` checks its `session_token` against the player on every request, so sign-out can end it. Never add a route that skips `refuse_other_websites`, which refuses `POST`s from other sites.

## pymongo

- Never call `insert`, `update`, `save`, `remove`, `count` or `ensure_index`. They were removed. Do use `insert_one`, `update_one`, `delete_one`, `count_documents` and `create_index`.
- Never read a document, change it in Python and write it back. Do one conditional `update_one` with the expected stage in the filter, and check `result.matched_count`.
- Never rely on the default of `find_one_and_update`. It returns the old document. Pass `return_document=ReturnDocument.AFTER`.
- Never compare a high score in Python. Do `{"$max": {"stats.best_score": points}}` with `$inc` in one update.
- Never put request data in a field path, such as `f"stats.endings_reached.{name}"`. Take the key from a fixed list.
- Never put an unchecked request value in a query. `{"$ne": null}` matches everything. Check it with pydantic as a plain `str` or `int` first.
- Never filter a player's data without `{"username": session["username"]}`. Never turn input into an `ObjectId` without `try/except InvalidId`.
- Never send a whole run, paper or Lounge document to a template or the browser. It holds the answer key, the seed and each text's `answer`. Build a view from `shown_to_player` only.
- Never trust app code for uniqueness or expiry. Do create the indexes in the database: unique `username` just before a player is saved, not at startup, so the app still starts and `/health` still answers while MongoDB is down; the unique Lounge `code` and the TTL on `delete_after` just before a Lounge is saved, and the unique `author_username` and `slot` and the TTL on `delete_after` just before a pack is saved, for the same reason. Store `delete_after` as a UTC `datetime`. Expiry can lag a minute, so also treat an expired Lounge or pack as gone when reading.
- Never make a `MongoClient` inside a request. Make one in `create_app()`.

## mongomock

- Never test that a Lounge expires. mongomock 4.3 hides a document past its TTL time when reading but never deletes it. Test that the index exists, and drop it to test our own expiry check.
- Never use `array_filters`, sessions, transactions, `$where` or `$text`. Stamp a paper with the positional `$`: filter on `{"story_run.papers_today": {"$elemMatch": {"id": paper_id, "your_stamp": None}}}`, so both conditions hit the same paper, and `$set` `story_run.papers_today.$.your_stamp`.
- Never claim a race is fixed because a mongomock test passed. Assert that the second identical conditional update matches zero documents.
- Never patch pymongo globally. Pass a `mongomock.MongoClient()` into `create_app`.

## pydantic 2, PyYAML, requests, responses

- Never use `@validator`, `.dict()`, `.json()`, `parse_obj` or an inner `class Config`. Do use `@field_validator`, `model_dump()`, `model_validate()` and `model_config = ConfigDict(extra="forbid")`, so a typo in a content file is an error.
- Catch `pydantic.ValidationError` only. Content stops the service from starting. An upload gets a 400.
- Never `yaml.load`, or any Loader except `SafeLoader`. Do `yaml.safe_load`.
- Never call `requests` without `timeout=`, never use `verify=False`, and never call `.json()` before `raise_for_status()`.
- Never let a test reach a real host. Mock every call with `responses`, use `assert_all_requests_are_fired=True`, and match the request body.

## pytest, black, pylint

- Never use `--cov=.` or `--cov=tests`. Do `pytest --cov=app --cov-fail-under=100`.
- Never write to the real `content/` folder in a test. Use `tmp_path` and `monkeypatch`.
- Never add `# pylint: disable` without a reason on the same line.
- Black and pylint both use line length 88, set in `pyproject.toml`.

## Docker and compose

- Never use `FROM python:latest`. Pin `python:3.X-slim`, the same version in every service and in CI.
- Never run as root. Add a user and `USER app` before `CMD`, written as a list.
- Never `COPY . .` before installing. Copy `requirements.txt`, run `pip install --no-cache-dir -r`, then copy the app.
- Never put a secret in a Dockerfile, an `ENV` or an image. Add a `.dockerignore` for `.env`, `.git`, `tests` and `__pycache__`.
- Never rely on plain `depends_on`. Give the dependency a `healthcheck` and use `condition: service_healthy`.
- Never store Mongo data in a bind mount. Use a named volume. Never write a value in the compose file. Do write `${NAME}`, which compose fills from `.env` or from `--env-file .env.example`.
- Never add a production compose file. Compose is for local work. Production is `infra/aws.yml`.

## GitHub Actions

- Never use a moving tag such as `@v4`. Do pin each action to a full commit hash with its version in a comment. A person looks up the hashes.
- Never put `${{ github.event.* }}` inside a `run:` step. Pass it through `env:` and use `"$VAR"`.
- Never use `pull_request_target`. Use `pull_request` for tests.
- Never print a secret or store one as JSON. One value per secret.
- Never leave the default token permissions. Set `permissions: contents: read` at the top.
- Never let build, push or deploy run on a pull request. Gate them with `if: github.ref == 'refs/heads/main' && github.event_name == 'push'` and `needs: test`.
- Never store AWS access keys. Do sign in with `aws-actions/configure-aws-credentials` and OIDC, with `permissions: id-token: write` on the deploy job only.
- Never deploy `latest` from a workflow. Do deploy the image tagged with `${{ github.sha }}`, and wait for the service to be stable.
- Never add `environment:` to a deploy job. It changes the OIDC token's subject, and AWS stops trusting it.
