#!/usr/bin/env bash
#
# helium-backup.sh
# Sichert die Profile des Helium Browsers (Chromium-basiert) auf macOS.
# Kompatibel mit dem von macOS vorinstallierten Bash 3.2 (kein mapfile, kein readarray).
#
# Nutzung:
#   ./helium-backup.sh                       # Backup ins Standardverzeichnis (~/Backups/Helium)
#   ./helium-backup.sh /pfad/zum/zielordner  # Backup in einen eigenen Zielordner
#
# Optionale Umgebungsvariablen:
#   HELIUM_SRC   Quellverzeichnis der Helium-Daten (überschreibt Auto-Erkennung)
#   KEEP_LAST    Anzahl der zu behaltenden Backups (Default: 10, 0 = unbegrenzt)
#
set -euo pipefail

# ---------- Konfiguration ----------
DEFAULT_DEST="${HOME}/Backups/Helium"
DEST_DIR="${1:-$DEFAULT_DEST}"
KEEP_LAST="${KEEP_LAST:-10}"

# Mögliche Speicherorte des Helium-Profils auf macOS (Chromium-Konvention).
# Falls Helium den Pfad ändert, einfach HELIUM_SRC setzen.
CANDIDATE_PATHS=(
  "${HOME}/Library/Application Support/net.imput.helium"
  "${HOME}/Library/Application Support/Helium"
  "${HOME}/Library/Application Support/Helium Browser"
  "${HOME}/Library/Application Support/io.helium.Helium"
)

# ---------- Hilfsfunktionen ----------
log()  { printf '\033[1;34m[helium-backup]\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[warnung]\033[0m %s\n' "$*" >&2; }
err()  { printf '\033[1;31m[fehler]\033[0m %s\n' "$*" >&2; }

human_size() {
  du -sh "$1" 2>/dev/null | awk '{print $1}'
}

find_helium_src() {
  if [[ -n "${HELIUM_SRC:-}" ]]; then
    if [[ -d "$HELIUM_SRC" ]]; then
      printf '%s' "$HELIUM_SRC"
      return 0
    else
      err "HELIUM_SRC gesetzt, aber Verzeichnis existiert nicht: $HELIUM_SRC"
      return 1
    fi
  fi
  for p in "${CANDIDATE_PATHS[@]}"; do
    if [[ -d "$p" ]]; then
      printf '%s' "$p"
      return 0
    fi
  done
  return 1
}

helium_running() {
  pgrep -i -f "Helium" >/dev/null 2>&1
}

# ---------- Vorbereitung ----------
log "Suche Helium-Profilverzeichnis ..."
if ! SRC_DIR="$(find_helium_src)"; then
  err "Helium-Profilverzeichnis nicht gefunden."
  err "Geprüft wurden:"
  for p in "${CANDIDATE_PATHS[@]}"; do err "  - $p"; done
  err "Setze die Variable HELIUM_SRC=/pfad/zum/profil und starte erneut."
  exit 1
fi
log "Quelle: $SRC_DIR ($(human_size "$SRC_DIR"))"

if helium_running; then
  warn "Helium scheint zu laufen. Geöffnete Datenbanken (Cookies, History, ...) können inkonsistent gesichert werden."
  warn "Empfehlung: Helium beenden und Skript erneut ausführen."
  read -r -p "Trotzdem fortfahren? [j/N] " answer
  case "${answer:-N}" in
    j|J|y|Y|ja|yes) ;;
    *) log "Abbruch."; exit 1 ;;
  esac
fi

mkdir -p "$DEST_DIR"

TIMESTAMP="$(date +%Y-%m-%d_%H%M%S)"
HOSTNAME_SHORT="$(scutil --get ComputerName 2>/dev/null | tr ' ' '-' || hostname -s)"
ARCHIVE="${DEST_DIR}/helium-backup_${HOSTNAME_SHORT}_${TIMESTAMP}.tar.gz"
TMP_ARCHIVE="${ARCHIVE}.partial"

# ---------- Backup ----------
log "Schreibe Archiv: $ARCHIVE"

EXCLUDES=(
  --exclude='*/Cache/*'
  --exclude='*/Code Cache/*'
  --exclude='*/GPUCache/*'
  --exclude='*/ShaderCache/*'
  --exclude='*/GrShaderCache/*'
  --exclude='*/Service Worker/CacheStorage/*'
  --exclude='*/Crashpad/*'
  --exclude='*/component_crx_cache/*'
)

PARENT_DIR="$(dirname "$SRC_DIR")"
BASENAME="$(basename "$SRC_DIR")"

tar -czf "$TMP_ARCHIVE" \
  "${EXCLUDES[@]}" \
  -C "$PARENT_DIR" "$BASENAME"

mv "$TMP_ARCHIVE" "$ARCHIVE"

shasum -a 256 "$ARCHIVE" > "${ARCHIVE}.sha256"

log "Fertig: $ARCHIVE ($(human_size "$ARCHIVE"))"
log "SHA-256: $(awk '{print $1}' "${ARCHIVE}.sha256")"

# ---------- Aufräumen alter Backups ----------
# Bash-3.2-kompatibel: kein mapfile, stattdessen while-read in ein Array.
if [[ "$KEEP_LAST" -gt 0 ]]; then
  existing=()
  while IFS= read -r line; do
    [[ -n "$line" ]] && existing+=("$line")
  done < <(ls -1t "${DEST_DIR}"/helium-backup_*.tar.gz 2>/dev/null || true)

  if (( ${#existing[@]} > KEEP_LAST )); then
    log "Lösche alte Backups (behalte ${KEEP_LAST})..."
    i=0
    for old in "${existing[@]}"; do
      if (( i >= KEEP_LAST )); then
        rm -f -- "$old" "${old}.sha256"
        log "  entfernt: $old"
      fi
      i=$((i + 1))
    done
  fi
fi

log "Backup abgeschlossen."
echo
echo "Wiederherstellung (Beispiel):"
echo "  1. Helium beenden"
echo "  2. mv \"$SRC_DIR\" \"${SRC_DIR}.bak\""
echo "  3. tar -xzf \"$ARCHIVE\" -C \"$PARENT_DIR\""
