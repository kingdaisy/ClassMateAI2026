#!/usr/bin/env bash
set -euo pipefail

course_ui_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
course_backend_root="$(cd "$course_ui_root/backend" && pwd)"
course_legacy_backend_root="$(cd "$course_ui_root/.." && pwd)/part2_course_workflow"
course_port="${COURSE_PORT:-3000}"

if [[ "${1:-}" == "--offline" ]]; then
  export COURSE_MODEL_MODE=fake
  export COURSE_FIXTURE_IDS=b5:p104
  printf '%s\n' 'OFFLINE DEMO: scripted decisions and the gradient-clipping source page only.'
elif [[ $# -gt 0 ]]; then
  printf '%s\n' 'Usage: ./start-local.sh [--offline]'
  exit 2
fi

command -v uv >/dev/null || { printf '%s\n' 'Install uv before launching.'; exit 1; }
command -v npm >/dev/null || { printf '%s\n' 'Install Node.js/npm before launching.'; exit 1; }
(cd "$course_backend_root" && uv sync --locked)
if [[ ! -d "$course_ui_root/node_modules" ]]; then
  (cd "$course_ui_root" && npm ci --ignore-scripts)
fi
(cd "$course_ui_root" && npm run build)
course_pid_file="$course_ui_root/.local-server-$course_port.pid"
if [[ -f "$course_pid_file" ]]; then
  course_old_pid="$(cat "$course_pid_file")"
  if [[ "$course_old_pid" =~ ^[0-9]+$ ]] && kill -0 "$course_old_pid" 2>/dev/null; then
    course_old_command="$(ps -p "$course_old_pid" -o args=)"
    course_old_cwd="$(lsof -a -p "$course_old_pid" -d cwd -Fn 2>/dev/null | sed -n 's/^n//p')"
    if [[ "$course_old_command" == *" -m uvicorn course_workflow.api:create_app --factory --host 127.0.0.1 --port $course_port" ]] && [[ "$course_old_cwd" == "$course_backend_root" || "$course_old_cwd" == "$course_legacy_backend_root" ]]; then
      kill "$course_old_pid"
      for course_attempt in {1..30}; do
        kill -0 "$course_old_pid" 2>/dev/null || break
        sleep 0.1
      done
    else
      printf '%s\n' 'The saved PID belongs to another process; it was left untouched.'
      exit 1
    fi
  fi
fi
printf '%s\n' "$$" > "$course_pid_file"
printf '\n%s\n' "Open http://127.0.0.1:$course_port · Ctrl-C stops the server."
cd "$course_backend_root"
exec "$course_backend_root/.venv/bin/python" -m uvicorn course_workflow.api:create_app --factory --host 127.0.0.1 --port "$course_port"
