#!/data/data/com.termux/files/usr/bin/bash
set -e
cd ~/THOTH_MIGRATION_IMPORT

BUS_BIN="THOTH_KHEPRI_X/infrastructure/event_bus/target/release/thoth_event_bus"
if [ ! -x "$BUS_BIN" ]; then
  cargo build --release --manifest-path THOTH_KHEPRI_X/infrastructure/event_bus/Cargo.toml
fi

"$BUS_BIN" > THOTH_KHEPRI_X/logs/rust_bus.log 2>&1 &
BUS_PID=$!
echo "Rust Event Bus started (PID=$BUS_PID)"

cleanup() {
  echo "Stopping THOTH KHEPRI-X..."
  kill "$BUS_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

sleep 0.5
PYTHONPATH=. python3 -m THOTH_KHEPRI_X.interfaces.runtime_server
