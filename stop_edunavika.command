#!/bin/bash
# =====================================================================
#                 STOPPING EDUNAVIKA SERVICES (macOS)
# =====================================================================
set -u

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR" || exit 1

EDUNAVIKA_RUNTIME_DIR="${EDUNAVIKA_RUNTIME_DIR:-$DIR/output/runtime}"
BACKEND_PID_FILE="$EDUNAVIKA_RUNTIME_DIR/backend.pid"
FRONTEND_PID_FILE="$EDUNAVIKA_RUNTIME_DIR/frontend.pid"

log_info() { echo "[INFO] $(date '+%Y-%m-%d %H:%M:%S') $*"; }
log_ok()   { echo "[OK]   $(date '+%Y-%m-%d %H:%M:%S') $*"; }
log_warn() { echo "[WARN] $(date '+%Y-%m-%d %H:%M:%S') $*"; }

stop_tracked_process() {
    local pid_file="$1"
    local label="$2"

    if [ ! -f "$pid_file" ]; then
        log_info "$label: no PID file ($pid_file); nothing to stop."
        return 0
    fi

    local pid port repo marker cmdline
    pid="$(awk -F= '/^pid=/{print $2}' "$pid_file" 2>/dev/null || true)"
    port="$(awk -F= '/^port=/{print $2}' "$pid_file" 2>/dev/null || true)"
    repo="$(awk -F= '/^repo=/{print $2}' "$pid_file" 2>/dev/null || true)"
    marker="$(awk -F= '/^marker=/{print $2}' "$pid_file" 2>/dev/null || true)"

    if [ -z "$pid" ] || ! [[ "$pid" =~ ^[0-9]+$ ]]; then
        log_warn "$label: malformed PID file $pid_file; removing safely."
        rm -f "$pid_file"
        return 0
    fi

    if [ -n "$repo" ] && [ "$repo" != "$DIR" ]; then
        log_warn "$label: PID file belongs to another directory ($repo); refusing to stop."
        return 1
    fi

    if ! kill -0 "$pid" 2>/dev/null; then
        log_info "$label: stale PID $pid is not running; removing $pid_file."
        rm -f "$pid_file"
        return 0
    fi

    cmdline="$(ps -p "$pid" -o command= 2>/dev/null || true)"
    if [ -z "$cmdline" ]; then
        log_info "$label: process $pid exited; removing $pid_file."
        rm -f "$pid_file"
        return 0
    fi

    # Validate process ownership before sending any signal
    local owned=0
    if [ -n "$marker" ] && [[ "$cmdline" == *"$marker"* ]]; then
        owned=1
    elif [ -n "$port" ] && [[ "$cmdline" == *"$port"* ]]; then
        owned=1
    elif [[ "$cmdline" == *"$DIR"* ]]; then
        owned=1
    fi

    if [ "$owned" -ne 1 ]; then
        log_warn "$label: PID $pid command ('$cmdline') does not match EduNavika ($marker / $DIR). Refusing to kill; removing stale PID file."
        rm -f "$pid_file"
        return 0
    fi

    log_info "$label: stopping EduNavika PID $pid (port ${port:-unknown})..."
    pkill -TERM -P "$pid" 2>/dev/null || true
    kill -TERM "$pid" 2>/dev/null || true

    local waited=0
    while [ "$waited" -lt 10 ]; do
        if ! kill -0 "$pid" 2>/dev/null; then
            break
        fi
        sleep 0.5
        waited=$((waited + 1))
    done

    if kill -0 "$pid" 2>/dev/null; then
        log_warn "$label: PID $pid did not exit after SIGTERM; sending SIGKILL."
        kill -KILL "$pid" 2>/dev/null || true
    fi

    rm -f "$pid_file"
    log_ok "$label: stopped."
    return 0
}

echo "====================================================================="
echo "                 STOPPING EDUNAVIKA SERVICES (macOS)                 "
echo "====================================================================="

stop_tracked_process "$FRONTEND_PID_FILE" "EduNavika Frontend"
stop_tracked_process "$BACKEND_PID_FILE" "EduNavika Backend"

log_ok "EduNavika shutdown complete (shared services and unrelated processes untouched)."
exit 0
