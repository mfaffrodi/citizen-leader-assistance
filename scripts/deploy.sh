#!/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

echo "==> Build frontend"
cd "$ROOT/frontend" && npm run build

echo "==> Deploy static files"
sudo mkdir -p /var/www/wargakita.ndstudio.id/.well-known/acme-challenge
sudo rsync -a --delete "$ROOT/frontend/dist/" /var/www/wargakita.ndstudio.id/
sudo chown -R www-data:www-data /var/www/wargakita.ndstudio.id

echo "==> Restart API"
sudo systemctl restart wargakita

echo "==> Reload nginx"
sudo nginx -t && sudo systemctl reload nginx

echo "Done. https://wargakita.ndstudio.id"
