#!/usr/bin/env bash
set -euo pipefail

API_URL="${1:-https://api.13.232.209.120.sslip.io}"
FRONTEND_URL="${2:-https://kivitypes.amplify.app}"

echo "Local backend health:"
curl -fsS http://localhost:8080/health
echo

echo "Public API health:"
curl -fsS "$API_URL/health"
echo

echo "CORS preflight for login:"
curl -fsS -i -X OPTIONS "$API_URL/api/auth/login" \
  -H "Origin: $FRONTEND_URL" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type" | sed -n '1,20p'
echo

echo "Container status:"
docker compose -f docker-compose.free.yml ps
