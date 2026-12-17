#!/bin/sh
# Update a plain-host deployment in place: pull, refresh the venv, rebuild the page, restart the service.
# Run from anywhere:  sh deploy/update.sh        (asks for sudo only for the restart)
# Needs git, python3 (with venv), npm and systemd. Override with SERVICE=... or VENV=...
set -eu

cd "$(dirname "$0")/.."
SERVICE="${SERVICE:-oh-raid-web}"
VENV="${VENV:-.venv}"

before=$(git rev-parse HEAD)
git pull --ff-only
after=$(git rev-parse HEAD)
changed() { [ "$before" != "$after" ] && ! git diff --quiet "$before" "$after" -- "$@"; }

# Editable install: the service runs the checkout itself, so the page and the code cannot drift apart.
if [ ! -x "$VENV/bin/oh-raid-web" ] || changed pyproject.toml; then
    [ -d "$VENV" ] || python3 -m venv "$VENV"
    "$VENV/bin/pip" install --quiet -e '.[web]'
fi

if [ ! -d raid_sim/web_dist ] || changed web; then
    (cd web && { [ -d node_modules ] && ! changed web/package-lock.json || npm ci --silent; } && npm run build --silent)
fi

if command -v sudo >/dev/null 2>&1 && [ "$(id -u)" != 0 ]; then
    sudo systemctl restart "$SERVICE"
else
    systemctl restart "$SERVICE"
fi
sleep 1
systemctl --no-pager --lines=0 status "$SERVICE" | head -3
echo "now at $(git log --oneline -1)"
