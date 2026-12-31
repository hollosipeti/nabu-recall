#!/bin/sh
# Review script before executing; copies ONLY the custom integration to /config.
set -eu
# Install the main integration or a pinned release.
BRANCH="${1:-main}"
case "$BRANCH" in
  main) REF="heads/main" ;;
  v5.3.3|v5.3.2|v5.3.1|v5.3.0|v5.3.0-beta.1|v5.3.0-beta.2|v5.3.0-beta.3|v5.3.0-beta.4|v5.3.0-beta.5) REF="tags/$BRANCH" ;;
  *) echo "HIBA: nem engedélyezett ág." >&2; exit 1 ;;
esac
if [ ! -d /config ]; then
  echo "HIBA: /config nem található. Home Assistant Terminalból futtasd." >&2
  exit 1
fi
for command in curl unzip mktemp cp mv basename date; do
  command -v "$command" >/dev/null 2>&1 || { echo "Hiányzó parancs: $command" >&2; exit 1; }
done
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
curl -fsSL --retry 2 https://github.com/hollosipeti/nabu-recall/archive/refs/${REF}.zip -o "$TMP/repo.zip"
unzip -q "$TMP/repo.zip" -d "$TMP"
SRC="$TMP/nabu-recall-${BRANCH#v}/custom_components/nabu_recall"
DEST="/config/custom_components/nabu_recall"
[ -f "$SRC/manifest.json" ] || { echo "Hiányzó integráció, leállás." >&2; exit 1; }
mkdir -p "/config/custom_components"
# HA scans every folder inside custom_components as an integration.
# Dotted backup directories (nabu_recall.backup.TIMESTAMP) cause an import
# failure: "No module named 'custom_components.nabu_recall.backup'".
BACKUP_ROOT="/config/nabu_recall_backups"
mkdir -p "$BACKUP_ROOT"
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
cp -R "$SRC" "$DEST"
echo "Nabu Recall integráció telepítve: $DEST (ág: $BRANCH)"
echo "Telepített manifest: $(cat "$DEST/manifest.json")"
[ -f "$DEST/brand/icon.png" ] && echo "Integráció ikon: telepítve" || echo "FIGYELEM: integráció ikon hiányzik!"
echo "Indítsd újra a Home Assistant Core-t, az alkalmazást önmagában nem elég frissíteni."
