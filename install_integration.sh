#!/bin/sh
# Review script before executing; copies ONLY the custom integration to /config.
set -eu
# Optional controlled branch selection for one-at-a-time staging.
BRANCH="${1:-main}"
MODE="${2:-}"
[ "$#" -le 2 ] || { echo "HIBA: túl sok argumentum." >&2; exit 1; }
case "$MODE" in ""|--test) ;; *) echo "HIBA: ismeretlen kapcsoló." >&2; exit 1 ;; esac
case "$BRANCH" in
  main|stable-2026-11-24-before-v2|dev-2.0.3-qa|stable-2.0.6-before-3.0.0|stable-3.0.0-before-3.0.1|dev-3.0.1-qa|alpha-3.0.0-baseline|development-post-alpha|beta-3.1.0-1-baseline|beta-3.1.0-2-baseline|beta-3.1.0-3-baseline|beta-3.1.0-4-baseline|beta-3.1.0-5|beta-3.1.0-6|beta-3.1.0-7|beta-3.1.0-8|beta-3.1.0-9|alpha-3.2.0-1|alpha-3.2.0-2|release-3.2.0|stable-3.0.0-before-3.2.0|alpha-3.3.0-1|alpha-3.3.0-2|alpha-3.3.0-3|alpha-3.3.0|stable-3.2.0-before-3.3.0|release-3.3.0|stable-3.3.0-before-3.4.0|release-3.4.0) ;;
  stable-3.4.0-before-4.0.0|stable-4.0.0-before-4.0.1|release-4.0.1|stable-4.0.1-before-4.0.2|release-4.0.2|stable-4.0.2-before-4.0.3|release-4.0.3|stable-4.0.3-before-4.0.4|release-4.0.4|stable-4.0.4-before-4.0.5|release-4.0.5|stable-4.0.5-before-4.0.6|release-4.0.6|stable-4.0.6-before-4.0.7|release-4.0.7|stable-4.0.7-before-4.0.8|stable-4.0.8-before-4.1.0) ;;
  release-4.0.0|release-4.0.8|release-4.1.0) [ "$MODE" = "--test" ] || { echo "HIBA: a kiadási ág próbatelepítéséhez --test szükséges; az éles kiadás main-ről telepítendő." >&2; exit 1; } ;;
  alpha-4.0.1) [ "$MODE" = "--test" ] || { echo "HIBA: a 4.0.1 fejlesztési ághoz --test kapcsoló szükséges." >&2; exit 1; } ;;
  dev-4.1.0-hybrid-search|dev-4.1.0-diagnostics|dev-4.1.0-contextual) [ "$MODE" = "--test" ] || { echo "HIBA: fejlesztési ághoz --test szükséges." >&2; exit 1; } ;;
  alpha-4.0.0) [ "$MODE" = "--test" ] || { echo "HIBA: a 4.0 fejlesztési ághoz --test kapcsoló szükséges." >&2; exit 1; } ;;
  *) echo "HIBA: nem engedélyezett ág." >&2; exit 1 ;;
esac
if [ ! -d /config ]; then
  echo "HIBA: /config nem található. Home Assistant Terminalból futtasd." >&2
  exit 1
fi
for command in curl unzip mktemp cp mv basename date grep; do
  command -v "$command" >/dev/null 2>&1 || { echo "Hiányzó parancs: $command" >&2; exit 1; }
done
TMP="$(mktemp -d)"
STAGE=""
LOCK=""
trap '[ -z "$STAGE" ] || rm -rf "$STAGE"; [ -z "$LOCK" ] || rmdir "$LOCK"; rm -rf "$TMP"' EXIT
curl -fsSL --retry 2 https://github.com/hollosipeti/nabu-recall/archive/refs/heads/${BRANCH}.zip -o "$TMP/repo.zip"
unzip -q "$TMP/repo.zip" -d "$TMP"
SRC="$TMP/nabu-recall-${BRANCH}/custom_components/nabu_recall"
DEST="/config/custom_components/nabu_recall"
[ -f "$SRC/manifest.json" ] || { echo "Hiányzó integráció, leállás." >&2; exit 1; }
if grep -Eq '"version"[[:space:]]*:[[:space:]]*"4\.[0-9]+\.[0-9]+-alpha\.' "$SRC/manifest.json"; then
  [ "$MODE" = "--test" ] || { echo "HIBA: 4.0 alpha telepítéshez --test szükséges. Olvasd el a docs/TEST_INSTALL_HU.md útmutatót." >&2; exit 1; }
fi
mkdir -p "/config/custom_components"
# HA scans every folder inside custom_components as an integration.
# Dotted backup directories (nabu_recall.backup.TIMESTAMP) cause an import
# failure: "No module named 'custom_components.nabu_recall.backup'".
BACKUP_ROOT="/config/nabu_recall_backups"
mkdir -p "$BACKUP_ROOT"
if ! mkdir "$BACKUP_ROOT/.install.lock" 2>/dev/null; then
  echo "HIBA: másik telepítés fut, vagy korábbi megszakított telepítés zárolása maradt." >&2; exit 1
fi
LOCK="$BACKUP_ROOT/.install.lock"
if [ -L "$DEST" ] || { [ -e "$DEST" ] && [ ! -d "$DEST" ]; }; then
  echo "HIBA: az integráció célhelye nem normál könyvtár." >&2; exit 1
fi
# Copy before moving the currently installed integration. Staging is outside
# custom_components, on the same filesystem as the normal destination.
STAGE="$(mktemp -d "$BACKUP_ROOT/.stage.XXXXXX")"
cp -R "$SRC" "$STAGE/nabu_recall"
[ -f "$STAGE/nabu_recall/manifest.json" ] || { echo "HIBA: hiányos staging." >&2; exit 1; }
BACKUP=""
for OLD in /config/custom_components/nabu_recall.backup.*; do
  [ -d "$OLD" ] || continue
  OLD_DEST="$BACKUP_ROOT/$(basename "$OLD")"
  if [ -e "$OLD_DEST" ]; then
    echo "HIBA: Mentési névütközés, a korábbi mentés érintetlen: $OLD" >&2
    exit 1
  fi
  mv "$OLD" "$OLD_DEST"
  echo "Korábbi hibás helyű mentés áthelyezve: $OLD_DEST"
done
if [ -d "$DEST" ]; then
  BACKUP="$BACKUP_ROOT/nabu_recall.$(date +%Y%m%d%H%M%S)"
  if [ -e "$BACKUP" ]; then
    echo "HIBA: Mentési névütközés: $BACKUP" >&2
    exit 1
  fi
  mv "$DEST" "$BACKUP"
  echo "Korábbi integráció mentése: $BACKUP"
fi
if ! mv "$STAGE/nabu_recall" "$DEST"; then
  if [ -n "$BACKUP" ] && [ ! -e "$DEST" ]; then
    mv "$BACKUP" "$DEST" || echo "HIBA: kézi visszaállítás szükséges innen: $BACKUP" >&2
  fi
  echo "HIBA: telepítés sikertelen, ne indítsd újra a Core-t." >&2
  exit 1
fi
echo "Nabu Recall integráció telepítve: $DEST (ág: $BRANCH)"
echo "Telepített manifest: $(cat "$DEST/manifest.json")"
[ -f "$DEST/brand/icon.png" ] && echo "Integráció ikon: telepítve" || echo "FIGYELEM: integráció ikon hiányzik!"
echo "Indítsd újra a Home Assistant Core-t, az alkalmazást önmagában nem elég frissíteni."
