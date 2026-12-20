#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
RUN_APP=false

case "${1:-}" in
  --run|-r)
    RUN_APP=true
    ;;
  --help|-h)
    cat <<'EOF'
Usage: bash install.sh [--run]

  --run, -r  Install requirements, then start YPISHER.I
  --help, -h Show this help
EOF
    exit 0
    ;;
  "")
    ;;
  *)
    echo "Unknown option: $1"
    echo "Usage: bash install.sh [--run]"
    exit 1
    ;;
esac

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 is required. Install it with your distribution package manager."
  exit 1
fi

if ! command -v apt-get >/dev/null 2>&1; then
  echo "This installer supports Debian-based Linux distributions with apt."
  exit 1
fi

packages=()
if ! python3 -c 'import rich' >/dev/null 2>&1; then
  packages+=(python3-rich)
fi
if ! command -v php >/dev/null 2>&1; then
  packages+=(php-cli)
fi
if ((${#packages[@]})); then
  apt=(apt-get)
  if [ "$(id -u)" -ne 0 ]; then
    if ! command -v sudo >/dev/null 2>&1; then
      echo "Install requires root privileges or sudo to add: ${packages[*]}"
      exit 1
    fi
    apt=(sudo apt-get)
  fi
  "${apt[@]}" update
  "${apt[@]}" install -y "${packages[@]}"
fi

mkdir -p "${SCRIPT_DIR}/data/sessions" "${SCRIPT_DIR}/reports" "${SCRIPT_DIR}/logs" "${SCRIPT_DIR}/captured_imgs"
if [ ! -f "${SCRIPT_DIR}/data/consent_records.json" ]; then
  printf '[]\n' > "${SCRIPT_DIR}/data/consent_records.json"
fi
chmod 700 "${SCRIPT_DIR}/data" "${SCRIPT_DIR}/data/sessions" "${SCRIPT_DIR}/reports" \
  "${SCRIPT_DIR}/logs" "${SCRIPT_DIR}/captured_imgs"
chmod 600 "${SCRIPT_DIR}/data/consent_records.json"
chmod +x "${SCRIPT_DIR}/Ypisher.sh" "${SCRIPT_DIR}/install.sh"
if [ -f "${SCRIPT_DIR}/run.sh" ]; then
  chmod +x "${SCRIPT_DIR}/run.sh"
fi

if "$RUN_APP"; then
  echo "Installation complete. Starting YPISHER.I..."
  exec bash "${SCRIPT_DIR}/Ypisher.sh"
fi

echo "Installation complete."
echo "Start the app with: ./Ypisher.sh"
