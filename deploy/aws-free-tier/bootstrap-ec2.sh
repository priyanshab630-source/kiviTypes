#!/usr/bin/env bash
set -euo pipefail

# DOR free-tier EC2 bootstrap for Ubuntu 22.04.
# Run as the ubuntu user after connecting with EC2 Instance Connect.

REPO_URL="${REPO_URL:-https://github.com/priyanshab630-source/kiviTypes.git}"
APP_DIR="${APP_DIR:-$HOME/kiviTypes}"

sudo apt update
sudo apt install -y git docker.io docker-compose-v2 caddy curl
sudo usermod -aG docker "$USER" || true

if ! swapon --show | grep -q '/swapfile'; then
  sudo fallocate -l 2G /swapfile
  sudo chmod 600 /swapfile
  sudo mkswap /swapfile
  sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
fi

if [ ! -d "$APP_DIR/.git" ]; then
  git clone "$REPO_URL" "$APP_DIR"
fi

cd "$APP_DIR"
git pull origin main || true
if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created .env. Edit it before starting the stack."
fi

echo "Next steps:"
echo "1. nano $APP_DIR/.env"
echo "2. sudo nano /etc/caddy/Caddyfile"
echo "3. cd $APP_DIR && docker compose -f docker-compose.free.yml up -d --build"
echo "4. curl http://localhost:8080/health"
