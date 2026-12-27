#!/usr/bin/env bash
set -euo pipefail
# Requires bash — do not change shebang to /bin/sh

REPO="chriswessells/local-memory-mcp"
BINARY="local-memory-mcp"
INSTALL_DIR="${INSTALL_DIR:-$HOME/.local/bin}"
WORK_DIR=""
BINARY_TMP=""

cleanup() {
  [ -z "$WORK_DIR" ] || rm -rf -- "$WORK_DIR"
  [ -z "$BINARY_TMP" ] || rm -f -- "$BINARY_TMP"
}

install_basic() {
  trap cleanup EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM

  # Platform detection
  local OS ARCH TARGET
  OS=$(uname -s)
  ARCH=$(uname -m)
  case "${OS}-${ARCH}" in
    Linux-x86_64)    TARGET="x86_64-unknown-linux-gnu" ;;
    Linux-aarch64)   TARGET="aarch64-unknown-linux-gnu" ;;
    Darwin-arm64)    TARGET="aarch64-apple-darwin" ;;
    *)
      echo "error: unsupported platform: ${OS}-${ARCH}"
      echo "Supported: Linux x86_64, Linux aarch64, macOS arm64"
      echo "Build from source: cargo install --path ."
      exit 1
      ;;
  esac

  # Find download tool
  local CURL="" WGET=""
  if command -v curl >/dev/null 2>&1; then
    CURL=1
  elif command -v wget >/dev/null 2>&1; then
    WGET=1
  else
    echo "error: curl or wget is required"
    exit 1
  fi

  download() {
    if [ -n "$CURL" ]; then
      curl --proto '=https' --tlsv1.2 -fsSL "$1" -o "$2"
    else
      wget --secure-protocol=TLSv1_2 -O "$2" "$1"
    fi
  }

  WORK_DIR=$(mktemp -d)
  local TARBALL="local-memory-mcp-${TARGET}.tar.gz"
  local BASE_URL="https://github.com/${REPO}/releases/latest/download"

  echo "Downloading ${BINARY} for ${TARGET}..."
  download "${BASE_URL}/${TARBALL}" "${WORK_DIR}/${TARBALL}" || {
    echo "error: download failed"
    echo "Manual download: ${BASE_URL}/${TARBALL}"
    exit 1
  }

  download "${BASE_URL}/SHA256SUMS.txt" "${WORK_DIR}/SHA256SUMS.txt" || {
    echo "error: failed to download checksums"
    exit 1
  }

  # Verify checksum
  local EXPECTED ACTUAL
  EXPECTED=$(awk -v archive="$TARBALL" '$2 == archive { print $1 }' "$WORK_DIR/SHA256SUMS.txt")
  if [ -z "$EXPECTED" ]; then
    echo "error: checksum not found for ${TARBALL}"
    exit 1
  fi

  if command -v sha256sum >/dev/null 2>&1; then
    ACTUAL=$(sha256sum "$WORK_DIR/$TARBALL" | awk '{print $1}')
  else
    ACTUAL=$(shasum -a 256 "$WORK_DIR/$TARBALL" | awk '{print $1}')
  fi

  if [ "$EXPECTED" != "$ACTUAL" ]; then
    echo "error: checksum mismatch"
    echo "  expected: ${EXPECTED}"
    echo "  actual:   ${ACTUAL}"
    exit 1
  fi

  # Extract and verify
  # Extract only the expected binary
  tar xzf "$WORK_DIR/$TARBALL" -C "$WORK_DIR" "$BINARY"
  if [ ! -f "$WORK_DIR/$BINARY" ] || [ -L "$WORK_DIR/$BINARY" ]; then
    echo "error: binary not found in archive"
    exit 1
  fi

  # Atomic install
  mkdir -p "$INSTALL_DIR"
  if [ -L "$INSTALL_DIR/$BINARY" ] || {
    [ -e "$INSTALL_DIR/$BINARY" ] && [ ! -f "$INSTALL_DIR/$BINARY" ]
  }; then
    echo "error: install destination is not a regular file: $INSTALL_DIR/$BINARY" >&2
    return 1
  fi
  BINARY_TMP=$(mktemp "$INSTALL_DIR/.$BINARY.XXXXXXXX")
  cp "$WORK_DIR/$BINARY" "$BINARY_TMP"
  chmod 0755 "$BINARY_TMP"
  mv -f -- "$BINARY_TMP" "$INSTALL_DIR/$BINARY"
  BINARY_TMP=""

  echo "Installed ${BINARY} to ${INSTALL_DIR}/${BINARY}"

  # PATH check
  case ":$PATH:" in
    *":$INSTALL_DIR:"*) ;;
    *) echo "Add to PATH: export PATH=\"${INSTALL_DIR}:\$PATH\"" ;;
  esac

  # MCP config
  cat <<EOF

Add to your MCP config:

{
  "mcpServers": {
    "local-memory": {
      "command": "${INSTALL_DIR}/${BINARY}",
      "args": []
    }
  }
}
EOF
}

usage() {
  cat <<'EOF'
Usage: bash install.sh [--profile basic]
       bash install.sh --profile standard|advanced --client codex \
         --project-root ABSOLUTE_PATH --state-dir ABSOLUTE_PATH \
         --codex-version 0.180.0 [--approve TOKEN]
       bash install.sh --remove|--recover --profile standard|advanced \
         --client codex --project-root ABSOLUTE_PATH --state-dir ABSOLUTE_PATH \
         [--approve TOKEN]

Basic (default) installs the server without prompting or changing client files.
Standard (recommended) adds project instructions and the persistent-memory skill.
Advanced adds the supported Codex startup hook and leaves hook trust to you.

For Standard and Advanced, run from a reviewed checkout. Without --approve,
the installer only shows the plan. See docs/installer-profiles.md for prerequisites
and manual Codex, Kiro, Claude Code, and unsupported-platform setup.
EOF
}

main() {
  if [ "$#" -eq 0 ]; then
    install_basic
    return
  fi
  if [ "$#" -eq 1 ] && { [ "$1" = "--help" ] || [ "$1" = "-h" ]; }; then
    usage
    return
  fi
  if [ "$#" -eq 2 ] && [ "$1" = "--profile" ]; then
    case "$2" in
      [Bb][Aa][Ss][Ii][Cc]) install_basic; return ;;
    esac
  fi
  case "$1" in
    --profile|--client|--project-root|--state-dir|--codex-version|--approve|--remove|--recover) ;;
    *) usage >&2; return 2 ;;
  esac

  local source_path="${BASH_SOURCE[0]:-}" source_dir python
  if [ ! -f "$source_path" ]; then
    echo "error: client profiles require a reviewed local checkout. See docs/installer-profiles.md." >&2
    return 2
  fi
  source_dir=$(cd -- "$(dirname -- "$source_path")" && pwd -P)
  if [ ! -f "$source_dir/scripts/install-client-profile.py" ]; then
    echo "error: client profiles require a reviewed local checkout. See docs/installer-profiles.md." >&2
    return 2
  fi
  if ! python=$(type -P python3) || ! "$python" -I -B -c 'import sys; raise SystemExit(sys.version_info < (3, 11))'; then
    echo "error: client profiles require Python 3.11 or later. See docs/installer-profiles.md for manual setup." >&2
    return 2
  fi
  exec "$python" -I -B "$source_dir/scripts/install-client-profile.py" "$@"
}

main "$@"
