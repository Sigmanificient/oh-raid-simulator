#!/bin/sh
# Update a plain-host deployment in place: pull, refresh the venv, rebuild the page, restart the service.
# Run from anywhere:  sh deploy/update.sh        (asks for sudo only for the restart)
# Needs git, python3 (with venv), npm and systemd. Override with SERVICE=... or VENV=...
#
# Each step looks at what is installed, not at what the pull brought in, so it also repairs a checkout
# that was pulled by hand, a stale page build, or a venv holding a copy of the package.
set -eu

cd "$(dirname "$0")/.."
SERVICE="${SERVICE:-oh-raid-web}"
VENV="${VENV:-.venv}"

git pull --ff-only

# Editable install: the service runs the checkout itself, so the page and the code cannot drift apart.
want=$(git rev-parse HEAD:pyproject.toml)
runs_checkout() {
    "$VENV/bin/python" -I -c 'import os, sys, raid_sim   # -I: do not pick up ./raid_sim by itself
sys.exit(os.path.realpath(os.path.dirname(raid_sim.__file__)) != os.path.realpath("raid_sim"))' 2>/dev/null
}
if [ ! -x "$VENV/bin/oh-raid-web" ] || ! runs_checkout || [ "$(cat "$VENV/.installed-from" 2>/dev/null)" != "$want" ]; then
    [ -d "$VENV" ] || python3 -m venv "$VENV"
    "$VENV/bin/pip" install --quiet -e '.[web]'
    echo "$want" > "$VENV/.installed-from"
    echo "venv refreshed"
fi

want=$(git rev-parse HEAD:web)
if [ "$(cat raid_sim/web_dist/.built-from 2>/dev/null)" != "$want" ]; then
    lock=$(git rev-parse HEAD:web/package-lock.json)
    if [ "$(cat web/node_modules/.installed-from 2>/dev/null)" != "$lock" ]; then
        (cd web && npm ci --silent)
        echo "$lock" > web/node_modules/.installed-from
    fi
    (cd web && npm run build --silent)
    echo "$want" > raid_sim/web_dist/.built-from
    echo "page rebuilt"
fi

if command -v sudo >/dev/null 2>&1 && [ "$(id -u)" != 0 ]; then
    sudo systemctl restart "$SERVICE"
else
    systemctl restart "$SERVICE"
fi
sleep 1
systemctl --no-pager --lines=0 status "$SERVICE" | head -3
echo "now at $(git log --oneline -1)"
