#!/usr/bin/env bash
# Idempotent VPS setup for Rantai Siaga (Ubuntu 24.04). Run as a sudo-capable user:
#   DOMAIN=<label>.<region>.cloudapp.azure.com bash deploy/setup_vps.sh
set -euo pipefail
: "${DOMAIN:?set DOMAIN}"
REPO_DIR=/srv/rantai

sudo apt-get update -y
sudo apt-get install -y ufw unattended-upgrades sqlite3 git curl debian-keyring debian-archive-keyring apt-transport-https espeak-ng

# Firewall: SSH + HTTP(S) only
sudo ufw allow OpenSSH && sudo ufw allow 80/tcp && sudo ufw allow 443/tcp && sudo ufw --force enable

# Caddy (official repository)
if ! command -v caddy >/dev/null; then
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | sudo gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' | sudo tee /etc/apt/sources.list.d/caddy-stable.list
  sudo apt-get update -y && sudo apt-get install -y caddy
fi

# ntfy (official repository)
if ! command -v ntfy >/dev/null; then
  sudo mkdir -p /etc/apt/keyrings
  sudo curl -fsSL -o /etc/apt/keyrings/ntfy.gpg https://archive.ntfy.sh/apt/keyring.gpg
  echo "deb [arch=amd64 signed-by=/etc/apt/keyrings/ntfy.gpg] https://archive.ntfy.sh/apt stable main" | sudo tee /etc/apt/sources.list.d/ntfy.list
  sudo apt-get update -y && sudo apt-get install -y ntfy
fi
sed "s/\${DOMAIN}/$DOMAIN/" "$REPO_DIR/deploy/ntfy/server.yml" | sudo tee /etc/ntfy/server.yml >/dev/null

# App user, uv, Python 3.12
id rantai >/dev/null 2>&1 || sudo useradd --system --home "$REPO_DIR" --shell /usr/sbin/nologin rantai
sudo mkdir -p "$REPO_DIR/var" && sudo chown -R rantai:rantai "$REPO_DIR/var" && sudo chmod 700 "$REPO_DIR/var"
command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sudo env UV_INSTALL_DIR=/usr/local/bin sh
# Python goes in a shared dir: under root's home the rantai service user could not execute it
cd "$REPO_DIR" && sudo env UV_PYTHON_INSTALL_DIR=/opt/uv-python uv python install 3.12 && sudo env UV_PYTHON_INSTALL_DIR=/opt/uv-python uv sync --frozen --no-dev
sudo chown -R rantai:rantai "$REPO_DIR/.venv"

# .env must exist (copied by hand, never committed); DB lives in var/ with tight permissions
test -f "$REPO_DIR/.env" || { echo "Copy your .env to $REPO_DIR/.env first (scp)"; exit 1; }
sudo chown rantai:rantai "$REPO_DIR/.env" && sudo chmod 600 "$REPO_DIR/.env"
# Settings read .env from the working directory, so no secret ever appears on a command line
(cd "$REPO_DIR" && sudo -u rantai "$REPO_DIR/.venv/bin/rantai-init")

# Services
sudo cp "$REPO_DIR"/deploy/systemd/*.service /etc/systemd/system/
echo "DOMAIN=$DOMAIN" | sudo tee /etc/default/caddy-rantai >/dev/null
sudo mkdir -p /etc/systemd/system/caddy.service.d
printf '[Service]\nEnvironmentFile=/etc/default/caddy-rantai\n' | sudo tee /etc/systemd/system/caddy.service.d/rantai.conf >/dev/null
sudo cp "$REPO_DIR/deploy/Caddyfile" /etc/caddy/Caddyfile
sudo systemctl daemon-reload
sudo systemctl enable --now rantai-api rantai-worker ntfy caddy
sudo systemctl restart caddy

# Daily DB backup, keep 3
echo "15 3 * * * rantai sqlite3 $REPO_DIR/var/rantai.db \".backup $REPO_DIR/var/backup-\$(date +\\%u).db\" && ls -t $REPO_DIR/var/backup-*.db | tail -n +4 | xargs -r rm" | sudo tee /etc/cron.d/rantai-backup >/dev/null

echo "Done. Check: curl -s https://$DOMAIN/healthz"
