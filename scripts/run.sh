#!/usr/bin/env bash
# ATLAS — Run Script
# Starts both backend and frontend for development.

set -e

echo "╔══════════════════════════════════════════════╗"
echo "║     ATLAS — Multi-Agent System Launch        ║"
echo "╚══════════════════════════════════════════════╝"
echo ""

DIR="$(cd "$(dirname "$0")/.." && pwd)"

# Backend
echo "[1/2] Starting backend (uvicorn)..."
cd "$DIR/backend"
source .venv/bin/activate 2>/dev/null || true
python main.py &
BACKEND_PID=$!
echo "  → PID $BACKEND_PID on :8000"

# Frontend
echo "[2/2] Starting frontend (Vite)..."
cd "$DIR/frontend"
npm run dev &
FRONTEND_PID=$!
echo "  → PID $FRONTEND_PID on :5173"

echo ""
echo "  Dashboard: http://localhost:5173"
echo "  API:       http://localhost:8000"
echo "  Docs:      http://localhost:8000/docs"
echo ""
echo "  Press Ctrl+C to stop both servers."
echo ""

# Trap SIGINT and kill both
cleanup() {
    echo ""
    echo "Shutting down..."
    kill $BACKEND_PID $FRONTEND_PID 2>/dev/null
    wait $BACKEND_PID $FRONTEND_PID 2>/dev/null
    echo "Done."
}
trap cleanup EXIT INT TERM

# Wait for either to exit
wait
