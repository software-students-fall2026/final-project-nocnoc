![game-web](https://github.com/software-students-fall2026/final-project-nocnoc/actions/workflows/game-web.yml/badge.svg)
![submission-service](https://github.com/software-students-fall2026/final-project-nocnoc/actions/workflows/submission-service.yml/badge.svg)

# Homework, Please

A browser game where you play a professor grading papers under a new AI policy that changes every day. You stamp each paper GRADED or REFERRED, and the policy keeps flagging the wrong students. You can play a 15-minute story alone, or host a Peer Review room where friends guess which texts were written by AI.

Play it at https://ga-cc7021ef7c594cdd9279983280b25012.ecs.us-east-2.on.aws

## Subsystems

- **game-web**: the Flask site players use. Image: [23matthewc/game-web](https://hub.docker.com/r/23matthewc/game-web)
- **submission-service**: a Flask API that makes each day's papers. Image: [23matthewc/submission-service](https://hub.docker.com/r/23matthewc/submission-service)
- **MongoDB**: stores players, stats and rooms.

When a pull request merges into `main`, each changed service is tested, pushed to Docker Hub and deployed to AWS. Details are in [docs/deployment.md](docs/deployment.md).

## Run it locally

Install [Docker Desktop](https://docs.docker.com/get-docker/) (or Docker Engine with Compose on Linux). Then, on any platform:

```bash
git clone https://github.com/software-students-fall2026/final-project-nocnoc.git
cd final-project-nocnoc
docker compose --env-file .env.example up --build
```

Open http://localhost:8000 in Chrome or Firefox and make an account. Stop it with `docker compose down`.

### Environment variables

`.env.example` has dummy values that work as they are. To use your own, copy it to `.env`, edit it, and run `docker compose up --build`. Never commit `.env`.

| Variable | Used for |
| --- | --- |
| `SECRET_KEY` | signing game-web's session cookie |
| `MONGO_URI` | game-web's connection to MongoDB |
| `SUBMISSION_URL` | where game-web finds submission-service |
| `MONGO_ROOT_USER`, `MONGO_ROOT_PASSWORD` | MongoDB's admin user |
| `MONGO_APP_USER`, `MONGO_APP_PASSWORD` | the user game-web signs in as, created on first start |

If you change these after the first run, reset the database once with `docker compose down -v`.

### Starter data

None needed. The story content ships with submission-service, and MongoDB creates its collections on the first sign-up.

### Tests

With Python 3.14:

```bash
cd game-web
pip install -r requirements-dev.txt
pytest
```

Same for `submission-service`. The tests don't need Docker.

## Team

- [Rishi Ajoykumar](https://github.com/ajoykumarrishi)
- [Jason Wang](https://github.com/TirpitzS128)
- [Daniel Zhang](https://github.com/danielzhang04)
- [Christina Lin](https://github.com/christinalin06)
- [Matthew Chen](https://github.com/23matthewc)

## More

- [Our report on working with AI agents](ai/report.md)
- [Game design](docs/game-design.md) and [architecture](docs/architecture.md)
- [Task board](https://github.com/orgs/software-students-fall2026/projects/141/views/1) and [how we work](docs/workflow.md)
