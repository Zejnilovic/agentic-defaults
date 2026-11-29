# The container eval runs use: a pinned Claude Code and the tools the tasks need, and nothing
# from your home folder. evals/docker.sh starts it. Build: docker build -t kit-eval evals
FROM node:22-trixie-slim

# Change it on purpose and record why: results from different versions don't compare.
ARG CLAUDE_CODE_VERSION=2.1.332

RUN apt-get update \
 && apt-get install -y --no-install-recommends bash ca-certificates git make python3 python3-venv \
 && rm -rf /var/lib/apt/lists/* \
 && npm install -g "@anthropic-ai/claude-code@${CLAUDE_CODE_VERSION}" \
 && npm cache clean --force \
 && git config --system safe.directory '*' \
 && git config --system user.name "Eval Agent" \
 && git config --system user.email "eval-agent@example.invalid" \
 && mkdir -p /home/eval \
 && chmod 1777 /home/eval

ENV HOME=/home/eval
WORKDIR /work
