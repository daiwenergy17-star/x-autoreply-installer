#!/data/data/com.termux/files/usr/bin/bash
set -e
cd ~/THOTH_MIGRATION_IMPORT

BUS_BIN="THOTH_KHEPRI_X/infrastructure/event_bus/target/release/thoth_event_bus"
LLAMA_SRV="THOTH_KHEPRI_X/runtime/llama.cpp/build/bin/llama-server"
MODEL_FILE="THOTH_KHEPRI_X/models/qwen2.5-1.5b-instruct-q4_k_m.gguf"

"$BUS_BIN" > THOTH_KHEPRI_X/logs/rust_bus.log 2>&1 &
BUS_PID=$!
echo "Rust Event Bus started (PID=$BUS_PID)"

LLAMA_PID=""
if [ -x "$LLAMA_SRV" ] && [ -f "$MODEL_FILE" ]; then
  "$LLAMA_SRV" -m "$MODEL_FILE" --host 127.0.0.1 --port 8081 -c 2048 -t 4 > THOTH_KHEPRI_X/logs/llama_server.log 2>&1 &
  LLAMA_PID=$!
  echo "Local Qwen2.5-1.5B llama-server starting on 127.0.0.1:8081 (PID=$LLAMA_PID)"
fi

cleanup() {
  echo "Stopping THOTH KHEPRI-X..."
  [ -n "$LLAMA_PID" ] && kill "$LLAMA_PID" 2>/dev/null || true
  kill "$BUS_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

sleep 1.0
PYTHONPATH=. python3 -m THOTH_KHEPRI_X.interfaces.runtime_server
