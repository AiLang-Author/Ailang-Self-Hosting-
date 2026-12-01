#!/usr/bin/env bash
# install_dogfood.sh — self-install for the AILang CAD test-drive kit
#
# What it does:
#   1) Detects Ubuntu/Debian/Pop, Fedora, or Arch and installs packages
#   2) Installs PostgreSQL, creates database cad_db and login role bob
#      (the shipped binary always connects as bob on port 5432)
#   3) Uses the prebuilt Gtk shell in a zip kit, or builds hosts in a git checkout
#   4) Optionally launches CAD (same program as ./CAD/scripts/run_cad_app.sh)
#
# Usage:
#   bash install.sh                      # packages + database (zip kit)
#   bash install.sh --run                # that, then launch CAD
#   ./install_dogfood.sh --full          # clone if needed + rebuild cad_app
#   ./install_dogfood.sh --deps-only     # only apt/dnf/pacman packages
#   ./install_dogfood.sh --no-sudo       # skip package manager and database setup
#   curl -fsSL .../install_dogfood.sh | bash -s -- --full --run
#
# GitHub: https://github.com/AiLang-Author/Ailang-Self-Hosting-
#
set -euo pipefail

REPO_URL="${AILANG_REPO_URL:-https://github.com/AiLang-Author/Ailang-Self-Hosting-.git}"
REPO_BRANCH="${AILANG_REPO_BRANCH:-master}"
INSTALL_DIR="${AILANG_INSTALL_DIR:-$HOME/Ailang-Self-Hosting-}"
WANT_FULL=0
WANT_FLTK=0
WANT_RUN=0
DEPS_ONLY=0
NO_SUDO=0
INSTALL_COMPILER=0

log()  { printf '\n==> %s\n' "$*"; }
info() { printf '    %s\n' "$*"; }
die()  { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
have() { command -v "$1" >/dev/null 2>&1; }

usage() {
  sed -n '2,25p' "$0" | sed 's/^# \?//'
  exit 0
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --full) WANT_FULL=1; shift ;;
    --fltk) WANT_FLTK=1; shift ;;
    --run) WANT_RUN=1; shift ;;
    --deps-only) DEPS_ONLY=1; shift ;;
    --no-sudo) NO_SUDO=1; shift ;;
    --install-compiler) INSTALL_COMPILER=1; shift ;;
    --dir) INSTALL_DIR="${2:-}"; shift 2 ;;
    --branch) REPO_BRANCH="${2:-}"; shift 2 ;;
    -h|--help) usage ;;
    *) die "unknown option: $1 (try --help)" ;;
  esac
done

# ---------- locate context: dogfood kit vs monorepo vs empty ----------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd || pwd)"
is_dogfood_kit() {
  [[ -x "$1/bin/cad_app.x" && -x "$1/bin/cad_shell_gtk" && -f "$1/scripts/run_dogfood.sh" ]]
}
is_monorepo() {
  [[ -f "$1/CAD/cad_app.ailang" && -f "$1/CAD/scripts/run_cad_app.sh" ]]
}

ROOT=""
MODE=""  # kit | monorepo | clone
if is_dogfood_kit "$SCRIPT_DIR"; then
  ROOT="$SCRIPT_DIR"; MODE=kit
elif is_monorepo "$SCRIPT_DIR"; then
  ROOT="$SCRIPT_DIR"; MODE=monorepo
elif is_monorepo "$PWD"; then
  ROOT="$PWD"; MODE=monorepo
elif is_dogfood_kit "$PWD"; then
  ROOT="$PWD"; MODE=kit
else
  MODE=clone
  ROOT="$INSTALL_DIR"
fi

log "AILang CAD dogfood installer"
info "mode=$MODE  root=$ROOT"
info "repo=$REPO_URL  branch=$REPO_BRANCH"

# ---------- package install ----------
need_sudo_cmd() {
  if [[ $EUID -eq 0 ]]; then
    "$@"
  elif have sudo; then
    sudo "$@"
  else
    die "need root or sudo to install packages (or re-run with --no-sudo if already installed)"
  fi
}

