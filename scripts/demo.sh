#!/usr/bin/env bash
# Drive orders through the saga and read back the projection.
# Usage: ./scripts/demo.sh [amount_cents]   (default 4200 → confirmed)
set -euo pipefail
API=${API:-http://localhost:8000}
AMOUNT=${1:-4200}

echo "→ placing order for ${AMOUNT} cents"
ORDER_ID=$(curl -s "$API/orders" \
  -H 'content-type: application/json' \
  -d "{\"customer_id\":\"c1\",\"amount_cents\":${AMOUNT}}" \
  | python -c "import sys,json;print(json.load(sys.stdin)['order_id'])")
echo "  order_id=${ORDER_ID}"

echo "→ waiting for the saga to settle..."
for _ in $(seq 1 15); do
  sleep 1
  DOC=$(curl -s "$API/orders/${ORDER_ID}" || true)
  STATUS=$(echo "$DOC" | python -c "import sys,json;d=json.load(sys.stdin);print(d.get('status','?'))" 2>/dev/null || echo "pending")
  echo "  status=${STATUS}"
  case "$STATUS" in
    confirmed|cancelled) break ;;
  esac
done

echo "→ final read-model document:"
curl -s "$API/orders/${ORDER_ID}" | python -m json.tool
