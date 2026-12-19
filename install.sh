#!/usr/bin/env bash
set -euo pipefail

if [ -z "${BASH_VERSION:-}" ]; then
  echo "Run this installer with Bash: bash install.sh" >&2
  exit 1
fi

if [[ "$(uname -s)" != "Linux" ]]; then
  echo "This installer supports Linux. On Windows, install requirements.txt with Python." >&2
  exit 1
fi

PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

for script in install.sh run.sh ypisher; do
  if [[ -f "$script" ]] && LC_ALL=C grep -q $'\r' "$script"; then
    echo "Line-ending error: $script contains CRLF. Convert it to LF, then retry." >&2
    exit 1
  fi
done
chmod +x "$PROJECT_DIR/install.sh" "$PROJECT_DIR/run.sh" "$PROJECT_DIR/ypisher"

if [[ -r /etc/os-release ]]; then
  . /etc/os-release
fi
DISTRO="${ID:-unknown}"
case "$DISTRO ${ID_LIKE:-}" in
  *kali*|*debian*|*ubuntu*|*raspbian*) DISTRO_FAMILY="debian" ;;
  *fedora*|*rhel*|*centos*|*rocky*|*almalinux*) DISTRO_FAMILY="rpm" ;;
  *arch*|*manjaro*) DISTRO_FAMILY="arch" ;;
  *opensuse*|*suse*) DISTRO_FAMILY="suse" ;;
  *alpine*) DISTRO_FAMILY="alpine" ;;
  *) DISTRO_FAMILY="other" ;;
esac
echo "Detected Linux distribution: $DISTRO (${DISTRO_FAMILY} package family)."

find_package_manager() {
  local manager
  for manager in apt-get dnf zypper pacman yum apk; do
    if command -v "$manager" >/dev/null 2>&1; then
      printf '%s\n' "$manager"
      return 0
    fi
  done
  return 1
}

run_as_root() {
  if [[ "$(id -u)" -eq 0 ]]; then
    "$@"
  elif command -v sudo >/dev/null 2>&1; then
    sudo "$@"
  else
    echo "Root access or sudo is required to install Python support." >&2
    return 1
  fi
}

install_python_support() {
  local manager="$1"
  echo "Installing Python and virtual-environment support using $manager."
  case "$manager" in
    apt-get)
      run_as_root apt-get update
      run_as_root apt-get install -y python3 python3-venv
      ;;
    dnf) run_as_root dnf install -y python3 ;;
    yum) run_as_root yum install -y python3 ;;
    pacman) run_as_root pacman -S --needed --noconfirm python python-pip ;;
    zypper) run_as_root zypper --non-interactive install python3 python3-pip ;;
    apk) run_as_root apk add --no-cache python3 py3-pip ;;
    *)
      echo "Unsupported package manager: $manager" >&2
      return 1
      ;;
  esac
}

select_python() {
  local candidate
  for candidate in python3 python; do
    if command -v "$candidate" >/dev/null 2>&1 &&
      "$candidate" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)' 2>/dev/null; then
      PYTHON_BIN="$(command -v "$candidate")"
      return 0
    fi
  done
  PYTHON_BIN=""
  return 1
}

PACKAGE_MANAGER="$(find_package_manager)" || {
  echo "No supported package manager found (apt, dnf, yum, pacman, zypper, apk)." >&2
  echo "Install Python 3.9+ and virtual-environment support, then retry." >&2
  exit 1
}

if ! select_python; then
  install_python_support "$PACKAGE_MANAGER"
  select_python || {
    echo "Python 3.9 or newer is required. Install it, then rerun this installer." >&2
    exit 1
  }
fi

if ! "$PYTHON_BIN" -m venv --help >/dev/null 2>&1; then
  install_python_support "$PACKAGE_MANAGER"
fi

mkdir -p "$PROJECT_DIR/data" "$PROJECT_DIR/reports"
VENV_DIR="$PROJECT_DIR/.venv"
if [[ ! -x "$VENV_DIR/bin/python" ]]; then
  if ! "$PYTHON_BIN" -m venv "$VENV_DIR"; then
    if [[ "$PACKAGE_MANAGER" == "apt-get" ]]; then
      echo "Virtual environment creation failed; installing Debian venv support and retrying." >&2
      run_as_root apt-get update
      run_as_root apt-get install -y python3-venv
      if ! "$PYTHON_BIN" -m venv "$VENV_DIR"; then
        echo "Could not create the virtual environment after installing python3-venv." >&2
        exit 1
      fi
    else
      echo "Could not create the virtual environment. Install your distribution's venv support and retry." >&2
      exit 1
    fi
  fi
fi

VENV_PYTHON="$VENV_DIR/bin/python"
"$VENV_PYTHON" -m pip install --upgrade pip
"$VENV_PYTHON" -m pip install -r "$PROJECT_DIR/requirements.txt"
"$VENV_PYTHON" -m pip check
"$VENV_PYTHON" -c 'import flask, rich, colorama; import database; database.initialize(); print("Dependencies verified; SQLite database initialized.")'

echo "Installation complete."
echo "Launch the CLI: ./ypisher"
echo "Start the local web server: ./ypisher --serve"
