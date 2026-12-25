#!/bin/sh
# Control plane, both workers and the console, in one terminal. Stopping this stops all of them.
# AGENT_MODEL=script:$HOME/.cache/countersign/demo/script.json runs the demo without any AI.
set -eu
cd "$(dirname "$0")/.."
jar=$(ls control-plane/target/control-plane-*.jar 2>/dev/null | grep -v plain | head -1)
[ -n "$jar" ] || { echo "Build the control plane first: make control"; exit 1; }
[ -d console/.next-console ] || (cd console && npm ci && npm run build:console)
java=${JAVA_HOME:+$JAVA_HOME/bin/}java

trap 'trap - INT TERM EXIT; kill 0' INT TERM EXIT
"$java" -Xmx384m -jar "$jar" &
.venv/bin/python -m countersign.workers.agent &
.venv/bin/python -m countersign.workers.verifier &
(cd console && npm run start:console) &
wait
