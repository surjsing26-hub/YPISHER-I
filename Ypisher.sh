#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 is required."
  exit 1
fi

if ! python3 -c 'import rich' >/dev/null 2>&1 || ! command -v php >/dev/null 2>&1; then
  echo "Installing missing local CLI requirements..."
  bash "${SCRIPT_DIR}/install.sh"
fi

exec python3 "${SCRIPT_DIR}/main.py" "$@"
