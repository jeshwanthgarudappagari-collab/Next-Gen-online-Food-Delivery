#!/usr/bin/env bash
# EC2 User-Data bootstrap script for Amazon Linux 2023
set -euo pipefail

APP_DIR="/opt/cloudbite"
APP_USER="cloudbite"
REPO_URL="${REPO_URL:-}"
AWS_REGION="${AWS_REGION:-us-east-1}"

dnf update -y
dnf install -y python3.12 python3.12-pip nginx git nodejs npm

if ! id -u "${APP_USER}" >/dev/null 2>&1; then
  useradd --system --create-home --shell /sbin/nologin "${APP_USER}"
fi

mkdir -p "${APP_DIR}"
if [[ -n "${REPO_URL}" && ! -d "${APP_DIR}/.git" ]]; then
  git clone "${REPO_URL}" "${APP_DIR}"
fi
chown -R "${APP_USER}:${APP_USER}" "${APP_DIR}"

# Setup Python virtualenv if repo already synced
if [[ -f "${APP_DIR}/backend/requirements.txt" ]]; then
  sudo -u "${APP_USER}" python3.12 -m venv "${APP_DIR}/backend/.venv"
  sudo -u "${APP_USER}" "${APP_DIR}/backend/.venv/bin/pip" install --upgrade pip
  sudo -u "${APP_USER}" "${APP_DIR}/backend/.venv/bin/pip" install -r "${APP_DIR}/backend/requirements.txt"
fi

# Build React frontend if present
if [[ -f "${APP_DIR}/frontend/package.json" ]]; then
  cd "${APP_DIR}/frontend"
  npm ci
  npm run build
  chown -R "${APP_USER}:${APP_USER}" "${APP_DIR}/frontend/dist"
fi

# Install systemd unit and Nginx configuration
if [[ -f "${APP_DIR}/infra/ec2/cloudbite.service" ]]; then
  cp "${APP_DIR}/infra/ec2/cloudbite.service" /etc/systemd/system/cloudbite.service
  systemctl daemon-reload
  systemctl enable cloudbite.service
fi

if [[ -f "${APP_DIR}/infra/ec2/nginx-cloudbite.conf" ]]; then
  cp "${APP_DIR}/infra/ec2/nginx-cloudbite.conf" /etc/nginx/conf.d/cloudbite.conf
  rm -f /etc/nginx/conf.d/default.conf || true
  nginx -t
  systemctl enable --now nginx
fi

echo "CloudBite EC2 bootstrap complete. Ensure ${APP_DIR}/backend/.env is configured before starting cloudbite.service."
