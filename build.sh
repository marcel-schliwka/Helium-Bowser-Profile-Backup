#!/usr/bin/env bash
# build.sh — Baut helium-backup für macOS oder Linux.
# Voraussetzung: Python 3.8+ und pip installiert.
#
# Nutzung:
#   ./build.sh              # baut ins Unterverzeichnis dist/
#   ./build.sh --clean      # löscht Build-Artefakte vorher

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

# Aufräumen falls --clean
if [[ "${1:-}" == "--clean" ]]; then
  echo "Räume auf ..."
  rm -rf build dist __pycache__ *.pyc
fi

# PyInstaller sicherstellen
if ! python3 -m PyInstaller --version &>/dev/null; then
  echo "PyInstaller nicht gefunden – wird installiert ..."
  python3 -m pip install --quiet pyinstaller
fi

PYINSTALLER_VER=$(python3 -c "import PyInstaller; print(PyInstaller.__version__)")
echo "PyInstaller $PYINSTALLER_VER gefunden."
echo "Baue helium-backup ..."

python3 -m PyInstaller \
  --clean \
  --noconfirm \
  helium-backup.spec

# Binärdatei in Skript-Verzeichnis verschieben
BINARY="dist/helium-backup"
if [[ -f "$BINARY" ]]; then
  cp "$BINARY" "$SCRIPT_DIR/helium-backup"
  chmod +x "$SCRIPT_DIR/helium-backup"
  echo ""
  echo "✓ Fertig: $SCRIPT_DIR/helium-backup"
  echo "  Starten mit: ./helium-backup"
else
  echo "Fehler: Binärdatei nicht gefunden unter $BINARY" >&2
  exit 1
fi
