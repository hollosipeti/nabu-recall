#!/bin/sh
set -eu
export OPENAI_MODEL="$(jq -r '.openai_model // "gpt-6-luna"' /data/options.json)"
export BRIDGE_TOKEN="$(jq -r '.bridge_token // ""' /data/options.json)"
export DASHBOARD_PASSWORD="$(jq -r '.dashboard_password // ""' /data/options.json)"
export DEVELOPER_MODE="$(jq -r '.developer_mode // false' /data/options.json)"
export RECALL_SEARCH_MODE="$(jq -r '.recall_search_mode // "reference"' /data/options.json)"
export DB_PATH=/data/recall.sqlite3
cd /app
exec /venv/bin/python server.py
