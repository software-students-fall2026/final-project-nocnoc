# Deployment

The game runs on AWS, built from one template, `infra/aws.yml`. Every merge to `main` tests, builds, pushes to Docker Hub and deploys by itself. The system is described in [architecture.md](architecture.md).

The live server is kept for about two weeks, for the class and the hand-in, and then deleted. Data in it is not protected: a schema change starts a fresh database (see [A new database](#a-new-database)).

The game runs in Rishi's AWS project `nocnoc-homework-please` (account `339373027300`). Anyone with write access to this repository can redeploy it, and anyone with full access to the project can rebuild it: see [Redeploy](#redeploy). Matthew (@23matthewc) wrote the template and both workflows, and built the first stack by hand in his own account, as [Setup, for Matthew](#setup-for-matthew) describes. That account no longer serves the game.

## Why AWS

The course asks for Digital Ocean. Our referral credits did not work, and the professor allowed AWS instead. Only AWS and Digital Ocean are allowed, so the database runs on AWS too, not on a third-party service such as MongoDB Atlas. The decision is in `ai/decisions.md`.

AWS App Runner, the service most like Digital Ocean's App Platform, stopped taking new customers on 2026-04-30. We use what AWS recommends instead: **ECS Express Mode**, which runs a container behind an HTTPS load balancer, with autoscaling, and gives it a free `https://<name>.ecs.us-east-2.on.aws` address. We have no domain of our own and do not buy one.

## What runs where

```mermaid
flowchart LR
  B[Browser] -->|HTTPS, on.aws address| L[Load balancer]
  L --> G[game-web, 1 to 6 copies]
  G -->|HTTP, submission-service.nocnoc.local| S[submission-service, 1 to 3 copies]
  G -->|mongo.nocnoc.local| M[(MongoDB on one EC2 machine)]
```

Everything is in `us-east-2` (Ohio), in the account's default network. The AWS account's organization denies every request in `us-east-1`, so we moved (see `ai/decisions.md`, 2026-12-16).

| Part | AWS service | Size | Copies | Reachable from |
| --- | --- | --- | --- | --- |
| game-web | ECS Express Mode service, on Fargate | 0.5 vCPU, 1 GB | 1 to 6, scaling at 50% CPU | The internet, only through the load balancer over HTTPS |
| submission-service | Plain ECS service on Fargate, no load balancer | 0.5 vCPU, 1 GB | 1 to 3, scaling at 50% CPU | game-web only, at `submission-service.nocnoc.local:8000` |
| MongoDB | One EC2 machine, running the official `mongo:8.0` image with Docker | `t4g.small` (2 GB), 20 GB disk | 1 | game-web only, at `mongo.nocnoc.local:27017` |

- The internal names come from one private AWS Cloud Map namespace, `nocnoc.local`. submission-service has no load balancer of its own, which saves about $16 a month.
- Both images are `python:3.14-slim`, built for `linux/amd64`, and pulled straight from Docker Hub.
- gunicorn runs `--worker-class gthread --workers 2 --threads 4` in each copy, set in each Dockerfile's command. A copy serves 8 requests at once.
- game-web listens on port 8000, so its Express Mode container sets `ContainerPort: 8000`. Express Mode's default is 80.
- Each service checks its own health with `python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"`. The slim image has no `curl`. The same command is the health check in compose.
- MongoDB has no backups. The disk is deleted with the template at the end.

### Why this size

Sized for the whole class, about 150 people, signing in and playing at once.

| Load | Cost | Where it lands |
| --- | --- | --- |
| Signing in | werkzeug's scrypt: 38 ms of CPU and 32 MB per check on a laptop, about twice that on Fargate | game-web. 150 sign-ins at once are about 12 CPU-seconds. |
| Story mode | One request every 3 to 5 seconds per player, each one indexed read and at most one update. No polling. | game-web and MongoDB. 150 players are 30 to 50 requests a second. |
| Starting a day | One `POST /api/batches` per player. Seeds differ, so nothing can be cached. | submission-service. A class pressing Start together is the busiest moment. |
| Lounges | Each screen polls every 2 seconds. A full Lounge of 11 is about 5 small requests a second. | game-web and MongoDB |

Autoscaling takes a few minutes to add a copy, too slow for a class that starts together. So the template has two settings, `GameWebMinCopies` (normally 1) and `SubmissionMinCopies` (normally 1). An hour before a class demo, raise them to 3 and 2, and lower them after. See [Demo day](#demo-day).

**What breaks first.** Checked against the code on 2026-12-15:

- Signing in and registering queue first: scrypt is CPU-bound, so 150 at once need the extra copies above.
- submission-service builds a batch and a rulebook in under 1 ms. New story and Next day each ask it for a batch, and Start shift asks for the batch again and the rulebook. When it is slow, game-web waits up to 5 seconds for each answer (`SECONDS_TO_WAIT` in `mailroom_client.py`) and holds a worker the whole time, so Start shift can hold one for about 10 seconds. When it is down, the first call fails, often at once, and the player sees an error.
- MongoDB is not close to a limit. Every read and write goes through an index: `players.username`, `lounges.code`, the Lounges a player hosts or sits in, and packs by author and slot. TTL indexes delete packs and Lounges, so those collections stay small. A Lounge poll is one read without the text bodies, and writes only when time runs out or, for the host, once a minute.
- submission-service keeps nothing between requests and reads its content once at startup, so more copies only add capacity.

game-web keeps nothing between requests, so any copy can answer any request, and capacity is a setting, not a redesign. The rules that keep it so are in [architecture.md](architecture.md#running-many-lounges).

### What it costs

| Item | About, per month at the normal size |
| --- | --- |
| Load balancer | $20 |
| game-web, per copy | $18 |
| submission-service, per copy | $18 |
| MongoDB machine and disk | $14 |
| Public IP addresses, 5 to 9, depending on how many subnets the load balancer uses | $18 to $32 |
| Cloud Map, Parameter Store, budgets | under $1 |
| **Total** | **about $90 to $105**, so **about $45 to $55 for two weeks** |

The $100 that a new AWS account gets at sign-up covers it. A demo day adds a dollar or two.

## Security

| Area | What we do |
| --- | --- |
| HTTPS | The load balancer ends HTTPS with a certificate AWS manages. Plain HTTP is not served to players. |
| Headers | game-web adds HSTS (`max-age=31536000`), `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin` and the CSP `default-src 'self'; form-action 'self'; base-uri 'self'; frame-ancestors 'none'` to every response, as Caddy used to. The pages contain no inline scripts or styles. |
| Proxy headers | game-web trusts only `X-Forwarded-Proto` from the load balancer (`ProxyFix(x_proto=1)`). It does not trust `X-Forwarded-Host`, because the load balancer passes on a visitor's own. The `Host` header arrives as the visitor sent it to our address. |
| Network | Security groups: the load balancer accepts 443 from anyone; game-web accepts 8000 only from the load balancer's security group, which Express Mode makes (see setup step 4); submission-service accepts 8000 only from game-web; MongoDB accepts 27017 only from game-web. Nothing accepts SSH. |
| MongoDB machine | No SSH and no key pair. A person reaches it only through AWS Session Manager in the console. |
| Containers | Each Dockerfile runs the app as a non-root user. |
| MongoDB | A user and password are required. game-web connects as an app user with `readWriteAnyDatabase`, not as root, so a new database name needs no new grant. MongoDB is reachable only from game-web. |
| Session | The cookie is named `__Host-session`, and is `Secure`, `HttpOnly`, `SameSite=Lax` and host-only (no `Domain`, so only our exact address gets it), and lasts 7 days after the last visit. Its `session_token` is checked against the player on every request. `SECRET_KEY` is long and random, and the same for every copy. |
| Other websites | Every `POST` is refused with 403 when `Sec-Fetch-Site` is `cross-site` or `same-site`, or `Origin` is not ours. |
| Address | `*.on.aws` is shared with every AWS customer, and `ecs.us-east-2.on.aws` is not on the Public Suffix List, so every other Express Mode site counts as `same-site` with ours. Two defences: the check above refuses `same-site` and compares `Origin` exactly, and the `__Host-` prefix makes browsers refuse a session cookie set by any other address, so another site cannot plant one on our players. |
| CI | GitHub Actions signs in to AWS with OIDC: GitHub hands each run a short-lived token that AWS trusts, so there are no AWS keys anywhere. Its role can only update our two services and pass each service its own roles. |
| Secrets | See [Where every value lives](#where-every-value-lives). Never in the repository, an image, a prompt or a transcript. |
| Uploads | Size and count limits, `.json` only, always shown as plain text. |

## Where every value lives

There are exactly seven environment variables. A new one needs an entry in `ai/decisions.md` and a row here.

| Variable | Read by | In production | Locally |
| --- | --- | --- | --- |
| `SECRET_KEY` | game-web | Parameter Store, `/nocnoc/prod/SECRET_KEY` | `.env.example` |
| `MONGO_URI` | game-web | Parameter Store, `/nocnoc/prod/MONGO_URI` | `.env.example` |
| `SUBMISSION_URL` | game-web | The template, in plain sight: `http://submission-service.nocnoc.local:8000` | `.env.example`: `http://submission-service:8000` |
| `MONGO_ROOT_USER` | MongoDB | Parameter Store, `/nocnoc/prod/MONGO_ROOT_USER` | `.env.example` |
| `MONGO_ROOT_PASSWORD` | MongoDB | Parameter Store, `/nocnoc/prod/MONGO_ROOT_PASSWORD` | `.env.example` |
| `MONGO_APP_USER` | MongoDB's first-boot script | Parameter Store, `/nocnoc/prod/MONGO_APP_USER` | `.env.example` |
| `MONGO_APP_PASSWORD` | MongoDB's first-boot script | Parameter Store, `/nocnoc/prod/MONGO_APP_PASSWORD` | `.env.example` |

submission-service reads none. gunicorn's settings are in the Dockerfiles, not the environment.

`MONGO_URI` never names our database. It is `mongodb://<app user>:<app password>@mongo.nocnoc.local:27017/?authSource=admin`, where `authSource=admin` only says where the user is stored. The database name lives in the code (see [A new database](#a-new-database)).

### The four places

1. **GitHub**, in the repository's Settings, Secrets and variables, Actions. The Docker Hub secrets were entered by Matthew, and `infra/create-stack.sh` sets the two variables. Only the workflows read them, and GitHub masks them in logs.

    | Kind | Name | Value |
    | --- | --- | --- |
    | Secret | `DOCKERHUB_USERNAME` | The Docker Hub account |
    | Secret | `DOCKERHUB_TOKEN` | A Docker Hub access token with Read & Write rights |
    | Variable | `AWS_REGION` | `us-east-2` |
    | Variable | `AWS_DEPLOY_ROLE_ARN` | The role the workflows sign in as, from the template's outputs. An identifier, not a password. |

2. **AWS Parameter Store**, in Systems Manager, `us-east-2`. The six `/nocnoc/prod/` values above, each a `SecureString` encrypted with AWS's free default key. `infra/create-stack.sh` makes them once, with random passwords and secret key and fixed user names, and never prints them. ECS hands game-web its two when a copy starts. The MongoDB machine reads its four at first boot. Each has a role that can read only its own values. The workflows' role cannot read them directly. It could still register a container that loads them, so anyone who can merge a workflow change can reach them: that is why `.github/` needs a code owner's approval. A change to `infra/` does nothing until a person with full AWS access runs the template.
3. **The template**, `infra/aws.yml`, committed: `SUBMISSION_URL`, the sizes, the copy counts and the image names. Nothing secret.
4. **Your own computer**: `.env.example`, committed, holds dummy values that work locally as they are. A person may keep their own `.env`, which is never committed and which agents never read. Production secrets never exist on anyone's laptop.

## How a change reaches players

1. A pull request merges to `main`.
2. The service's workflow runs `black --check`, `pylint` and `pytest --cov=app --cov-fail-under=100`.
3. It builds the image and pushes it to Docker Hub as `latest` and as the full commit SHA.
4. It signs in to AWS with OIDC and points its service at the image tagged with that SHA.
5. ECS rolls the new version out, and rolls it back by itself if it fails:
    - **game-web**, on Express Mode, is a canary: new copies take 5% of traffic, then all of it after 3 minutes, and the old ones stop after 3 more. If more than 1% of responses are errors (4xx and 5xx together) twice within 3 minutes, it rolls back. A deploy takes about 7 minutes.
    - **submission-service** replaces copies once the new ones pass their health check, and its circuit breaker (ECS's automatic stop-and-undo for a deployment that keeps failing) rolls back to the last version that worked.
6. The workflow waits until the service is stable, so a green run means the new version is live.

game-web's rollback counts 4xx, and normal play makes some: a wrong password is 400, a missing page 404. game-web therefore serves `/favicon.ico`, so every browser visit does not add a 404. Do not merge to `main` while a class is playing: with little traffic, a few wrong passwords can roll back a good deploy, and a canary during play is the riskiest moment.

Every deploy is pinned to a commit. To go back, re-run the deploy job of an older commit's workflow run, or revert the pull request.

The template takes the image tag as a setting, `ImageTag`, default `latest`, one tag for both services. Running the template again redeploys the images whenever `ImageTag` differs from the stack's last value. The workflows deploy straight to ECS without touching the stack, so the stack's own `ImageTag` falls behind. `infra/create-stack.sh` therefore reads the commit both services run now and passes that, so an update never undoes a deploy or a rollback. When the two services run different commits, because a merge changed only one of them, it stops and asks for a commit that has both images.

## Redeploy

- **The app, by anyone with write access to this repository.** In the Actions tab, pick `game-web` or `submission-service`, then Run workflow on `main`. It tests, builds, pushes and deploys `main`'s newest commit, as a merge does. Re-running an older run's deploy job goes back to that commit.
- **Everything, by anyone with full access to the AWS project.** Sign in with `aws login --region us-east-2`, picking `nocnoc-homework-please`, then run `bash infra/create-stack.sh`. It makes the six Parameter Store values if they are missing, creates or updates the `nocnoc` stack from `infra/aws.yml`, and points the GitHub variables at it. A first creation takes about 20 minutes. A first creation uses the newest commit that has both images on Docker Hub, and an update keeps the commit both services run now. To choose, pass a commit SHA that has both images, then press Run workflow for each service to bring both up to `main`. An update keeps the stack's network, so the MongoDB machine and its data stay.

## The two workflows

One workflow per custom subsystem: `.github/workflows/game-web.yml` and `.github/workflows/submission-service.yml`. Each runs on push and pull request to `main` when the change touches its service's folder, its own workflow file or `pyproject.toml`, on a pushed tag `v*`, and when someone with write access presses Run workflow.

| Job | When | What |
| --- | --- | --- |
| test | Every run | `black --check`, `pylint`, then `pytest --cov=app --cov-fail-under=100` |
| build and push | A push to `main` or Run workflow on `main`, after test | Build the image and push it to Docker Hub as `latest` and the commit SHA |
| deploy | A push to `main` or Run workflow on `main`, after push | Sign in with OIDC (`permissions: id-token: write` on this job only) and update the service to the SHA image |
| release | A pushed `v*` tag | Copy that commit's SHA image to the version tag, for example `0.2.0`. It waits for the push job on `main` to build it. A commit that did not change the service has no image of its own, so the tag goes on `latest`: tag only `main`'s newest commit |

The deploy job has its own `concurrency` group for its service, `deploy-game-web` or `deploy-submission-service`, so one service never cancels the other's deploy.

- **submission-service** deploys with AWS's own actions, `aws-actions/amazon-ecs-render-task-definition` and `aws-actions/amazon-ecs-deploy-task-definition` with `wait-for-service-stability: true`, then checks the live task definition is the new one, since a rollback by the circuit breaker is stable too.
- **game-web** deploys with `aws ecs update-express-gateway-service`, giving the new image in `--primary-container`. It then polls `aws ecs list-service-deployments` until the new deployment is `SUCCESSFUL`, and fails on `STOPPED` or a rollback. `--monitor-resources` only prints progress and never fails a run, so a rolled-back canary would look green.
- Pin every action to a full commit hash, as in [library-rules.md](library-rules.md#github-actions).

### Badges

The top of `README.md` shows one badge per workflow, each linking to its runs, then one Docker Hub badge per image:

```markdown
[![game-web](https://github.com/software-students-fall2026/final-project-nocnoc/actions/workflows/game-web.yml/badge.svg)](https://github.com/software-students-fall2026/final-project-nocnoc/actions/workflows/game-web.yml)
[![submission-service](https://github.com/software-students-fall2026/final-project-nocnoc/actions/workflows/submission-service.yml/badge.svg)](https://github.com/software-students-fall2026/final-project-nocnoc/actions/workflows/submission-service.yml)
```

## Versions

We follow the course's [release management](https://knowledge.kitchen/content/courses/software-engineering/notes/release-management/) notes: semantic versions, `vX.Y.Z`.

- Every merge to `main` still deploys. A version marks a milestone. It does not hold back a deploy.
- We stay at `v0.Y.Z` while the game is being built, and tag `v1.0.0` at the hand-in.
- Bump `Y` for a new feature, `Z` for a fix. A version, once tagged, never moves.
- A person tags a commit on `main` and pushes the tag: `git tag -a v0.2.0 -m "v0.2.0"` and `git push origin v0.2.0`. Agents never push. The release job then adds the image tag `0.2.0` on Docker Hub, and the person adds a GitHub Release for the tag on the Releases page.

Docker Hub then shows, for each service, `latest`, one tag per commit SHA, and one per version.

## A new database

Data integrity and backward compatibility are not goals. A change that would break old documents starts a new, empty database instead of migrating.

1. The pull request changes the constant `DATABASE` in `game-web/app/login.py`, for example from `"homework"` to `"homework_2"`, and the tests that read the database by name.
2. The merge deploys as usual. New copies use the new database. MongoDB creates it on the first write, and our indexes are created just before the first save of each collection, so it needs no setup.
3. Players start fresh. Old session cookies stop working, because their player is not found.
4. No secret, variable or AWS setting changes. Nobody runs a delete command.

The old database stays on the disk until the template is deleted at the end, a few MB each. A rollback to an older commit goes back to it, with its data. To drop one sooner, see [Dropping an old database](#dropping-an-old-database).

Locally it works the same. `docker compose down -v` wipes everything.

## Run it locally

Local work runs with `docker compose`, without AWS, at `http://localhost:8000`. `docker-compose.yml` is for local work only. Production is the template.

| Service | Ports | Notes |
| --- | --- | --- |
| game-web | 8000, published | Health check on `/health` |
| submission-service | 8000, internal | Health check on `/health` |
| mongo | none | `mongo:8.0`. A named volume holds the data. Starts with a root user, and an init script in `mongo-init/` creates the app user in `admin` with `readWriteAnyDatabase`. |

The compose file writes no value. Each one is `${NAME:?}`, filled from the env file. The `:?` makes compose stop with an error when a value is missing, instead of starting MongoDB with an empty password.

The MongoDB volume keeps the users it was first started with. After switching env files, run `docker compose down -v` once, or sign-in fails.

The steps are in the README's [Run it locally](../README.md#run-it-locally).

Local accounts live only in your local MongoDB.

### For agents

Agents may build and run the whole system locally, with the dummy values in `.env.example`, to test their work.

- Run the unit tests with no Docker and no environment: `cd game-web && pytest`, and the same in `submission-service`. MongoDB is faked with mongomock.
- Run the whole system with `docker compose --env-file .env.example up --build -d`, check `/health` with `curl`, and drive pages with `curl` or the browser. Read output with `docker compose logs <service>` and `docker compose ps`. Stop with `docker compose down -v`.
- Never read `.env`, and never run `docker compose config`, `docker inspect`, `env` or `printenv`. They print values.
- Never put a real secret in `.env.example`. Its values are dummies, such as `SECRET_KEY=local-only-not-a-secret`.
- Never run the AWS CLI, open the AWS console, run the template or touch Parameter Store. Only a person with full access to the AWS project does, by hand or with `infra/create-stack.sh`.
- Never push a tag.
- Say in your report what you ran locally and what only the live server can show, such as HTTPS, the load balancer and autoscaling.

## Setup, for Matthew

You do this once, by hand. Agents never do any of it. It takes about two hours, most of it waiting.

### 1. Make the AWS account

1. Go to [aws.amazon.com](https://aws.amazon.com) and create a new account with **your NYU email**. The credits are only for new accounts: one that never had AWS before. Name it `nocnoc`.
2. Choose the **Free plan**. You get $100 in credits at sign-up, and up to $100 more for small tasks AWS lists on the console home page. We need about $50. AWS may ask for a card and a phone number to check who you are. The Free plan never charges the card.
3. The Free plan ends after 6 months or when the credits are used up, whichever comes first, and then **the account closes and the game goes offline**. The budgets below warn you long before that. To keep it running, upgrade to the Paid plan.
4. If a step below says a service is not available on the Free plan, upgrade to the Paid plan from the console's Cost and Usage widget. Your remaining credits carry over, and the card is charged only after they run out.
5. Never join an AWS Organization or set up Control Tower. Either one upgrades the account to the Paid plan by itself, so charges could start without you choosing it. Our account, from AWS's project sign-up, came inside an organization AWS runs. We did not join it, and it is what blocks `us-east-1`.

### 2. Lock it down

1. Turn on MFA for the root user (the account menu, Security credentials).
2. Create an IAM user for yourself, with console access, MFA and `AdministratorAccess`, and use it from now on instead of the root user. Make no access keys. Anything you need on a command line, run in **CloudShell**, the terminal in the console.
3. Create a second IAM user the same way for Rishi, so a demo is never blocked when you are away.
4. In Billing, Budgets, make a monthly cost budget with alerts at $10, $25 and $50 to your NYU email.
5. Pick `us-east-2` (Ohio) in the top bar, and keep it for everything.

### 3. Docker Hub, and the first images

The services cannot start until their images exist on Docker Hub, so push them before creating anything on AWS.

1. Make two public repositories in your Docker Hub account: `game-web` and `submission-service`.
2. Make an access token with Read & Write rights, for GitHub only.
3. In the repository's Settings, Secrets and variables, Actions, add `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN` and the variable `AWS_REGION`. This needs admin rights on the repository: if you do not have them, ask Rishi to give you access, or to type them in.
4. Build and push the first `latest` image of each service by hand, because the stack pulls `latest` and the workflows only push after #24 merges: `docker buildx build --platform linux/amd64 -t <user>/<service>:latest --push <service>`. From then on the workflows push every image.

### 4. Check what could not be checked yet

`AWS::ECS::ExpressGatewayService` was checked against the CloudFormation docs: it has `HealthCheckPath`, `ScalingTarget` (`MinTaskCount`, `MaxTaskCount`, `AutoScalingMetric: AVERAGE_CPU`, `AutoScalingTargetValue`), `PrimaryContainer.ContainerPort`, `PrimaryContainer.Secrets` (each a name and a Parameter Store ARN) and `NetworkConfiguration.SecurityGroups`. Two points are still open. Check them before writing the template, and tell Rishi if one does not hold, because the plan depends on them:

- That Express Mode, Fargate and the load balancer work on the Free plan.
- How to let only the load balancer reach game-web. Express Mode makes the load balancer and its security group itself, and gives the group only after the service exists. Plan a separate `AWS::EC2::SecurityGroupIngress` rule on game-web's group, and check in the console afterwards that port 8000 is not open to the internet, because game-web's copies have public addresses.

### 5. Put the secrets in Parameter Store

In Systems Manager, Parameter Store, create six parameters of type `SecureString` with the default key: `/nocnoc/prod/SECRET_KEY`, `/nocnoc/prod/MONGO_ROOT_USER`, `/nocnoc/prod/MONGO_ROOT_PASSWORD`, `/nocnoc/prod/MONGO_APP_USER`, `/nocnoc/prod/MONGO_APP_PASSWORD` and `/nocnoc/prod/MONGO_URI`.

- Make `SECRET_KEY` and the two passwords long and random, for example with `python3 -c "import secrets; print(secrets.token_urlsafe(48))"` in CloudShell. Use letters, digits, `-` and `_` only, so the URI needs no escaping.
- `MONGO_URI` is `mongodb://<app user>:<app password>@mongo.nocnoc.local:27017/?authSource=admin`.
- Never paste a value into a chat, a prompt, an issue or a file.

### 6. Create everything from the template

In CloudFormation, Create stack, upload `infra/aws.yml`, and name the stack `nocnoc`. Fill in your Docker Hub username, pick the default VPC and all of its subnets in zones that offer `t4g.small` (`aws ec2 describe-instance-type-offerings --location-type availability-zone-id --filters Name=instance-type,Values=t4g.small` lists them), and leave `ImageTag` at `latest` and the copy counts at 1. Before the first upload, put the current Amazon Linux 2023 arm64 AMI ID for `us-east-2` in the template's `MongoAmi` mapping, from the public parameter `/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-arm64`. Tick that it may create IAM roles. The template makes:

- the GitHub OIDC provider and the deploy role, trusted only when the token's audience is `sts.amazonaws.com` and its subject is `repo:software-students-fall2026@330174451/final-project-nocnoc@1487733609:ref:refs/heads/main`. The numbers are the organization's and the repository's GitHub IDs: the repository uses GitHub's immutable subjects, which `gh api repos/software-students-fall2026/final-project-nocnoc/actions/oidc/customization/sub` shows as its `sub_claim_prefix`. A subject with the plain names never matches, and every deploy fails with `Not authorized to perform sts:AssumeRoleWithWebIdentity`. Its `iam:PassRole` is limited to the two services' own roles, each only to `ecs-tasks.amazonaws.com` (with an `iam:PassedToService` condition). Adding `environment:` to a deploy job changes the token's subject and breaks this trust, so do not.
- the Cloud Map namespace `nocnoc.local` and its names `mongo` and `submission-service`
- the security groups in [Security](#security)
- the MongoDB machine, from an Amazon Linux AMI whose ID is written in the template. Never use AWS's "latest AMI" parameter: it changes over time, and a stack update would then replace the machine and delete the database. Its first-boot script enables Docker at boot, reads its four values from Parameter Store into a temporary env file, starts `mongo:8.0` with a named volume and `--restart unless-stopped`, creates the app user, deletes the file, and then signals CloudFormation (`cfn-signal`, with a `CreationPolicy` on the machine). The script never uses `set -x`, which would write the values to the boot log.
- the ECS cluster, the submission-service service and the game-web Express Mode service, with `/health` as its health check. game-web has `DependsOn` the MongoDB machine, so it starts only once MongoDB is ready. Otherwise its first health checks fail and CloudFormation deletes the whole stack.
- the roles each one needs, each reading only its own parameters

When it finishes, its Outputs show the game's address and the deploy role's ARN. If it fails, CloudFormation deletes what it made. Read the first red event in the stack's Events tab.

### 7. Connect GitHub

Add the variable `AWS_DEPLOY_ROLE_ARN`, from the stack's Outputs, next to the values from step 3.

### 8. Check it

1. Merge a pull request, or re-run the latest workflow on `main`. Both workflows go green, test, push and deploy.
2. Open the address from the Outputs. `/health` answers over HTTPS, and you can make an account and play.
3. The badges in the README are green.

### Demo day

An hour before a class plays, update the stack (Update, Use existing template) with `GameWebMinCopies` 3 and `SubmissionMinCopies` 2, and `ImageTag` set to the commit both services run now, shown in the last green deploy of each. If they differ, see [Redeploy](#redeploy). Set the copy counts back to 1 afterwards. Merge nothing to `main` while the class plays.

### Dropping an old database

Optional. In EC2, select the MongoDB machine, Connect, Session Manager, and run this with the old name in place of `homework_old`. The container already holds the root login, so you never type or see it:

```bash
sudo docker exec mongo sh -c 'mongosh --quiet -u "$MONGO_INITDB_ROOT_USERNAME" -p "$MONGO_INITDB_ROOT_PASSWORD" --authenticationDatabase admin --eval "db.getSiblingDB(\"homework_old\").dropDatabase()"'
```

Never drop the database the code names now.

### At the hand-in

The course asks for exact instructions for every configuration file kept out of the repository, sent to the course admins by the due date. Send them the link to [Run it locally](#run-it-locally): `.env.example` works as it is, so there is nothing secret to send.

### At the end

When the course is over, delete the `nocnoc` stack in CloudFormation. That deletes every part, the database included. Then delete the six parameters, and close the account from the account menu.

### If something goes wrong

- **A workflow's deploy fails:** the service stays on its last working version. Read the job's log, and the service's Events tab in ECS.
- **`/health` answers 503:** game-web cannot reach MongoDB. Check that the MongoDB machine is running and its container is up, through Session Manager. While MongoDB is down, every game-web copy fails its health check, and ECS keeps replacing them until it comes back.
- **The bill grows:** check the budget alert, then the copy counts.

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

[Containers](https://knowledge.kitchen/content/courses/software-engineering/notes/containers/), [continuous integration](https://knowledge.kitchen/content/courses/software-engineering/notes/continuous-integration/), [deployment](https://knowledge.kitchen/content/courses/software-engineering/notes/deployment/) and [release management](https://knowledge.kitchen/content/courses/software-engineering/notes/release-management/).
