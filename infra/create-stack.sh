#!/usr/bin/env bash
# Creates, or updates, the whole AWS deployment from infra/aws.yml in the account you are
# signed in to, then points GitHub's deploys at it. Sign in first with `aws login`.
# Usage: bash infra/create-stack.sh [image tag]
# Without a tag, an existing stack keeps the commit both services run now, and a new stack gets
# the newest commit that has both images on Docker Hub. No secret is ever printed.
set -euo pipefail
cd "$(dirname "$0")/.."

export AWS_REGION=us-east-2 AWS_DEFAULT_REGION=us-east-2
STACK=nocnoc
DOCKERHUB_USERNAME=23matthewc

tags() {
  curl -fsS "https://hub.docker.com/v2/repositories/$DOCKERHUB_USERNAME/$1/tags?page_size=100&ordering=last_updated" |
    python3 -c 'import json, re, sys; print("\n".join(t["name"] for t in json.load(sys.stdin)["results"] if re.fullmatch("[0-9a-f]{40}", t["name"])))'
}
# Each workflow builds only when its own service changed, so the newest tags differ.
newest_shared_tag() {
  grep -Fx -m 1 -f <(tags submission-service) <(tags game-web) ||
    { echo "No commit has both images on Docker Hub. Pass one as the argument." >&2; exit 1; }
}

account=$(aws sts get-caller-identity --query Account --output text)
echo "Account $account, $AWS_REGION"

# The six production values, made once. MONGO_URI is written last, so a half-finished run makes them all again.
# The value goes through stdin, so it never shows in the list of running processes.
put_secret() {
  printf '%s' "$2" | aws ssm put-parameter --name "/nocnoc/prod/$1" --type SecureString --overwrite --value file:///dev/stdin > /dev/null
}
has_uri=$(aws ssm get-parameters --names /nocnoc/prod/MONGO_URI --query 'length(Parameters)' --output text)
if [ "$has_uri" = 0 ]; then
  token() { python3 -c 'import secrets; print(secrets.token_urlsafe(48))'; }
  app_password=$(token)
  put_secret SECRET_KEY "$(token)"
  put_secret MONGO_ROOT_USER nocnoc-root
  put_secret MONGO_ROOT_PASSWORD "$(token)"
  put_secret MONGO_APP_USER homework-app
  put_secret MONGO_APP_PASSWORD "$app_password"
  put_secret MONGO_URI "mongodb://homework-app:$app_password@mongo.nocnoc.local:27017/?authSource=admin"
  echo "Made the six Parameter Store values."
fi

# Only a missing stack counts as none. Any other error stops here, before the network is looked up again.
if ! status=$(aws cloudformation describe-stacks --stack-name "$STACK" --query 'Stacks[0].StackStatus' --output text 2>&1); then
  case "$status" in
    *"does not exist"*) status=NONE ;;
    *) echo "$status" >&2; exit 1 ;;
  esac
fi
# A run stopped while making its first change set leaves a stack that was never created.
if [ "$status" = REVIEW_IN_PROGRESS ]; then
  status=NONE
fi
if [ "$status" = ROLLBACK_COMPLETE ]; then
  # A failed first creation leaves an empty stack that cannot be updated.
  aws cloudformation delete-stack --stack-name "$STACK"
  aws cloudformation wait stack-delete-complete --stack-name "$STACK"
  status=NONE
fi

# The workflows deploy straight to ECS, so the stack's own ImageTag can be older than what runs.
# An update without a tag reads the live images instead, so it never undoes a deploy or a rollback.
live_tags() {
  game=$(aws ecs describe-express-gateway-service --service-arn "arn:aws:ecs:$AWS_REGION:$account:service/$STACK/game-web" \
    --query 'service.activeConfigurations[0].primaryContainer.image' --output text)
  definition=$(aws ecs describe-services --cluster "$STACK" --services submission-service --query 'services[0].taskDefinition' --output text)
  submission=$(aws ecs describe-task-definition --task-definition "$definition" --query 'taskDefinition.containerDefinitions[0].image' --output text)
  if [ "${game##*:}" != "${submission##*:}" ]; then
    echo "game-web runs ${game##*:} and submission-service runs ${submission##*:}. The template takes one tag" >&2
    echo "for both: pass a commit that has both images, then press Run workflow for each service." >&2
    exit 1
  fi
  echo "${game##*:}"
}
if [ -n "${1:-}" ]; then
  image_tag=$1
elif [ "$status" = NONE ]; then
  image_tag=$(newest_shared_tag)
else
  image_tag=$(live_tags)
fi
# set -e does not reach inside $(...), so a failed AWS call there leaves an empty or odd tag.
if [[ ! $image_tag =~ ^[0-9a-f]{40}$ ]]; then
  echo "Not a full commit SHA: '$image_tag'" >&2
  exit 1
fi
echo "Images: $image_tag"
network=""
if [ "$status" = NONE ]; then
  vpc=$(aws ec2 describe-vpcs --filters Name=is-default,Values=true --query 'Vpcs[0].VpcId' --output text)
  if [ "$vpc" = None ]; then
    vpc=$(aws ec2 create-default-vpc --query Vpc.VpcId --output text)
  fi
  zones=$(aws ec2 describe-instance-type-offerings --location-type availability-zone \
    --filters Name=instance-type,Values=t4g.small --query 'InstanceTypeOfferings[].Location' --output text | tr '\t' ',')
  subnets=$(aws ec2 describe-subnets --filters "Name=vpc-id,Values=$vpc" "Name=availability-zone,Values=$zones" \
    --query 'sort_by(Subnets, &AvailabilityZone)[].SubnetId' --output text | tr '\t' ',')
  network="VpcId=$vpc SubnetIds=$subnets"
fi

echo "Creating or updating the stack. A first creation takes about 20 minutes."
# shellcheck disable=SC2086 # $network is two words, or none
if ! aws cloudformation deploy --stack-name "$STACK" --template-file infra/aws.yml \
  --capabilities CAPABILITY_NAMED_IAM --no-fail-on-empty-changeset \
  --parameter-overrides "DockerHubUsername=$DOCKERHUB_USERNAME" "ImageTag=$image_tag" $network; then
  echo "The stack failed. Its newest errors:"
  aws cloudformation describe-stack-events --stack-name "$STACK" --no-paginate \
    --query 'StackEvents[?contains(ResourceStatus, `FAILED`)].[LogicalResourceId, ResourceStatusReason]' \
    --output text | head -5
  exit 1
fi

output() {
  aws cloudformation describe-stacks --stack-name "$STACK" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text
}
gh variable set AWS_DEPLOY_ROLE_ARN --body "$(output DeployRoleArn)"
gh variable set AWS_REGION --body "$AWS_REGION"
echo "GitHub now deploys to this account. The game: $(output GameAddress)"
