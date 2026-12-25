#!/bin/sh
# Control plane, both workers and the console, in one terminal. Stopping this stops all of them.
# AGENT_MODEL=script:$HOME/.cache/countersign/demo/script.json runs the demo without any AI.
set -eu
cd "$(dirname "$0")/.."
jar=$(ls control-plane/target/control-plane-*.jar 2>/dev/null | grep -v plain | head -1)
[ -n "$jar" ] || { echo "Build the control plane first: make control"; exit 1; }
[ -d console/.next-console ] || (cd console && npm ci && npm run build:console)
java=${JAVA_HOME:+$JAVA_HOME/bin/}java

# With `make up-full`: hospital events come in through Kafka, and every service reports traces to http://localhost:3300
if [ "${FULL:-}" = 1 ]; then
  export TELEMETRY=true OTLP=http://127.0.0.1:4318
  ingest=$(ls ingest/target/ingest-*.jar 2>/dev/null | head -1)
  [ -n "$ingest" ] || { echo "Build the ingest service first: make control"; exit 1; }
fi

trap 'trap - INT TERM EXIT; kill 0' INT TERM EXIT
"$java" -Xmx384m -jar "$jar" &
[ -z "${ingest:-}" ] || "$java" -Xmx384m --enable-native-access=ALL-UNNAMED -jar "$ingest" &
.venv/bin/python -m countersign.workers.agent &
.venv/bin/python -m countersign.workers.verifier &
(cd console && npm run start:console) &
wait