install_packages() {
  if [[ "$NO_SUDO" -eq 1 ]]; then
    log "Skipping package install (--no-sudo)"
    return 0
  fi

  # Runtime: Gtk3 chrome + PostgreSQL. The kernel binary is static.
  # Build tools only when we have to compile hosts (git checkout or --full).
  local want_build=0
  if [[ "$MODE" != "kit" || "$WANT_FULL" -eq 1 || "$WANT_FLTK" -eq 1 ]]; then
    want_build=1
  fi
  if have apt-get; then
    log "Installing packages (Debian/Ubuntu/Pop)"
    need_sudo_cmd apt-get update -y
    local gtk_pkg="libgtk-3-0"
    if apt-cache show libgtk-3-0t64 >/dev/null 2>&1; then
      gtk_pkg="libgtk-3-0t64"
    fi
    local pkgs=(
      "$gtk_pkg"
      postgresql
      postgresql-client
      x11-utils
      x11-xserver-utils
      python3
      ca-certificates
    )
    if [[ "$want_build" -eq 1 ]]; then
      pkgs+=(build-essential gcc g++ make libx11-dev git curl zip unzip pkg-config)
    fi
    need_sudo_cmd apt-get install -y --no-install-recommends "${pkgs[@]}"
    if [[ "$WANT_FLTK" -eq 1 ]]; then
      need_sudo_cmd apt-get install -y --no-install-recommends libfltk1.3-dev || true
    fi
  elif have dnf; then
    log "Installing packages (Fedora/RHEL)"
    local pkgs=(gtk3 postgresql-server postgresql python3 ca-certificates)
    if [[ "$want_build" -eq 1 ]]; then
      pkgs+=(gcc gcc-c++ make libX11-devel xorg-x11-utils git curl zip unzip pkgconf-pkg-config)
    fi
    need_sudo_cmd dnf install -y "${pkgs[@]}"
    if [[ "$WANT_FLTK" -eq 1 ]]; then
      need_sudo_cmd dnf install -y fltk-devel || true
    fi
  elif have pacman; then
    log "Installing packages (Arch)"
    local pkgs=(gtk3 postgresql python ca-certificates)
    if [[ "$want_build" -eq 1 ]]; then
      pkgs+=(base-devel libx11 xorg-xdpyinfo git curl zip unzip pkgconf)
    fi
    need_sudo_cmd pacman -Sy --noconfirm --needed "${pkgs[@]}"
    if [[ "$WANT_FLTK" -eq 1 ]]; then
      need_sudo_cmd pacman -Sy --noconfirm --needed fltk || true
    fi
  else
    info "No apt/dnf/pacman found — install manually:"
    info "  libgtk-3, PostgreSQL server and client, python3"
    info "  then re-run this script so it can create database cad_db"
  fi
}

check_runtime() {
  log "Checking runtime"
  local ok=1
  if ! have python3; then info "missing: python3"; ok=0; fi
  if ! have cc && ! have gcc; then
    if [[ "$MODE" == "kit" && "$WANT_FULL" -eq 0 ]]; then
      info "gcc not required for prebuilt kit (hosts already built)"
    else
      info "missing: gcc/cc (needed to build hosts)"
      ok=0
    fi
  fi
  if [[ -z "${DISPLAY:-}" ]]; then
    if [[ -S /tmp/.X11-unix/X0 ]]; then
      export DISPLAY=:0
      info "DISPLAY unset → using :0"
    elif [[ -S /tmp/.X11-unix/X1 ]]; then
      export DISPLAY=:1
      info "DISPLAY unset → using :1"
    else
      info "WARNING: no DISPLAY and no X11 socket — GUI will not start until you log into a desktop (or XWayland)."
    fi
  fi
  if [[ -n "${DISPLAY:-}" ]] && have xdpyinfo; then
    if xdpyinfo -display "$DISPLAY" >/dev/null 2>&1; then
      info "X display OK: $DISPLAY"
    else
      info "WARNING: cannot talk to X display $DISPLAY"
    fi
  fi
  # libX11 presence
  if have ldconfig; then
    if ldconfig -p 2>/dev/null | grep -q 'libgtk-3.so'; then
      info "libgtk-3 found"
    else
      info "WARNING: libgtk-3.so not found — the CAD window needs the Gtk3 library"
      ok=0
    fi
    if ldconfig -p 2>/dev/null | grep -q 'libX11.so'; then
      info "libX11 found"
    else
      info "WARNING: libX11.so not found in ldconfig — hosts may fail to start"
      ok=0
    fi
  fi
  return 0
}

