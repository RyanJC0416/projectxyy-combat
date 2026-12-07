#!/usr/bin/env bash
set -euo pipefail

BRIDGE_PORT="${TZ_UNITY_MCP_BRIDGE_PORT:-47123}"
HTTP_PORT="${TZ_UNITY_MCP_HTTP_PORT:-47124}"
DLL="${UNITY_MCP_DLL:-/Volumes/UnityMac/WorkSpace_Ryan_Mac/client/dev/tools/unitymcp/Server~/net8/McpServer.dll}"
PID_FILE="${TZ_UNITY_MCP_PID_FILE:-/Volumes/UnityMac/WorkSpace_Ryan_Mac/client/unity/Temp/mcp-server.pid}"
LOG_FILE="${TZ_UNITY_MCP_LOG_FILE:-/tmp/tz-unity-mcp.log}"

port_listening() {
  lsof -iTCP:"$1" -sTCP:LISTEN -P -n >/dev/null 2>&1
}

if port_listening "$BRIDGE_PORT" && port_listening "$HTTP_PORT"; then
  echo "tz-unity MCP server is already listening on ws://127.0.0.1:${BRIDGE_PORT} and http://127.0.0.1:${HTTP_PORT}/mcp"
  if [[ -f "$PID_FILE" ]]; then
    echo "PID: $(cat "$PID_FILE")"
  fi
  exit 0
fi

DOTNET_BIN=""
for candidate in "/Users/ryan/.local/bin/dotnet" "$(command -v dotnet 2>/dev/null || true)" "/usr/local/share/dotnet/dotnet"; do
  if [[ -n "$candidate" && -x "$candidate" ]]; then
    DOTNET_BIN="$candidate"
    break
  fi
done

if [[ -z "$DOTNET_BIN" ]]; then
  echo "ERROR: dotnet executable not found." >&2
  exit 1
fi

if [[ ! -f "$DLL" ]]; then
  echo "ERROR: McpServer.dll not found at: $DLL" >&2
  exit 1
fi

mkdir -p "$(dirname "$PID_FILE")"
export DOTNET_ROLL_FORWARD=Major
export TZ_UNITY_MCP_PID_FILE="$PID_FILE"

nohup "$DOTNET_BIN" exec "$DLL" --bridge-port "$BRIDGE_PORT" --http-port "$HTTP_PORT" </dev/null >"$LOG_FILE" 2>&1 &
LAUNCH_PID=$!

for _ in $(seq 1 40); do
  if port_listening "$BRIDGE_PORT" && port_listening "$HTTP_PORT"; then
    ACTUAL_PID="$LAUNCH_PID"
    if [[ -f "$PID_FILE" ]]; then
      ACTUAL_PID="$(cat "$PID_FILE")"
    fi
    echo "tz-unity MCP server started (PID ${ACTUAL_PID})"
    echo "  Bridge: ws://127.0.0.1:${BRIDGE_PORT}"
    echo "  HTTP:   http://127.0.0.1:${HTTP_PORT}/mcp"
    echo "  Log:    ${LOG_FILE}"
    exit 0
  fi
  sleep 0.2
done

echo "ERROR: tz-unity MCP server failed to listen within 8s. Last log lines:" >&2
tail -n 30 "$LOG_FILE" >&2 || true
exit 1
