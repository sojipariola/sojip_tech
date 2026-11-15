#!/usr/bin/env bash
# One-time setup of a fresh Ubuntu 22.04/24.04 VPS for sojip.tech.
#
# Run it as root on the new server (copy it there, or paste it):
#   bash vps-setup.sh
#   REPO=git@github.com:sojipariola/sojip_tech.git bash vps-setup.sh   # private repo, via a deploy key
#
# It is safe to run again; each step skips what is already done.
#
# What it does:
#   1. installs Docker (with the Compose plugin), git, make, curl
#   2. creates the "sojip" user that owns the app and runs deploys (in the docker group)
#   3. firewall: only SSH, HTTP and HTTPS are reachable
#   4. adds a swap file if the server has none (the image builds need the headroom)
#   5. turns on automatic security updates
#   6. clones the repository into /opt/sojip and creates .env.production from the example
#
# Afterwards: fill in /opt/sojip/.env.production and run the first deploy
# (docs/DEPLOY_SOJIP_TECH.md, "First deploy").
set -euo pipefail

APP_USER="${APP_USER:-sojip}"
APP_DIR="${APP_DIR:-/opt/sojip}"
REPO="${REPO:-https://github.com/sojipariola/sojip_tech.git}"
BRANCH="${BRANCH:-main}"
SWAP_SIZE="${SWAP_SIZE:-4G}"

say() { printf '\n\033[1m==> %s\033[0m\n' "$*"; }
[[ $EUID -eq 0 ]] || { echo "Run this as root (sudo -i first)." >&2; exit 1; }
command -v apt-get >/dev/null || { echo "This script is for Ubuntu/Debian." >&2; exit 1; }

say "Packages"
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get install -yq ca-certificates curl git make ufw unattended-upgrades openssl

if ! command -v docker >/dev/null || ! docker compose version >/dev/null 2>&1; then
  say "Docker"
  install -m 0755 -d /etc/apt/keyrings
  # shellcheck disable=SC1091
  . /etc/os-release
  curl -fsSL "https://download.docker.com/linux/${ID}/gpg" -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/${ID} ${VERSION_CODENAME} stable" \
    > /etc/apt/sources.list.d/docker.list
  apt-get update -q
  apt-get install -yq docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi
systemctl enable --now docker
docker compose version

say "User ${APP_USER}"
if ! id "$APP_USER" >/dev/null 2>&1; then
  adduser --disabled-password --gecos "" "$APP_USER"
fi
usermod -aG docker "$APP_USER"
# Let the deploy user log in with the same keys as root (you can prune later).
install -d -m 700 -o "$APP_USER" -g "$APP_USER" "/home/$APP_USER/.ssh"
if [[ -f /root/.ssh/authorized_keys && ! -s "/home/$APP_USER/.ssh/authorized_keys" ]]; then
  install -m 600 -o "$APP_USER" -g "$APP_USER" /root/.ssh/authorized_keys "/home/$APP_USER/.ssh/authorized_keys"
fi

say "Firewall (SSH, HTTP, HTTPS only)"
ufw allow OpenSSH >/dev/null
ufw allow 80/tcp >/dev/null
ufw allow 443/tcp >/dev/null
ufw allow 443/udp >/dev/null   # HTTP/3
ufw --force enable
ufw status
# Note: Docker publishes container ports past ufw. docker-compose.prod.yml only
# publishes Caddy's 80/443; keep it that way (no "ports:" on postgres/redis).

if [[ -z "$(swapon --show --noheadings)" ]]; then
  say "Swap (${SWAP_SIZE})"
  fallocate -l "$SWAP_SIZE" /swapfile
  chmod 600 /swapfile
  mkswap /swapfile >/dev/null
  swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

say "Automatic security updates"
dpkg-reconfigure -f noninteractive unattended-upgrades

say "Code in ${APP_DIR}"
install -d -o "$APP_USER" -g "$APP_USER" "$APP_DIR"
if [[ ! -d "$APP_DIR/.git" ]]; then
  if [[ "$REPO" == git@* ]]; then
    KEY="/home/$APP_USER/.ssh/id_ed25519"
    if [[ ! -f "$KEY" ]]; then
      sudo -u "$APP_USER" ssh-keygen -q -t ed25519 -N "" -C "sojip-vps-deploy-key" -f "$KEY"
    fi
    sudo -u "$APP_USER" sh -c 'ssh-keyscan -t ed25519 github.com >> ~/.ssh/known_hosts 2>/dev/null'
    if ! sudo -u "$APP_USER" git ls-remote "$REPO" >/dev/null 2>&1; then
      echo
      echo "Add this public key to GitHub → sojip_tech → Settings → Deploy keys (read-only), then run this script again:"
      echo
      cat "$KEY.pub"
      exit 0
    fi
  fi
  sudo -u "$APP_USER" git clone --branch "$BRANCH" "$REPO" "$APP_DIR"
fi
if [[ ! -f "$APP_DIR/.env.production" ]]; then
  sudo -u "$APP_USER" cp "$APP_DIR/.env.production.example" "$APP_DIR/.env.production"
  chmod 600 "$APP_DIR/.env.production"
  CREATED_ENV=1
fi

say "Done"
cat <<EOF
Server is ready. Next:
  1. Point DNS at this server:  A  sojip.tech      -> $(curl -fsS -4 https://ifconfig.me 2>/dev/null || echo "<this server's IPv4>")
                                A  www.sojip.tech  -> same address
  2. Fill in the settings:      sudo -u ${APP_USER} nano ${APP_DIR}/.env.production
                                (DOMAIN=sojip.tech and every other value)${CREATED_ENV:+  ← just created from the example}
  3. First deploy:              sudo -iu ${APP_USER}
                                cd ${APP_DIR} && make prod-up && make prod-ps
  Full guide: ${APP_DIR}/docs/DEPLOY_SOJIP_TECH.md
EOF
