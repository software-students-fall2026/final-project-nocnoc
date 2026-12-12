# Deployment

One Digital Ocean Droplet runs all four containers with `docker compose`. The system is described in [architecture.md](architecture.md).

## The containers

`docker-compose.yml` is for local work. `docker-compose.prod.yml` is for the Droplet. Local work runs without Caddy, at `http://localhost:8000`.

| Service | Ports | Notes |
| --- | --- | --- |
| caddy | 80 and 443 | The only published ports. Serves HTTPS. A `caddy_data` volume keeps the certificates across restarts. |
| game-web | 8000, internal | Health check on `/health` |
| submission-service | 8000, internal | Health check on `/health` |
| mongo | none | A named volume holds the data. Starts with a root user, and an init script creates the app user. |

The `Caddyfile`:

```
{$DOMAIN} {
    header {
        Strict-Transport-Security "max-age=31536000"
        X-Content-Type-Options nosniff
        Referrer-Policy same-origin
        Content-Security-Policy "default-src 'self'; form-action 'self'; base-uri 'self'; frame-ancestors 'none'"
    }
    reverse_proxy game-web:8000
}
```

Caddy gets and renews the certificate by itself, redirects HTTP to HTTPS, and uses secure TLS settings by default. The domain must point at the Droplet's IP. `DOMAIN` holds exactly one name.

The Content-Security-Policy allows only our own files. The pages therefore contain no inline scripts or styles, and htmx is configured not to add any.

## Security

| Area | What we do |
| --- | --- |
| Network | A Digital Ocean cloud firewall allows only ports 22, 80 and 443. MongoDB and submission-service publish no ports. |
| SSH | Key login only. Password login and root login are off. The deploy key in `authorized_keys` has a forced `command=` that runs only `deploy.sh`, and the Droplet's host key is pinned in the workflow. |
| Droplet | Automatic security updates are on. |
| Containers | Each Dockerfile runs the app as a non-root user. |
| MongoDB | A user and password are required. game-web connects as an app user with rights on the game database only, not as root. |
| Session | The cookie is `Secure`, `HttpOnly` and `SameSite=Lax`, and lasts 7 days. `SECRET_KEY` is long and random. |
| Domain | A name we own, not a subdomain of a shared parent domain, so `SameSite` protects it. |
| Secrets | Only in GitHub Actions secrets and the Droplet's `.env`. Never in the repository, a prompt or a transcript. |
| Uploads | Size and count limits, `.json` only, always shown as plain text. |

## How a change reaches players

1. A pull request merges to `main`.
2. The service's workflow runs the tests.
3. It builds the image and pushes it to Docker Hub with the tags `latest` and the commit SHA.
4. It connects to the Droplet over SSH. The forced command runs `deploy.sh`, which runs `git pull` on the Droplet's clone of the repo (so the compose and Caddy files stay current), then `docker compose -f docker-compose.yml -f docker-compose.prod.yml pull`, then `up -d`. `deploy.sh` runs under `flock`, so two deploys never overlap. The `authorized_keys` line also carries `restrict`.
5. Players' browsers reach Caddy over HTTPS. Caddy forwards to game-web.

The Droplet's images come from Docker Hub. The clone is only for `docker-compose.prod.yml`, the `Caddyfile` and `deploy.sh`.

## The two workflows

One workflow file for each custom subsystem: `.github/workflows/game-web.yml` and `.github/workflows/submission-service.yml`. Each runs on push and pull request to `main`.

| Job | When | What |
| --- | --- | --- |
| test | Always | Install, then run `pytest --cov=app --cov-fail-under=80` |
| build and push | `main` only, after test | Build the image and push it to Docker Hub |
| deploy | `main` only, after push | SSH to the Droplet and run the forced deploy command |

The deploy job has its own `concurrency` group for its service (`deploy-game-web` or `deploy-submission-service`), so a deploy of one service never cancels a pending deploy of the other.

## Secrets

Entered by a person in the repository's GitHub Actions secrets. Agents never see them.

| Secret | Meaning |
| --- | --- |
| `DOCKERHUB_USERNAME` | Docker Hub account |
| `DOCKERHUB_TOKEN` | Docker Hub access token |
| `DROPLET_HOST` | The Droplet's address |
| `DROPLET_SSH_KEY` | Private key of the deploy user |
| `DROPLET_HOST_KEY` | The Droplet's SSH host key, so the workflow knows it is talking to the right machine |

## Environment variables

`.env.example` has dummy values. `.env` is never committed and agents never read it. The real `.env` lives on the Droplet next to `docker-compose.prod.yml`.

| Variable | Read by | Meaning |
| --- | --- | --- |
| `DOMAIN` | Caddy | The site's domain name |
| `SECRET_KEY` | game-web | Signs the session cookie. Long and random. |
| `MONGO_URI` | game-web | MongoDB address, with the app user and password |
| `MONGO_ROOT_USER`, `MONGO_ROOT_PASSWORD` | mongo | The database's root login, used only to create the app user |
| `MONGO_APP_USER`, `MONGO_APP_PASSWORD` | mongo init script | The app user game-web connects as |
| `SUBMISSION_URL` | game-web | submission-service address (`http://submission-service:8000`) |
| `GITHUB_CLIENT_ID` | game-web | From the GitHub OAuth app |
| `GITHUB_CLIENT_SECRET` | game-web | From the GitHub OAuth app |

## Local setup

Signing in needs a GitHub OAuth app, so each person who runs the game locally creates their own:

1. GitHub, Settings, Developer settings, OAuth Apps, New OAuth App.
2. Callback URL: `http://localhost:8000/auth/callback`.
3. Copy `.env.example` to `.env`, and fill in the client id and secret from that app.
4. Run `docker compose up`.

The production app is separate: its callback URL is `https://<DOMAIN>/auth/callback` and its secret lives only in the Droplet's `.env`. A laptop never holds it.

## One-time setup of the Droplet

A person does this once:

1. Create the Droplet and install Docker.
2. Create a deploy user, clone the repo for it, and add its public key with the forced `command=` for `deploy.sh`.
3. Put `.env` next to `docker-compose.prod.yml`.
4. Point the domain at the Droplet's IP.
5. Create the production GitHub OAuth app with the production callback URL. If the repo is private, add a read-only deploy key so the Droplet can `git pull`.
6. Add the five secrets to the repository.

## Branch protection

A person turns these on in the repository's Settings, Rules, Rulesets, in the ruleset for `main`. Agents never change them.

| Setting | Value |
| --- | --- |
| Require a pull request before merging | On |
| Required approvals | 1 |
| Allowed merge methods | Merge commit only |
| Block force pushes | On |
| Restrict deletions | On |
| Require review from Code Owners | On |

Turn on "Require review from Code Owners" only after `.github/CODEOWNERS` is on `main`.

`.github/CODEOWNERS` names who must approve a change to `.github/`, `.claude/` or `.guard/`. An owner cannot approve their own pull request, so each folder needs at least two.

## Course notes

[Containers](https://knowledge.kitchen/content/courses/software-engineering/notes/containers/), [continuous integration](https://knowledge.kitchen/content/courses/software-engineering/notes/continuous-integration/) and [deployment](https://knowledge.kitchen/content/courses/software-engineering/notes/deployment/).
