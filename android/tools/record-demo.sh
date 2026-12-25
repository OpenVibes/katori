#!/usr/bin/env bash
# Records the demo server's real answers for the unit tests and the drawn screens.
#   (in the repo's root) .venv/bin/python -m katori.cli demo --port 8674     then, here:  tools/record-demo.sh
set -euo pipefail
cd "$(dirname "$0")/../app/src/test/resources/demo"
base="${1:-http://127.0.0.1:8674}/api/v1"
token=$(curl -sf "$base/auth/login" -H 'content-type: application/json' \
  -d '{"email":"demo@example.com","password":"demo-password-1","client":"phone","device":"recorder"}' | sed 's/.*"token":"\([^"]*\)".*/\1/')
get() { curl -sf "$base$1" -H "Authorization: Bearer $token" -o "$2"; }
ago() { TZ=Asia/Kolkata date -d "$1 days ago" +%F; }
get /bundle bundle.json
get /auth/me me.json
get "/range?from=$(ago 6)&to=$(ago 0)" range-week.json
get "/range?from=$(ago 29)&to=$(ago 0)" range-month.json
get "/day?date=$(ago 17)" day-old.json
get /portions portions.json
get "/foods?kind=mine&limit=50" foods-mine.json
get "/foods?q=dal&limit=12" foods-dal.json
get "/foods?q=xyzzy&limit=12" foods-none.json
get /foods/dish:roti food-roti.json
get /profile profile.json
get "/changes?limit=30" changes.json
get "/meals?deleted=1&limit=50" trash.json
get /keys keys.json
for id in 5 6 7; do get "/photos/$id/card" "photo-$id.jpg"; done
