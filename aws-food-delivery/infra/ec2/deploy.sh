#!/usr/bin/env bash
# Idempotent EC2 deployment script for CloudBite
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/cloudbite}"
RUN_PROVISION="${RUN_PROVISION:-false}"

echo "==> Deploying CloudBite from ${APP_DIR}"
cd "${APP_DIR}"

if [[ -d ".git" ]]; then
  git pull --ff-only
fi

echo "==> Installing Python backend dependencies"
cd "${APP_DIR}/backend"
if [[ ! -d ".venv" ]]; then
  python3.12 -m venv .venv
fi
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

if [[ "${RUN_PROVISION}" == "true" ]]; then
  echo "==> Ensuring DynamoDB tables & seed data"
  .venv/bin/python scripts/setup_dynamodb.py --seed
  echo "==> Ensuring SNS topics"
  .venv/bin/python scripts/setup_sns.py
fi

echo "==> Building React frontend"
cd "${APP_DIR}/frontend"
npm ci
npm run build

echo "==> Reloading systemd service and Nginx"
sudo cp "${APP_DIR}/infra/ec2/cloudbite.service" /etc/systemd/system/cloudbite.service
sudo cp "${APP_DIR}/infra/ec2/nginx-cloudbite.conf" /etc/nginx/conf.d/cloudbite.conf
sudo systemctl daemon-reload
sudo systemctl enable cloudbite.service
sudo systemctl restart cloudbite.service
sudo nginx -t
sudo systemctl reload nginx

echo "==> Verifying local API health"
sleep 2
curl -fsS http://127.0.0.1/api/health
echo ""
echo "==> CloudBite deployment completed successfully."
