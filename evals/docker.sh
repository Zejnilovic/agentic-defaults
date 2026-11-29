#!/usr/bin/env bash
# Runs a command in the kit-eval container (evals/Dockerfile), with a run's work folder at /work
# and its Claude Code config folder at /home/eval/.claude. Use it as the runner's --agent and --exec:
#
#   python3 evals/run.py --agent "bash $PWD/evals/docker.sh {work} {config} claude" \
#     --exec "bash $PWD/evals/docker.sh {work} {config}" --task ...
#
# Only CLAUDE_CODE_OAUTH_TOKEN goes in: from the environment, or else from the file
# ${KIT_EVAL_TOKEN_FILE:-~/.config/kit-eval/oauth-token}, which holds what `claude setup-token` printed.
# No API key, SSH key or GitHub token goes in, and the container's user is not root.
set -eu

if [ $# -lt 3 ]; then
  echo "usage: docker.sh WORK CONFIG COMMAND [ARG...]" >&2
  exit 2
fi
work=$1
config=$2
shift 2

token_file=${KIT_EVAL_TOKEN_FILE:-$HOME/.config/kit-eval/oauth-token}
if [ -z "${CLAUDE_CODE_OAUTH_TOKEN:-}" ] && [ -r "$token_file" ]; then
  CLAUDE_CODE_OAUTH_TOKEN=$(tr -d '[:space:]' <"$token_file")
fi
# Passed by name, so the token never shows up in the process list.
export CLAUDE_CODE_OAUTH_TOKEN=${CLAUDE_CODE_OAUTH_TOKEN:-}

mkdir -p "$config"
exec docker run --rm \
  --user "$(id -u):$(id -g)" \
  -v "$work:/work" -v "$config:/home/eval/.claude" -w /work \
  -e CLAUDE_CODE_OAUTH_TOKEN -e CLAUDE_CONFIG_DIR=/home/eval/.claude \
  "${KIT_EVAL_IMAGE:-kit-eval}" "$@"
