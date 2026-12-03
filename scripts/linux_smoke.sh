#!/usr/bin/env bash
set -euo pipefail
work=$(mktemp -d)
export DOCUMIND_DATA_DIR="$work/source" DOCUMIND_PUBLIC_DEMO=true PORT=18055 RENDER=1
export DOCUMIND_OWNER_PASSWORD=$(python -c 'import secrets;print(secrets.token_urlsafe(32))')
export SECRET_KEY=$(python -c 'import secrets;print(secrets.token_urlsafe(32))')
base="http://127.0.0.1:$PORT"
auth=(--user "owner:$DOCUMIND_OWNER_PASSWORD")
pid=""
stop() {
    if [[ -n "$pid" ]]; then kill "$pid"; wait "$pid"; pid=""; fi
}
trap stop EXIT
start() {
    gunicorn --workers 1 --threads 1 --bind 0.0.0.0:$PORT app:app &
    pid=$!
    for i in {1..50}; do
        if curl --silent --fail "${auth[@]}" "$base/api/status" > "$work/status"; then
            python -c 'import json,sys;assert json.load(open(sys.argv[1]))["status"]=="online"' "$work/status"
            return
        fi
        sleep 0.2
    done
    return 1
}
ask() {
    curl -fsS -H 'Content-Type: application/json' -d '{"question":"What is the capital of Birchland?"}' "$base/ask" > "$work/answer"
    python -c 'import json,sys;a=json.load(open(sys.argv[1]));assert a["answer_status"]=="answered" and a["answer_text"]=="The capital of Birchland is Bellport." and a["sources"][0]["filename"]=="staging.txt"' "$work/answer"
}
start
[[ $(curl -s -o /dev/null -w '%{http_code}' "$base/") == 200 ]]
[[ $(curl -s -o /dev/null -w '%{http_code}' "$base/api/export/json") == 401 ]]
[[ $(curl -s -o /dev/null -w '%{http_code}' -X POST "$base/api/workspace/reset") == 401 ]]
printf '%s\n' 'Bellport is the capital of Birchland.' > "$work/staging.txt"
curl -fsS -F "file=@$work/staging.txt" "$base/upload" > "$work/upload"
ask
stop
start
ask
cmp "$work/staging.txt" "$DOCUMIND_DATA_DIR"/uploads/*_staging.txt
python scripts/backup_restore.py backup --source "$DOCUMIND_DATA_DIR" --dest "$work/backup"
python scripts/backup_restore.py verify --target "$work/backup"
stop
export DOCUMIND_DATA_DIR="$work/restored"
python scripts/backup_restore.py restore --backup "$work/backup" --dest "$DOCUMIND_DATA_DIR"
cmp "$work/staging.txt" "$DOCUMIND_DATA_DIR"/uploads/*_staging.txt
start
ask
echo 'Linux authenticated restart and recovery checks passed.'
