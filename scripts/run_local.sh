#!/usr/bin/env bash
set -euo pipefail
export QLORA_MEMORY_LAB_CONFIG=${QLORA_MEMORY_LAB_CONFIG:-config/development.toml}
PYTHONPATH=src exec python -m qlora_memory_lab serve "$@"