# The shipped kernel connects as role bob, database cad_db, port 5432,
# empty password, Unix socket then 127.0.0.1. Peer auth would require the
# Linux user to be named bob, so localhost trust is limited to that role
# and that database.
as_postgres() {
  if [[ $EUID -eq 0 ]]; then
    su -s /bin/bash postgres -c "$1"
  elif have sudo; then
    sudo -u postgres bash -c "$1"
  else
    die "need root or sudo to set up PostgreSQL (or re-run with --no-sudo)"
  fi
}

setup_cad_db() {
  if [[ "$NO_SUDO" -eq 1 ]]; then
    log "Skipping PostgreSQL setup (--no-sudo)"
    info "CAD connects as role bob to database cad_db on port 5432."
    return 0
  fi
  if ! have psql; then
    die "psql is not installed, so database cad_db was not created"
  fi

  log "Starting PostgreSQL"
  if have systemctl; then
    if have postgresql-setup && [[ ! -f /var/lib/pgsql/data/PG_VERSION ]]; then
      need_sudo_cmd postgresql-setup --initdb || true
    fi
    if [[ -d /usr/lib/postgresql ]] && [[ ! -d /var/lib/postgres/data ]] \
       && [[ ! -d /var/lib/pgsql/data ]]; then
      : # Debian clusters live under /var/lib/postgresql
    fi
    if [[ -d /var/lib/postgres ]] && [[ ! -f /var/lib/postgres/data/PG_VERSION ]]; then
      need_sudo_cmd su -s /bin/bash postgres -c 'initdb -D /var/lib/postgres/data' || true
    fi
    need_sudo_cmd systemctl enable --now postgresql || true
  fi

  local i ready=0
  for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
    if as_postgres 'pg_isready -q'; then
      ready=1
      break
    fi
    sleep 1
  done
  [[ "$ready" -eq 1 ]] || die "PostgreSQL did not become ready. On Ubuntu: sudo systemctl status postgresql"

  local port
  port="$(as_postgres "psql -d postgres -tAc 'SHOW port'" | tr -d '[:space:]')"
  [[ "$port" == "5432" ]] || die "PostgreSQL is listening on port ${port:-?}. This CAD build connects to 5432."

  log "Creating role bob and database cad_db"
  local role_sql
  role_sql="$(mktemp)"
  chmod 644 "$role_sql"
  cat > "$role_sql" <<'SQL'
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'bob') THEN
    CREATE ROLE bob LOGIN;
  ELSE
    ALTER ROLE bob LOGIN;
  END IF;
END
$$;
SQL
  as_postgres "psql -d postgres -v ON_ERROR_STOP=1 -f '$role_sql'"
  rm -f "$role_sql"
  if ! as_postgres "psql -d postgres -tAc \"SELECT 1 FROM pg_database WHERE datname='cad_db'\"" | grep -q 1; then
    as_postgres "createdb -O bob cad_db"
  fi
  as_postgres "psql -d cad_db -v ON_ERROR_STOP=1 -c 'GRANT ALL ON SCHEMA public TO bob;'"
  as_postgres "psql -d cad_db -v ON_ERROR_STOP=1 -c 'ALTER SCHEMA public OWNER TO bob;'"

  local hba
  hba="$(as_postgres "psql -d postgres -tAc 'SHOW hba_file'" | tr -d '[:space:]')"
  [[ -n "$hba" ]] || die "could not read PostgreSQL hba_file"
  if as_postgres "grep -q ailang-cad-dogfood '$hba'"; then
    info "pg_hba already allows local role bob on cad_db"
  else
    local tmp
    tmp="$(mktemp)"
    chmod 644 "$tmp"
    cat > "$tmp" <<'EOF'
# ailang-cad-dogfood (this machine only, database cad_db, role bob)
local   cad_db          bob                                     trust
host    cad_db          bob             127.0.0.1/32            trust
host    cad_db          bob             ::1/128                 trust

