#!/usr/bin/env bash
# scripts/ci_local_judge.sh <model> <digest> — a CI runner's local judge.
#
# Installs a pinned Ollama, pulls the model, and refuses one whose digest is not
# the one that was measured: a tag can be re-pushed, and a pass mark belongs to
# the model it was measured on (models.yaml, `judge_*`). Everything lands in
# $JUDGE_HOME, which ci.yml caches, so a warm run downloads nothing. Each model has
# its own $JUDGE_HOME: two in one folder would put both in both caches.
set -euo pipefail

model="${1:?usage: ci_local_judge.sh <model> <digest>}"
digest="${2:?usage: ci_local_judge.sh <model> <digest>}"
version="0.40.22"
sha256="6145ff43ff5238ad5ff4ddec271f45ab87e6f068dd6be8c288b95417e78c4bc2"
home="${JUDGE_HOME:-$HOME/.local-judge}"
export OLLAMA_MODELS="$home/models"
mkdir -p "$home/ollama" "$OLLAMA_MODELS"

if [ ! -x "$home/ollama/bin/ollama" ]; then
  archive="$(mktemp)"
  curl -fsSL --retry 3 -o "$archive" \
    "https://github.com/ollama/ollama/releases/download/v${version}/ollama-linux-amd64.tar.zst"
  echo "$sha256  $archive" | sha256sum --check --status || { echo "::error::Ollama $version does not match its checksum"; exit 1; }
  # The runner has no GPU, and the CUDA and Vulkan libraries are most of the archive.
  tar --zstd -xf "$archive" -C "$home/ollama" --exclude='*cuda*' --exclude='*vulkan*'
  rm -f "$archive"
fi

# One judge at a time: a server started here for another model is stopped first.
pidfile="${RUNNER_TEMP:-/tmp}/local-judge.pid"
if [ -f "$pidfile" ]; then
  old="$(cat "$pidfile")"
  kill "$old" 2>/dev/null || true
  for _ in $(seq 1 30); do kill -0 "$old" 2>/dev/null || break; sleep 1; done
fi
if curl -fsS http://127.0.0.1:11434/api/version >/dev/null 2>&1; then
  echo "::error::something else is already answering on port 11434"
  exit 1
else
  OLLAMA_HOST=127.0.0.1:11434 nohup "$home/ollama/bin/ollama" serve >"${RUNNER_TEMP:-/tmp}/ollama.log" 2>&1 &
  echo $! >"$pidfile"
  for _ in $(seq 1 30); do
    curl -fsS http://127.0.0.1:11434/api/version >/dev/null 2>&1 && break
    sleep 1
  done
fi

pulled() {
  curl -fsS http://127.0.0.1:11434/api/tags | jq -r --arg m "$model" '.models[] | select(.name == $m) | .digest'
}
[ "$(pulled)" = "$digest" ] || "$home/ollama/bin/ollama" pull "$model" 2>&1 | tail -1
got="$(pulled)"
if [ "$got" != "$digest" ]; then
  echo "::error::$model is ${got:-missing}, not the $digest it was measured on. Measure the new one before moving the digest in ci.yml."
  exit 1
fi
echo "$model ${digest:0:12} is ready on Ollama $version"
