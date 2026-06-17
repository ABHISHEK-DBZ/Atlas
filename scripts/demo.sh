#!/usr/bin/env bash
# ATLAS — Demo Sequence Script
# Injects 3 disruptions over time and prints the API responses.
# Requires the backend to be running on :8000

BASE="http://localhost:8000"

echo "╔══════════════════════════════════════════════╗"
echo "║          ATLAS — Demo Sequence                ║"
echo "╚══════════════════════════════════════════════╝"
echo ""

# Check if backend is up
if ! curl -sf "$BASE/" > /dev/null 2>&1; then
    echo "ERROR: Backend not running on $BASE"
    echo "Start it first: cd backend && uvicorn api.main:app --reload --port 8000"
    exit 1
fi

echo "Backend is online."
echo ""

# Step 1: Inject capacity breach on a major route
echo "[1/3] Injecting capacity breach on R2 (Mumbai→Bengaluru)..."
curl -s -X POST "$BASE/disruptions/inject" \
  -H "Content-Type: application/json" \
  -d '{"type":"capacity_breach","target_route":"R2","severity":"high"}'
echo ""
echo ""

# Wait for agents to process
sleep 4

# Step 2: Inject route blockage
echo "[2/3] Injecting route blockage on R4 (Delhi→Kolkata)..."
curl -s -X POST "$BASE/disruptions/inject" \
  -H "Content-Type: application/json" \
  -d '{"type":"route_blocked","target_route":"R4","severity":"medium"}'
echo ""
echo ""

sleep 4

# Step 3: Inject demand spike
echo "[3/3] Injecting demand spike on R14 (Mumbai→Pune)..."
curl -s -X POST "$BASE/disruptions/inject" \
  -H "Content-Type: application/json" \
  -d '{"type":"demand_spike","target_route":"R14","severity":"high"}'
echo ""
echo ""

# Final state
sleep 2
echo ""
echo "=== Current Network State ==="
curl -s "$BASE/simulation/state" | python -m json.tool
echo ""
echo "=== Metrics ==="
curl -s "$BASE/metrics"
echo ""
echo ""
echo "Demo complete. Open http://localhost:5173 to see the dashboard."
