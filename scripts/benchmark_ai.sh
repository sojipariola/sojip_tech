#!/bin/sh
# Benchmarks a model's real response time directly against Ollama's
# OpenAI-compatible endpoint — no FastAPI, no auth, no DB. Use this
# BEFORE testing through the actual app: it isolates "is the model
# itself fast on this machine" from "is the rest of the app working",
# so a slow result here means fix the model/hardware, and a fast result
# here but a slow result in the app UI means look at the app instead.
#
#   scripts/benchmark_ai.sh                        # http://localhost:11434, qwen3:8b, 3 runs
#   scripts/benchmark_ai.sh http://gpu-box:11434 qwen3:4b 5
#
# Exit status: 0 if all runs completed, 1 if the endpoint never answered.
# Needs: curl. python3 (for timing math) — falls back to `time` output if absent.
set -u

OLLAMA_URL="${1:-http://localhost:11434}"
MODEL="${2:-qwen3:8b}"
RUNS="${3:-3}"

echo "Benchmarking model '$MODEL' at $OLLAMA_URL over $RUNS run(s)"
echo "----------------------------------------------------------"

# A representative prompt: similar length/shape to a real field critique,
# so this number actually predicts what students will experience — a
# one-word prompt warms up unrealistically fast and hides the real cost.
SYSTEM='You are a supportive but honest project mentor for student teams. Be specific and brief.'
USER='Field: Problem
Question this field must answer: What specific problem, for whom, does this solve?
Student current answer:
Our app helps people manage their time better and be more productive throughout the day.

Give severity (info/warning/blocker) and a 2-3 sentence critique as JSON: {"severity": "...", "body": "..."}'

PAYLOAD=$(python3 -c "
import json, sys
print(json.dumps({
    'model': sys.argv[1],
    'messages': [
        {'role': 'system', 'content': '/no_think\n\n' + sys.argv[2]},
        {'role': 'user', 'content': sys.argv[3]},
    ],
    'temperature': 0.7,
    'max_tokens': 512,
}))
" "$MODEL" "$SYSTEM" "$USER")

command -v curl >/dev/null 2>&1 || { echo "curl is required" >&2; exit 1; }

echo "--- warm-up call (loads the model into memory; first call is always slower) ---"
WARMUP_START=$(date +%s)
curl -s -m 180 -o /dev/null -w 'HTTP %{http_code}\n' \
  -X POST "$OLLAMA_URL/v1/chat/completions" \
  -H 'Content-Type: application/json' \
  -d "$PAYLOAD"
WARMUP_END=$(date +%s)
echo "warm-up took $((WARMUP_END - WARMUP_START))s"
echo

FAILS=0
i=1
while [ "$i" -le "$RUNS" ]; do
  START=$(date +%s)
  CODE=$(curl -s -m 180 -o /tmp/bench_response.json -w '%{http_code}' \
    -X POST "$OLLAMA_URL/v1/chat/completions" \
    -H 'Content-Type: application/json' \
    -d "$PAYLOAD")
  END=$(date +%s)
  ELAPSED=$((END - START))

  if [ "$CODE" = "200" ]; then
    echo "run $i: ${ELAPSED}s (HTTP $CODE)"
  else
    echo "run $i: ${ELAPSED}s (HTTP $CODE — FAILED)"
    echo "  response: $(head -c 300 /tmp/bench_response.json 2>/dev/null)"
    FAILS=$((FAILS + 1))
  fi
  i=$((i + 1))
done

rm -f /tmp/bench_response.json
echo "----------------------------------------------------------"
if [ "$FAILS" -gt 0 ]; then
  echo "$FAILS of $RUNS run(s) failed — check the Ollama container logs."
  exit 1
fi
echo "All $RUNS run(s) completed. Compare this number across models/hardware before"
echo "changing OLLAMA_MODEL in .env — don't decide from a single anecdotal click."
