#!/bin/bash
# =====================================================================
#                 EDUNAVIKA APPLICATION LAUNCHER (macOS)
#       Standard 11-12 Science, JEE Main, JEE Advanced & NEET UG
# =====================================================================
set -u

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR" || exit 1

export PATH="/opt/homebrew/bin:/opt/homebrew/sbin:/usr/local/bin:$PATH"

EDUNAVIKA_HOST="${EDUNAVIKA_HOST:-127.0.0.1}"
EDUNAVIKA_BACKEND_PORT="${EDUNAVIKA_BACKEND_PORT:-8001}"
EDUNAVIKA_FRONTEND_PORT="${EDUNAVIKA_FRONTEND_PORT:-3001}"
EDUNAVIKA_RUNTIME_DIR="${EDUNAVIKA_RUNTIME_DIR:-$DIR/output/runtime}"
EDUNAVIKA_NO_BROWSER="${EDUNAVIKA_NO_BROWSER:-0}"
NO_WAIT=0

for arg in "$@"; do
    case "$arg" in
        --no-wait) NO_WAIT=1 ;;
        --no-browser) EDUNAVIKA_NO_BROWSER=1 ;;
    esac
done

mkdir -p "$EDUNAVIKA_RUNTIME_DIR"
BACKEND_PID_FILE="$EDUNAVIKA_RUNTIME_DIR/backend.pid"
FRONTEND_PID_FILE="$EDUNAVIKA_RUNTIME_DIR/frontend.pid"
BACKEND_LOG="$EDUNAVIKA_RUNTIME_DIR/backend.log"
FRONTEND_LOG="$EDUNAVIKA_RUNTIME_DIR/frontend.log"

log_info() { echo "[INFO] $(date '+%Y-%m-%d %H:%M:%S') $*"; }
log_ok()   { echo "[OK]   $(date '+%Y-%m-%d %H:%M:%S') $*"; }
log_err()  { echo "[ERR]  $(date '+%Y-%m-%d %H:%M:%S') $*" >&2; }

check_port_free() {
    local port="$1"
    local label="$2"
    local pids
    pids="$(lsof -nP -iTCP:"$port" -sTCP:LISTEN -t 2>/dev/null || true)"
    if [ -n "$pids" ]; then
        log_err "Port $port ($label) is already in use by PID(s): $pids. Refusing to terminate existing process."
        return 1
    fi
    return 0
}

clean_stale_pid_file() {
    local pid_file="$1"
    if [ -f "$pid_file" ]; then
        local old_pid
        old_pid="$(awk -F= '/^pid=/{print $2}' "$pid_file" 2>/dev/null || true)"
        if [ -n "$old_pid" ] && kill -0 "$old_pid" 2>/dev/null; then
            log_err "Tracked EduNavika process (PID $old_pid in $pid_file) is already running. Run stop_edunavika.command first."
            return 1
        fi
        log_info "Removing stale PID file: $pid_file"
        rm -f "$pid_file"
    fi
    return 0
}

echo "====================================================================="
echo "                EDUNAVIKA APPLICATION LAUNCHER (macOS)               "
echo "      Standard 11-12 Science, JEE Main, JEE Advanced & NEET UG       "
echo "====================================================================="

VENV_PYTHON="${EDUNAVIKA_PYTHON:-$DIR/.venv/bin/python}"
if [ ! -x "$VENV_PYTHON" ]; then
    log_err "Dedicated virtual environment not found at $VENV_PYTHON. Create .venv and install requirements.txt first."
    exit 1
fi
log_ok "Using EduNavika .venv: $("$VENV_PYTHON" --version 2>&1)"

if ! command -v node >/dev/null 2>&1 || ! command -v npm >/dev/null 2>&1; then
    log_err "Node.js and npm are required in PATH."
    exit 1
fi
log_ok "Node: $(node --version), npm: $(npm --version)"

if [ ! -d "$DIR/frontend/node_modules" ]; then
    log_err "frontend/node_modules is missing. Run 'cd frontend && npm ci' first."
    exit 1
fi

clean_stale_pid_file "$BACKEND_PID_FILE" || exit 1
clean_stale_pid_file "$FRONTEND_PID_FILE" || exit 1

check_port_free "$EDUNAVIKA_BACKEND_PORT" "EduNavika Backend" || exit 1
check_port_free "$EDUNAVIKA_FRONTEND_PORT" "EduNavika Frontend" || exit 1

# Note: Never automatically recreate, seed, migrate, or promote protected databases.
export EDUNAVIKA_OLLAMA_MODEL="${EDUNAVIKA_OLLAMA_MODEL:-qwen2.5:0.5b}"
export BACKEND_CORS_ORIGINS="${BACKEND_CORS_ORIGINS:-[\"http://localhost:${EDUNAVIKA_FRONTEND_PORT}\",\"http://${EDUNAVIKA_HOST}:${EDUNAVIKA_FRONTEND_PORT}\"]}"

