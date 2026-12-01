#!/usr/bin/env bash
# Kit launcher. Same program as ./CAD/scripts/run_cad_app.sh:
# compiled Gtk shell, then cad_app.x --nohost.
# The kernel always talks to /tmp/cad_app (not a custom state dir).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
STATE="/tmp/cad_app"
export CAD_APP_STATE="$STATE"
UI="${CAD_UI:-gtk}"

if [[ -z "${DISPLAY:-}" ]]; then
  if [[ -S /tmp/.X11-unix/X0 ]]; then
    export DISPLAY=:0
  elif [[ -S /tmp/.X11-unix/X1 ]]; then
    export DISPLAY=:1
  else
    echo "ERROR: No DISPLAY and no /tmp/.X11-unix/X* socket."
    echo "Log into a desktop session (X11 or XWayland), then run this again."
    exit 1
  fi
  echo "DISPLAY was unset → using $DISPLAY"
fi
if [[ -z "${XAUTHORITY:-}" && -f "$HOME/.Xauthority" ]]; then
  export XAUTHORITY="$HOME/.Xauthority"
fi
export XMODIFIERS="${XMODIFIERS:-@im=none}"
export GTK_IM_MODULE="${GTK_IM_MODULE:-}"
export QT_IM_MODULE="${QT_IM_MODULE:-}"

if command -v xdpyinfo >/dev/null 2>&1; then
  if ! xdpyinfo -display "$DISPLAY" >/dev/null 2>&1; then
    echo "ERROR: cannot talk to X display '$DISPLAY'."
    exit 1
  fi
fi

if ! psql -U bob -d cad_db -c 'SELECT 1' >/dev/null 2>&1; then
  echo "ERROR: PostgreSQL database cad_db is not reachable as role bob." >&2
  echo "  From this folder run: bash install.sh" >&2
  exit 1
fi
if [[ -f "$ROOT/sql/cad_ui_catalog.sql" ]]; then
  psql -U bob -d cad_db -v ON_ERROR_STOP=1 -f "$ROOT/sql/cad_ui_catalog.sql" >/dev/null
fi

APP="$ROOT/bin/cad_app.x"
GTK="$ROOT/bin/cad_shell_gtk"
HOST="$ROOT/bin/cad_host_x11"
PANEL="$ROOT/bin/cad_panel_x11"
[[ -x "$APP" ]] || { echo "Missing $APP"; exit 1; }

if [[ -f "$STATE/session.log" ]]; then
  mv -f "$STATE/session.log" "$STATE/session.prev.log"
fi
mkdir -p "$STATE"
rm -f "$STATE"/cmd.txt "$STATE"/frame.raw "$STATE"/meta.bin \
      "$STATE"/gen.txt "$STATE"/status.txt "$STATE"/tool.txt \
      "$STATE"/parts.txt "$STATE"/sel.txt "$STATE"/hud.txt \
      "$STATE"/path.txt "$STATE"/shot.bmp "$STATE"/viewport.png \
      "$STATE"/tools.json
: > "$STATE/cmd.txt"
printf '0\n' > "$STATE/gen.txt"
printf 'SKETCH empty\n' > "$STATE/status.txt"
printf '1 0 0 0\n' > "$STATE/tool.txt"
printf 'mode=sketch tool=line phase=0 pad_H=20 plane_pid=0 plane_n=0 grid=1 dirty=0\n' > "$STATE/hud.txt"

HOST_PID=""
case "$UI" in
  x11)
    [[ -x "$HOST" && -x "$PANEL" ]] || { echo "X11 hosts missing in bin/"; exit 1; }
    "$HOST" "$STATE" &
    HOST_PID=$!
    "$PANEL" "$STATE" &
    PANEL_PID=$!
    ;;
  *)
    [[ -x "$GTK" ]] || { echo "Missing $GTK"; exit 1; }
    "$GTK" "$STATE" &
    HOST_PID=$!
    PANEL_PID=""
    ;;
esac

cleanup() {
  if [[ -n "${HOST_PID}" ]]; then
    kill -15 "$HOST_PID" 2>/dev/null || true
  fi
  if [[ -n "${PANEL_PID:-}" ]]; then
    kill -15 "$PANEL_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT INT TERM

sleep 0.3
if ! kill -0 "$HOST_PID" 2>/dev/null; then
  echo "ERROR: UI host exited immediately — no window."
  exit 1
fi

if [[ $# -eq 0 ]]; then
  set -- -H 20
fi
echo "CAD: Gtk shell + $APP --nohost $*"
echo "  Log: $STATE/session.log"
"$APP" --nohost "$@"
