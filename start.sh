#!/usr/bin/env bash
set -e

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"

(
  cd "$ROOT_DIR/backend"
  .venv/bin/python -m app.maintenance prepare
)

echo "🚀 Запуск «Т-Навигация» (Backend FastAPI + Frontend React/Vite)..."

(
  cd "$ROOT_DIR/backend"
  exec .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
) &
BACK_PID=$!

(
  cd "$ROOT_DIR/frontend"
  exec npm run dev -- --host 127.0.0.1 --port 5173
) &
FRONT_PID=$!

(
  cd "$ROOT_DIR/backend"
  exec .venv/bin/python -m app.maintenance worker
) &
WORKER_PID=$!

trap 'kill "$BACK_PID" "$FRONT_PID" "$WORKER_PID" 2>/dev/null || true' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

echo ""
echo "✅ Сервис запущен:"
echo "   • Веб-приложение:    http://127.0.0.1:5173"
echo "   • API Swagger Docs:  http://127.0.0.1:8000/docs"
echo "   • Синтетический вуз: http://127.0.0.1:8000/synthetic-vuz"
echo ""
echo "Нажмите Ctrl+C для остановки."
wait
