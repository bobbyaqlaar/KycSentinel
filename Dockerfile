# syntax=docker/dockerfile:1
# KYC Sentinel worker image.
#
# Buildable from THIS repo alone (framework G6). It used to require building
# from the parent directory so it could `COPY AgenticFramework/runtime` —
# the runtime wasn't installable, so it had to be vendored in by hand:
#     docker build -f KYC_Sentinel/Dockerfile -t kyc-sentinel .   # old
#
# Now (AgentSmith is private — the pinned install needs a read token, passed as
# a BuildKit secret; see the dependency layer below):
#     DOCKER_BUILDKIT=1 docker build \
#       --secret id=agentsmith_token,env=AGENTSMITH_READ_TOKEN -t kyc-sentinel .
#
# Pin the framework by ref in requirements.txt for reproducible builds; for
# local development against a live checkout, mount it and set AGENTSMITH_DIR
# (agents/_framework.py prefers an explicit AGENTSMITH_DIR over the installed
# copy, so your edits take effect without reinstalling):
#     docker run -v /path/to/AgenticFramework:/agentsmith \
#                -e AGENTSMITH_DIR=/agentsmith kyc-sentinel
FROM python:3.11-slim

WORKDIR /app

# git is required for pip to clone the agentsmith-runtime git+https dependency
# below (python:3.11-slim doesn't ship it).
RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

# Dependency layer first so source edits don't invalidate the pip cache.
#
# AgentSmith is a PRIVATE repository, so the pinned git+https install needs a
# read token. It arrives as a BuildKit secret, never a build arg: a build arg
# is recorded in the image history, a secret mount exists only for this one
# RUN. The credential is passed to git through GIT_CONFIG_* environment
# variables of this RUN — nothing is written to disk, so no layer can keep it.
#
#     DOCKER_BUILDKIT=1 docker build \
#       --secret id=agentsmith_token,env=AGENTSMITH_READ_TOKEN -t kyc-sentinel .
#
# Without the secret the install is attempted anonymously, which works only
# while bobbyaqlaar/AgentSmithPvt is public.
COPY requirements.txt .
RUN --mount=type=secret,id=agentsmith_token,required=false \
    if [ -s /run/secrets/agentsmith_token ]; then \
      export GIT_CONFIG_COUNT=1 \
             GIT_CONFIG_KEY_0="url.https://x-access-token:$(cat /run/secrets/agentsmith_token)@github.com/bobbyaqlaar/AgentSmithPvt.insteadOf" \
             GIT_CONFIG_VALUE_0="https://github.com/bobbyaqlaar/AgentSmithPvt"; \
    fi; \
    pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["python3", "worker.py"]
