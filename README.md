[![game-web](https://github.com/software-students-fall2026/final-project-nocnoc/actions/workflows/game-web.yml/badge.svg)](https://github.com/software-students-fall2026/final-project-nocnoc/actions/workflows/game-web.yml)
[![submission-service](https://github.com/software-students-fall2026/final-project-nocnoc/actions/workflows/submission-service.yml/badge.svg)](https://github.com/software-students-fall2026/final-project-nocnoc/actions/workflows/submission-service.yml)
[![game-web on Docker Hub](https://img.shields.io/docker/v/23matthewc/game-web?label=game-web&logo=docker&sort=semver)](https://hub.docker.com/r/23matthewc/game-web)
[![submission-service on Docker Hub](https://img.shields.io/docker/v/23matthewc/submission-service?label=submission-service&logo=docker&sort=semver)](https://hub.docker.com/r/23matthewc/submission-service)
[![Play now](https://img.shields.io/badge/play-live%20game-2ea44f)](https://ga-bffd62292ed7482983240b554a6f13f4.ecs.us-east-2.on.aws)

# Homework, Please

Homework, Please is a browser game where you are a professor stamping papers GRADED or REFERRED under the Dean's AI policy, a rulebook that grows through the week but stays a step behind the AI and keeps flagging innocent students.

You can play it two ways:

- **Alone, as a story.** The Week is a practice day and five timed shifts. Most mornings the Dean's memo adds a rule. You read each paper and stamp it, and your stamps move three meters: your policy score, the Dean's Patience, and a hidden truth ledger. Five students come back day after day, and your stamps decide whether they stay in school. Follow the policy and you hurt innocent students; defy it too often and you are fired. The story ends in one of four endings: Whistleblower, Fired, Tenured or Model employee.
- **With friends, in Peer Review.** Host a Lounge from a pack of texts, share its code, and up to 10 players guess whether each text was written by a human, by AI, or by both.

**[Play Homework, Please](https://ga-bffd62292ed7482983240b554a6f13f4.ecs.us-east-2.on.aws)**

## Team

- [Rishi Ajoykumar](https://github.com/ajoykumarrishi)
- [Jason Wang](https://github.com/TirpitzS128)
- [Daniel Zhang](https://github.com/danielzhang04)
- [Christina Lin](https://github.com/christinalin06)
- [Matthew Chen](https://github.com/23matthewc)

## What you can do on the live game

![The grading desk on Day 1](docs/look/shift.png)

- **Make an account and sign in.** Your stats are kept in MongoDB, so they last across stories. See [Your stats](docs/game-design.md#your-stats).
- **Make a character and walk the campus.** Pick a name, an avatar and a title, then use the campus map as the menu: the Dean's office, Your office, the Registrar, the Faculty lounge and the Library. See [Look and feel](docs/game-design.md#look-and-feel).
- **Play The Week.** Day 0 is an untimed practice day, and Days 1 to 5 are 2-minute shifts. Read each day's memo, then stamp each paper in the inbox GRADED or REFERRED by that day's rulebook before the clock runs out. Each day ends with a report card on your three meters and on how the policy did. See [The Week](docs/game-design.md#the-week).
- **Follow the students' stories.** Some students show up day after day, and your stamps decide how their week ends. See [Stories](docs/game-design.md#stories) and [Endings](docs/game-design.md#endings).
- **Write a pack of texts.** Write texts with their answers in a form, or upload a pack file. A pack is kept for 24 hours. See [Packs](docs/game-design.md#packs).
- **Host a Lounge in Peer Review.** Open a Lounge from one of your packs and share its code. Up to 10 friends guess whether each text was written by a human, by AI, or by both, against a shared clock. See [Peer Review](docs/game-design.md#peer-review).
- **Check your profile and the leaderboard.** The Library shows your stats and a Reset story button that throws away your current run. The leaderboard ranks the 20 best scores. See [Your stats](docs/game-design.md#your-stats).

| Peer Review | An ending |
| --- | --- |
| ![Guessing in a Peer Review Lounge](docs/look/guessing.png) | ![An ending screen](docs/look/ending.png) |

| The campus map | Your profile |
| --- | --- |
| ![The campus map](docs/look/map.png) | ![The profile page](docs/look/profile.png) |

More screenshots are in [docs/look](docs/look/).

## How it is built

Three subsystems. The two we wrote each have their own folder, `Dockerfile`, workflow and image:

| Subsystem | What it does | Code | Image | Workflow |
| --- | --- | --- | --- | --- |
| **game-web** | The Flask site players use: accounts, the story, Peer Review | [game-web/](game-web/) | [23matthewc/game-web](https://hub.docker.com/r/23matthewc/game-web) | [game-web.yml](.github/workflows/game-web.yml) |
| **submission-service** | A Flask API that builds each day's papers and rulebook from the story content | [submission-service/](submission-service/) | [23matthewc/submission-service](https://hub.docker.com/r/23matthewc/submission-service) | [submission-service.yml](.github/workflows/submission-service.yml) |
| **MongoDB** | Stores players and their stats, packs and Lounges | the official [`mongo:8.0`](https://hub.docker.com/_/mongo) image | | |

```mermaid
flowchart LR
  B[Player's browser] -->|HTTPS| G[game-web<br/>Flask, htmx]
  G -->|HTTP, private| S[submission-service<br/>Flask API]
  S -->|reads at startup| C[Story content<br/>YAML files]
  G -->|pymongo| M[(MongoDB)]
```

- **game-web** keeps each player's story run inside their player document and asks submission-service for each day's papers and rulebook. The answer key never reaches the browser: the server scores each stamp.
- **submission-service** builds a day's papers from the hand-written stories and from generated papers, the same every time for a run's seed, and works out what the policy says about each one.
- The two services talk through the API in [docs/contracts.md](docs/contracts.md). The full design is in [docs/architecture.md](docs/architecture.md).

Both images are built from `python:3.14-slim` for `linux/amd64`. Each is tagged `latest`, with the commit SHA it was built from, and with each version.

## Run it locally

You need:

- [Docker Desktop](https://docs.docker.com/get-docker/) on macOS or Windows, or Docker Engine with the Compose plugin on Linux
- [Python 3.14](https://www.python.org/downloads/), only to run the tests
- [Node.js 24](https://nodejs.org/), only to run the JavaScript test

On Windows, run every command in Git Bash or WSL.

1. Get the code and start everything, with the dummy values in [.env.example](.env.example) used as they are:

    ```bash
    git clone https://github.com/software-students-fall2026/final-project-nocnoc.git
    cd final-project-nocnoc
    docker compose --env-file .env.example up --build
    ```

2. In a second terminal, check that the game is up. Once MongoDB is ready, it prints `{"status":"ok"}`:

    ```bash
    curl -fsS http://localhost:8000/health
    ```

3. Open http://localhost:8000 in Chrome or Firefox and make an account. Safari refuses the session cookie on plain `http://localhost`.
4. Stop it with `docker compose down`. `docker compose down -v` also deletes the local database.

The services are defined in [docker-compose.yml](docker-compose.yml).

### Environment variables

[.env.example](.env.example) holds dummy values that work as they are, so nothing secret is needed to run the game. To use your own values instead, copy it to `.env`, edit it, and run `docker compose up --build`. Never commit `.env`. The production values live in AWS Parameter Store and never leave it.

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

The tests need Python 3.14 but no Docker:

```bash
cd game-web
python3.14 -m venv .venv          # on Windows: py -3.14 -m venv .venv
source .venv/bin/activate         # on Windows: source .venv/Scripts/activate
pip install -r requirements-dev.txt
pytest
```

Do the same in `submission-service`. game-web also has a JavaScript test for `static/game.js`, which needs Node.js 24. From `game-web`, run `node --test tests/test_game_js.mjs`. How we test is in [docs/testing.md](docs/testing.md).

## How it is deployed

The game runs on AWS in `us-east-2` (Ohio), in Rishi's AWS project. The course asks for Digital Ocean, and the professor allowed AWS instead: see [Why AWS](docs/deployment.md#why-aws).

- **game-web** runs on ECS Express Mode, behind an HTTPS load balancer with a free `on.aws` address, with 1 to 6 copies.
- **submission-service** runs on ECS Fargate with 1 to 3 copies, reachable only from game-web.
- **MongoDB** runs on one EC2 machine, reachable only from game-web.
- One CloudFormation template, [infra/aws.yml](infra/aws.yml), makes all of it, and [infra/create-stack.sh](infra/create-stack.sh) runs it.
- Production secrets live in AWS Parameter Store and never leave it. GitHub Actions signs in to AWS with OIDC, so no AWS key is stored in GitHub.

When a pull request merges into `main`, each changed service's workflow:

1. runs `black --check`, `pylint` and the tests, which must reach 100% coverage
2. builds the image and pushes it to Docker Hub as `latest` and as the commit SHA
3. deploys that image to AWS and waits until it is live. A failed deploy rolls back by itself.

A pull request runs only step 1. Anyone with write access can also press Run workflow on `main` in the Actions tab to redeploy: see [Redeploy](docs/deployment.md#redeploy).

Releases use semantic versions, `vX.Y.Z`, following the course's [release management](https://knowledge.kitchen/content/courses/software-engineering/notes/release-management/) notes, and `v1.0.0` marks the hand-in. A person tags `main`'s newest commit and pushes the tag:

```bash
git tag -a v1.0.0 -m "v1.0.0"
git push origin v1.0.0
```

Each workflow's release job then adds the version, such as `1.0.0`, as a tag on Docker Hub, on that commit's image, or on `latest` if the commit did not change the service, and the person adds a GitHub Release on the [Releases](https://github.com/software-students-fall2026/final-project-nocnoc/releases) page. See [Versions](docs/deployment.md#versions).

The workflows, secrets, costs and setup are all in [docs/deployment.md](docs/deployment.md).

## How we worked

We built the game with AI coding agents, each supervised by one of us, under the course's agentic rules. [docs/workflow.md](docs/workflow.md) is the process every change followed: one issue, one branch and one pull request, a fresh review subagent before each commit, and a different teammate's review before each merge. [AGENTS.md](AGENTS.md) holds the agents' rules, and hooks in the repo save every session's transcript to [ai/transcripts](ai/transcripts/). Each design choice, with the options we turned down, is in the [decision log](ai/decisions.md).

## More

- [Our report on working with AI agents](ai/report.md) and our [decision log](ai/decisions.md)
- [Game design](docs/game-design.md), [architecture](docs/architecture.md), [API contracts](docs/contracts.md) and [deployment](docs/deployment.md)
- [How we work](docs/workflow.md), [testing](docs/testing.md), [code style](docs/code-style.md) and [library rules](docs/library-rules.md)
- [Instructions for AI agents](AGENTS.md)
- [Task board](https://github.com/orgs/software-students-fall2026/projects/141/views/1)