EOF
    need_sudo_cmd sh -c "cat '$tmp' '$hba' > '$hba.ailang' && cat '$hba.ailang' > '$hba' && rm -f '$hba.ailang'"
    rm -f "$tmp"
    as_postgres "psql -d postgres -c 'SELECT pg_reload_conf();'" >/dev/null
    info "pg_hba: trust role bob on database cad_db from localhost"
  fi

  local schema="" catalog=""
  if [[ -f "$ROOT/sql/cad_schema.sql" ]]; then
    schema="$ROOT/sql/cad_schema.sql"
    catalog="$ROOT/sql/cad_ui_catalog.sql"
  elif [[ -f "$ROOT/CAD/sql/cad_schema.sql" ]]; then
    schema="$ROOT/CAD/sql/cad_schema.sql"
    catalog="$ROOT/CAD/sql/cad_ui_catalog.sql"
  fi
  if [[ -n "$schema" ]]; then
    psql -U bob -d cad_db -v ON_ERROR_STOP=1 -f "$schema"
    if [[ -f "$catalog" ]]; then
      psql -U bob -d cad_db -v ON_ERROR_STOP=1 -f "$catalog"
    fi
    info "cad_db schema is loaded"
  else
    info "No SQL files next to the installer. The app creates its own tables on first launch."
  fi
  psql -U bob -d cad_db -c 'SELECT 1' >/dev/null
  info "role bob can open database cad_db"
}

# ---------- clone monorepo if needed ----------
ensure_repo() {
  if [[ "$MODE" == "kit" && "$WANT_FULL" -eq 0 ]]; then
    info "Using Telegram dogfood kit at $ROOT"
    return 0
  fi
  if [[ "$MODE" == "monorepo" ]]; then
    info "Using monorepo at $ROOT"
    return 0
  fi
  # clone
  if [[ -d "$ROOT/.git" ]] && is_monorepo "$ROOT"; then
    log "Updating existing clone $ROOT"
    git -C "$ROOT" fetch origin "$REPO_BRANCH" || true
    git -C "$ROOT" checkout "$REPO_BRANCH" || true
    git -C "$ROOT" pull --ff-only origin "$REPO_BRANCH" || true
    MODE=monorepo
    return 0
  fi
  if [[ -d "$ROOT" ]] && [[ -n "$(ls -A "$ROOT" 2>/dev/null || true)" ]]; then
    if is_monorepo "$ROOT"; then
      MODE=monorepo
      return 0
    fi
    die "directory exists and is not an AILang monorepo: $ROOT (set --dir)"
  fi
  have git || die "git is required to clone the repo"
  log "Cloning $REPO_URL → $ROOT"
  mkdir -p "$(dirname "$ROOT")"
  git clone --branch "$REPO_BRANCH" --depth 1 "$REPO_URL" "$ROOT"
  MODE=monorepo
}

# ---------- build FLTK local (optional) ----------
build_fltk_local() {
  local prefix="$ROOT/third_party/fltk"
  if [[ -x "$prefix/bin/fltk-config" ]]; then
    info "FLTK already at $prefix"
    return 0
  fi
  # system fltk-config?
  if have fltk-config; then
    info "Using system fltk-config"
    return 0
  fi
  log "Building FLTK 1.3.9 into third_party/fltk (no root)"
  have curl || die "curl required to fetch FLTK"
  local src="/tmp/fltk-1.3.9-ailang-$$"
  mkdir -p "$src"
  (
    cd "$src"
    curl -fsSL -o fltk.tbz https://www.fltk.org/pub/fltk/1.3.9/fltk-1.3.9-source.tar.bz2
    tar xf fltk.tbz
    cd fltk-1.3.9
    ./configure --prefix="$prefix" \
      --disable-gl --disable-xft --disable-xdbe \
      --enable-shared=no --enable-threads
    make -j"$(nproc 2>/dev/null || echo 2)"
    make install
  )
  info "FLTK installed → $prefix"
}

