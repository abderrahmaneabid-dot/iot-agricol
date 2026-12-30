#!/usr/bin/env bash
set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Detecter Python (priorite l .venv ila kan)
if [ -x "$SCRIPT_DIR/.venv/Scripts/python.exe" ]; then
  PYTHON="$SCRIPT_DIR/.venv/Scripts/python.exe"
elif [ -x "$SCRIPT_DIR/.venv/bin/python" ]; then
  PYTHON="$SCRIPT_DIR/.venv/bin/python"
else
  PYTHON="python"
fi

mkdir -p logs

PIDS=()

cleanup() {
  echo ""
  echo "Arrêt de Smart Agro IoT..."
  for pid in "${PIDS[@]}"; do
    if kill -0 "$pid" 2>/dev/null; then
      kill "$pid" 2>/dev/null || true
    fi
  done
  wait 2>/dev/null || true
  echo "Tous les services sont arrêtés."
}

trap cleanup INT TERM EXIT

start_service() {
  local name="$1"
  local logfile="$2"
  shift 2
  echo "Démarrage de $name..."
  PYTHONUTF8=1 PYTHONIOENCODING=utf-8 "$PYTHON" -u "$@" >"$logfile" 2>&1 &
  local pid=$!
  PIDS+=("$pid")
  sleep 1
}

start_service "Actionneur CoAP (pompe)" "logs/actuator.log" actuator_node.py
start_service "IoT Gateway" "logs/gateway.log" iot_gateway.py
start_service "Capteurs virtuels" "logs/sensors.log" sensors_node.py
start_service "Dashboard Flask" "logs/dashboard.log" dashboard/app.py

echo ""
echo "Smart Agro IoT en cours d'exécution :"
echo "  - Dashboard : http://127.0.0.1:5000"
echo "  - Logs      : logs/actuator.log | logs/gateway.log | logs/sensors.log | logs/dashboard.log"
echo "  - Appuie sur Ctrl+C pour tout arrêter."
echo ""

# Afficher les logs en direct (Gateway + Sensors + Dashboard)
tail -n 10 -f logs/gateway.log logs/sensors.log logs/dashboard.log