log_info "Starting EduNavika Backend on http://${EDUNAVIKA_HOST}:${EDUNAVIKA_BACKEND_PORT} ..."
"$VENV_PYTHON" -m uvicorn backend.app.main:app \
    --host "$EDUNAVIKA_HOST" \
    --port "$EDUNAVIKA_BACKEND_PORT" \
    >"$BACKEND_LOG" 2>&1 &
BE_PID=$!
cat >"$BACKEND_PID_FILE" <<EOF
pid=$BE_PID
role=backend
port=$EDUNAVIKA_BACKEND_PORT
host=$EDUNAVIKA_HOST
repo=$DIR
marker=uvicorn backend.app.main:app
EOF

log_info "Starting EduNavika Frontend on http://${EDUNAVIKA_HOST}:${EDUNAVIKA_FRONTEND_PORT} (proxy -> ${EDUNAVIKA_HOST}:${EDUNAVIKA_BACKEND_PORT}) ..."
(
    cd "$DIR/frontend" || exit 1
    export VITE_PORT="$EDUNAVIKA_FRONTEND_PORT"
    export VITE_API_PROXY_TARGET="http://${EDUNAVIKA_HOST}:${EDUNAVIKA_BACKEND_PORT}"
    if [ -x "$DIR/frontend/node_modules/.bin/vite" ]; then
        exec "$DIR/frontend/node_modules/.bin/vite" --host "$EDUNAVIKA_HOST" --port "$EDUNAVIKA_FRONTEND_PORT" --strictPort
    else
        exec npm run dev -- --host "$EDUNAVIKA_HOST" --port "$EDUNAVIKA_FRONTEND_PORT" --strictPort
    fi
) >"$FRONTEND_LOG" 2>&1 &
FE_PID=$!
cat >"$FRONTEND_PID_FILE" <<EOF
pid=$FE_PID
role=frontend
port=$EDUNAVIKA_FRONTEND_PORT
host=$EDUNAVIKA_HOST
repo=$DIR
marker=vite
EOF

# Wait briefly for readiness
READY=0
for _ in $(seq 1 30); do
    if ! kill -0 "$BE_PID" 2>/dev/null; then
        log_err "Backend exited unexpectedly. Check $BACKEND_LOG"
        "$DIR/stop_edunavika.command" >/dev/null 2>&1 || true
        exit 1
    fi
    if ! kill -0 "$FE_PID" 2>/dev/null; then
        log_err "Frontend exited unexpectedly. Check $FRONTEND_LOG"
        "$DIR/stop_edunavika.command" >/dev/null 2>&1 || true
        exit 1
    fi
    if "$VENV_PYTHON" -c "import urllib.request; urllib.request.urlopen('http://${EDUNAVIKA_HOST}:${EDUNAVIKA_BACKEND_PORT}/health', timeout=1)" >/dev/null 2>&1 && \
       "$VENV_PYTHON" -c "import urllib.request; urllib.request.urlopen('http://${EDUNAVIKA_HOST}:${EDUNAVIKA_FRONTEND_PORT}/', timeout=1)" >/dev/null 2>&1; then
        READY=1
        break
    fi
    sleep 0.5
done

if [ "$READY" -ne 1 ]; then
    log_err "Services did not become ready within timeout. Check $BACKEND_LOG and $FRONTEND_LOG"
    "$DIR/stop_edunavika.command" >/dev/null 2>&1 || true
    exit 1
fi

log_ok "EduNavika Backend running (PID $BE_PID): http://${EDUNAVIKA_HOST}:${EDUNAVIKA_BACKEND_PORT}/health"
log_ok "EduNavika Frontend running (PID $FE_PID): http://${EDUNAVIKA_HOST}:${EDUNAVIKA_FRONTEND_PORT}/"
log_info "PID files stored in $EDUNAVIKA_RUNTIME_DIR"

if [ "$EDUNAVIKA_NO_BROWSER" != "1" ] && command -v open >/dev/null 2>&1; then
    open "http://${EDUNAVIKA_HOST}:${EDUNAVIKA_FRONTEND_PORT}" >/dev/null 2>&1 || true
fi

if [ "$NO_WAIT" -eq 1 ]; then
    log_info "Started in --no-wait mode. Run ./stop_edunavika.command to stop EduNavika."
    exit 0
fi

cleanup() {
    echo ""
    log_info "Stopping EduNavika services..."
    "$DIR/stop_edunavika.command"
    exit 0
}
trap cleanup INT TERM

echo "Press [Enter] to stop EduNavika services..."
read -r _
cleanup
