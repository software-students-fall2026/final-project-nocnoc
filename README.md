[![game-web](https://github.com/software-students-fall2026/final-project-nocnoc/actions/workflows/game-web.yml/badge.svg)](https://github.com/software-students-fall2026/final-project-nocnoc/actions/workflows/game-web.yml)
[![submission-service](https://github.com/software-students-fall2026/final-project-nocnoc/actions/workflows/submission-service.yml/badge.svg)](https://github.com/software-students-fall2026/final-project-nocnoc/actions/workflows/submission-service.yml)
[![game-web on Docker Hub](https://img.shields.io/docker/v/23matthewc/game-web?label=game-web&logo=docker&sort=semver)](https://hub.docker.com/r/23matthewc/game-web)
[![submission-service on Docker Hub](https://img.shields.io/docker/v/23matthewc/submission-service?label=submission-service&logo=docker&sort=semver)](https://hub.docker.com/r/23matthewc/submission-service)
[![Play now](https://img.shields.io/badge/play-live%20game-2ea44f)](https://ga-cc7021ef7c594cdd9279983280b25012.ecs.us-east-2.on.aws)

# Homework, Please

A browser game where you play a professor grading papers under a new AI policy that changes every day. You stamp each paper GRADED or REFERRED, and the policy keeps flagging the wrong students. You can play a 15-minute story alone, or host a Peer Review room where friends guess which texts were written by AI.

**[Play Homework, Please](https://ga-cc7021ef7c594cdd9279983280b25012.ecs.us-east-2.on.aws)**

![The grading desk on Day 1](docs/look/shift.png)

## What you can do on the live game

- **Make an account and sign in.** Your stats are kept in MongoDB, so they last across stories. See [Your stats](docs/game-design.md#your-stats).
- **Make a character and walk the campus.** Pick a name, an avatar and a title, then use the campus map as the menu: the Dean's office, your office, the Registrar, the faculty lounge and the library. See [Look and feel](docs/game-design.md#look-and-feel).
- **Play The Week.** Read each day's memo, grade the inbox before the clock runs out, and stamp each paper GRADED or REFERRED by that day's rulebook. Each day ends with a report on your three meters. See [The Week](docs/game-design.md#the-week).
- **Follow the students' stories.** Some students show up day after day, and your stamps decide how their week ends. See [Stories](docs/game-design.md#stories) and [Endings](docs/game-design.md#endings).
- **Host a Peer Review Lounge.** Open a room, share its code, and up to 10 friends guess whether each text was written by a human, by AI, or by both, against a shared clock. See [Peer Review](docs/game-design.md#peer-review).
- **Check your profile and the leaderboard.** The library shows your stats and a Reset story button that throws away your current run, and the leaderboard ranks the 20 best scores. See [Your stats](docs/game-design.md#your-stats).
- **Bring your own texts.** Write a pack of texts with their answers, or upload a pack file, then host a Lounge from it. A pack is kept for 24 hours. See [Packs](docs/game-design.md#packs).

| Peer Review | An ending |
| --- | --- |
| ![Guessing in a Peer Review Lounge](docs/look/guessing.png) | ![An ending screen](docs/look/ending.png) |

| The campus map | Your profile |
| --- | --- |
| ![The campus map](docs/look/map.png) | ![The profile page](docs/look/profile.png) |

Every screen is in [docs/look](docs/look/).

## How it is built

Three subsystems, each in its own folder with its own `Dockerfile` and workflow:

| Subsystem | What it does | Code | Image | Workflow |
| --- | --- | --- | --- | --- |
| **game-web** | The Flask site players use: accounts, the story run, Peer Review | [game-web/](game-web/) | [23matthewc/game-web](https://hub.docker.com/r/23matthewc/game-web) | [game-web.yml](.github/workflows/game-web.yml) |
| **submission-service** | A Flask API that makes each day's papers and rulebook from the story content | [submission-service/](submission-service/) | [23matthewc/submission-service](https://hub.docker.com/r/23matthewc/submission-service) | [submission-service.yml](.github/workflows/submission-service.yml) |
| **MongoDB** | Stores players and their stats, packs and Lounges | the official [`mongo:8.0`](https://hub.docker.com/_/mongo) image | | |

```mermaid
flowchart LR
  B[Browser] -->|HTTPS| G[game-web]
  G -->|HTTP| S[submission-service]
  G --> M[(MongoDB)]
```

The services talk through the API in [docs/contracts.md](docs/contracts.md). More in [docs/architecture.md](docs/architecture.md).

## How it is deployed

The game runs on AWS in `us-east-2` (Ohio). The course asks for Digital Ocean, and the professor allowed AWS instead: see the [decision](ai/decisions.md#2026-12-14-deploy-to-aws-on-ecs-express-mode-and-matthew-owns-all-of-cd).

- **game-web** runs on ECS Express Mode, which puts it behind an HTTPS load balancer with a free `on.aws` address, with 1 to 6 copies.
- **submission-service** runs on ECS Fargate with 1 to 3 copies, reachable only from game-web.
- **MongoDB** runs on one EC2 machine, reachable only from game-web.
- Everything is made by one CloudFormation template, [infra/aws.yml](infra/aws.yml). Production secrets live in AWS Parameter Store, and GitHub Actions signs in to AWS with OIDC, so no AWS key is stored in GitHub.

When a pull request merges into `main`, each changed service's workflow:

1. runs `black --check`, `pylint` and the tests, which must reach 100% coverage
2. builds the image and pushes it to Docker Hub as `latest` and as the commit SHA
3. deploys that image to AWS and waits until it is live. A failed deploy rolls back by itself.

Pull requests run only step 1. The full details, costs and setup are in [docs/deployment.md](docs/deployment.md).

## Container images

| Image | Tags |
| --- | --- |
| [23matthewc/game-web](https://hub.docker.com/r/23matthewc/game-web) | `latest`, one per commit on `main` that changes the service, one per version |
| [23matthewc/submission-service](https://hub.docker.com/r/23matthewc/submission-service) | `latest`, one per commit on `main` that changes the service, one per version |

Both are built from `python:3.14-slim` for `linux/amd64`.

## Releases

We use semantic versions, `vX.Y.Z`, following the course's [release management](https://knowledge.kitchen/content/courses/software-engineering/notes/release-management/) notes. `v1.0.0` marks the hand-in.

A person tags `main`'s newest commit and pushes the tag:

```bash
git tag -a v1.0.0 -m "v1.0.0"
git push origin v1.0.0
```

Each workflow's release job then adds the version, such as `1.0.0`, as a tag on that commit's image on Docker Hub. The person then adds a GitHub Release for the tag on the [Releases](https://github.com/software-students-fall2026/final-project-nocnoc/releases) page. More in [docs/deployment.md](docs/deployment.md#versions).

## Run it locally

Install [Docker Desktop](https://docs.docker.com/get-docker/) on macOS or Windows, or Docker Engine with the Compose plugin on Linux. Then, in a terminal (on Windows, PowerShell or Git Bash):

```bash
git clone https://github.com/software-students-fall2026/final-project-nocnoc.git
cd final-project-nocnoc
docker compose --env-file .env.example up --build
```

Open http://localhost:8000 in Chrome or Firefox and make an account. Stop it with `docker compose down`. The services are defined in [docker-compose.yml](docker-compose.yml).

### Environment variables

[.env.example](.env.example) has dummy values that work as they are. To use your own, copy it to `.env`, edit it, and run `docker compose up --build`:

```bash
cp .env.example .env
```

Never commit `.env`. The real production values are not in the repository: they live in AWS Parameter Store and never leave it. `.env.example` works as it is, so nothing secret is needed to run the game.

| Variable | Used for |
| --- | --- |
| `SECRET_KEY` | signing game-web's session cookie |
| `MONGO_URI` | game-web's connection to MongoDB |
| `SUBMISSION_URL` | where game-web finds submission-service |
| `MONGO_ROOT_USER`, `MONGO_ROOT_PASSWORD` | MongoDB's admin user |
| `MONGO_APP_USER`, `MONGO_APP_PASSWORD` | the user game-web signs in as, created on first start |

If you change these after the first run, reset the database once with `docker compose down -v`.

### Starter data

None needed. The story content ships with submission-service in [submission-service/content/](submission-service/content/), and MongoDB creates its collections on the first sign-up.

### Tests

With [Python 3.14](https://www.python.org/downloads/) (on Windows, run these in Git Bash):

```bash
cd game-web
python3.14 -m venv .venv          # on Windows: py -3.14 -m venv .venv
source .venv/bin/activate         # on Windows: source .venv/Scripts/activate
pip install -r requirements-dev.txt
pytest
```

Same for `submission-service`. game-web also has JavaScript tests for `static/game.js`, which need [Node.js 24](https://nodejs.org/): `node --test tests/test_game_js.mjs`. The tests don't need Docker. How we test is in [docs/testing.md](docs/testing.md).

## Team

- [Rishi Ajoykumar](https://github.com/ajoykumarrishi)
- [Jason Wang](https://github.com/TirpitzS128)
- [Daniel Zhang](https://github.com/danielzhang04)
- [Christina Lin](https://github.com/christinalin06)
- [Matthew Chen](https://github.com/23matthewc)

## More

- [Our report on working with AI agents](ai/report.md) and our [decision log](ai/decisions.md)
- [Game design](docs/game-design.md), [architecture](docs/architecture.md), [API contracts](docs/contracts.md) and [deployment](docs/deployment.md)
- [How we work](docs/workflow.md), [testing](docs/testing.md), [code style](docs/code-style.md) and [library rules](docs/library-rules.md)
- [Instructions for AI agents](AGENTS.md)
- [Task board](https://github.com/orgs/software-students-fall2026/projects/141/views/1)