# ---------- build presenters / app ----------
build_hosts() {
  if [[ "$MODE" == "kit" ]]; then
    log "Dogfood kit: verifying prebuilt binaries"
    [[ -x "$ROOT/bin/cad_app.x" ]] || die "missing bin/cad_app.x"
    [[ -x "$ROOT/bin/cad_shell_gtk" ]] || die "missing bin/cad_shell_gtk"
    chmod +x "$ROOT/bin/"* "$ROOT/scripts/"*.sh 2>/dev/null || true
    return 0
  fi

  log "Building X11 host + tools panel"
  cc -O2 -o "$ROOT/CAD/host/cad_host_x11" "$ROOT/CAD/host/cad_host_x11.c" -lX11 -lm
  cc -O2 -o "$ROOT/CAD/host/cad_panel_x11" "$ROOT/CAD/host/cad_panel_x11.c" -lX11
  chmod +x "$ROOT/CAD/scripts/"*.sh 2>/dev/null || true

  if [[ "$WANT_FLTK" -eq 1 ]]; then
    build_fltk_local
    local fltk_cfg=""
    if [[ -x "$ROOT/third_party/fltk/bin/fltk-config" ]]; then
      fltk_cfg="$ROOT/third_party/fltk/bin/fltk-config"
    elif have fltk-config; then
      fltk_cfg="$(command -v fltk-config)"
    fi
    if [[ -n "$fltk_cfg" ]]; then
      log "Building FLTK shell"
      # shellcheck disable=SC2046
      g++ -O2 -o "$ROOT/CAD/host/cad_shell_fltk" "$ROOT/CAD/host/cad_shell_fltk.cxx" \
        $($fltk_cfg --cxxflags) $($fltk_cfg --ldflags --use-images)
    else
      info "FLTK not available — X11 host+panel only"
    fi
  fi

  if [[ "$WANT_FULL" -eq 1 ]]; then
    if [[ ! -x "$ROOT/ailang.x" ]]; then
      die "ailang.x missing in repo root — pull latest master or obtain a compiler binary"
    fi
    log "Rebuilding cad_app.x from CAD/cad_app.ailang"
    ( cd "$ROOT" && ./ailang.x CAD/cad_app.ailang -o /tmp/cad_app_install.x )
    cp -f /tmp/cad_app_install.x "$ROOT/cad_app.x"
    chmod +x "$ROOT/cad_app.x"
  elif [[ ! -x "$ROOT/cad_app.x" ]]; then
    if [[ -x "$ROOT/ailang.x" ]]; then
      log "cad_app.x missing — building once"
      ( cd "$ROOT" && ./ailang.x CAD/cad_app.ailang -o /tmp/cad_app_install.x )
      cp -f /tmp/cad_app_install.x "$ROOT/cad_app.x"
      chmod +x "$ROOT/cad_app.x"
    else
      die "cad_app.x and ailang.x both missing — re-clone or use the Telegram dogfood zip"
    fi
  fi
}

install_compiler_links() {
  [[ "$INSTALL_COMPILER" -eq 1 ]] || return 0
  [[ "$MODE" == "monorepo" ]] || { info "compiler install only for monorepo"; return 0; }
  [[ -x "$ROOT/ailang.x" ]] || die "ailang.x not found"
  log "Installing ailang.x symlink to /usr/local/bin (needs sudo)"
  need_sudo_cmd mkdir -p /usr/local/bin
  need_sudo_cmd ln -sf "$ROOT/ailang.x" /usr/local/bin/ailang.x
  if [[ -x "$ROOT/analyzer.x" ]]; then
    need_sudo_cmd ln -sf "$ROOT/analyzer.x" /usr/local/bin/analyzer.x
  fi
  info "ailang.x → $ROOT/ailang.x"
}

launch_cad() {
  [[ "$WANT_RUN" -eq 1 ]] || return 0
  log "Launching CAD"
  if [[ "$MODE" == "kit" ]]; then
    exec "$ROOT/scripts/run_dogfood.sh"
  else
    exec "$ROOT/CAD/scripts/run_cad_app.sh" -H 15
  fi
}

# ---------- main ----------
install_packages
[[ "$DEPS_ONLY" -eq 1 ]] && { log "Deps only — done."; exit 0; }

ensure_repo
cd "$ROOT"
check_runtime
setup_cad_db
build_hosts
install_compiler_links

log "Install complete"
info "Root:  $ROOT"
info "Mode:  $MODE"
if [[ "$MODE" == "kit" ]]; then
  info "Run:   bash $ROOT/scripts/run_dogfood.sh"
else
  info "Run:   $ROOT/CAD/scripts/run_cad_app.sh"
  info "Agent: $ROOT/CAD/scripts/cad_cmd.sh tool_line --wait"
  info "Shot:  $ROOT/CAD/scripts/cad_shot.sh /tmp/view.png"
fi
info "GitHub: $REPO_URL"
info "Feedback: design notes welcome (pad height, mirror, live angle, 3D sketch UX)"

if [[ "$WANT_RUN" -eq 1 ]]; then
  launch_cad
fi
