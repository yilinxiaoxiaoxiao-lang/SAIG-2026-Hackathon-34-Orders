#!/usr/bin/env bash
set -Eeuo pipefail
trap 'echo "部署失败，行号 $LINENO" >&2' ERR
die(){ echo "$*" >&2; exit 1; }
[[ $EUID == 0 ]] || die "请用 root 运行"
host=${1:-150.40.181.51}
src=$(cd "$(dirname "$0")" && pwd)
dest=/opt/saig-full
export LANG=C.UTF-8
umask 022

# 1. System packages (NEVER touch /etc/nginx or port 80!)
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq python3 python3-venv python3-pip ffmpeg fonts-noto-cjk fonts-wqy-zenhei fontconfig curl rsync ca-certificates util-linux libgl1 libglib2.0-0

# 2. Ensure 4 GiB swapfile for 2C2G stability
if ! awk '$1=="/swapfile" && $3>=3900000 {ok=1} END{exit !ok}' /proc/swaps; then
  if swapon --show=NAME | grep -qx /swapfile; then
    swapoff /swapfile || true
  fi
  rm -f /swapfile
  fallocate -l 4G /swapfile || dd if=/dev/zero of=/swapfile bs=1M count=4096 status=none
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
fi
grep -Eq '^[[:space:]]*/swapfile[[:space:]]' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
free -h

# 3. Install directory & Python venv
mkdir -p "$dest"
cd "$dest"
font=$(fc-match -f '%{file}' 'WenQuanYi Zen Hei:lang=zh-cn' || true)
if [[ -f "$font" ]]; then ln -sfn "$font" cjk.ttc; fi

export PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple PIP_NO_CACHE_DIR=1
if [[ ! -x .venv/bin/python ]]; then
  python3 -m venv .venv
fi
.venv/bin/python -m pip install -q --upgrade pip
.venv/bin/python -m pip install -q -r "$src/requirements-full.txt" || \
  .venv/bin/python -m pip install -q -i https://mirrors.aliyun.com/pypi/simple -r "$src/requirements-full.txt"

# 4. Stop existing service if running, then sync files (preserve existing .env if present)
if systemctl is-active --quiet saig-full; then systemctl stop saig-full; fi
if systemctl is-active --quiet saig-cloud; then systemctl stop saig-cloud; fi

rsync -a --exclude='.venv' --exclude='__pycache__' "$src/" "$dest/"
chmod +x "$dest/deploy_full_huawei.sh"

# 5. Write systemd unit (ports 8000-8034 ONLY; port 80 completely untouched!)
cat > /etc/systemd/system/saig-full.service <<UNIT
[Unit]
Description=SAIG Full Platform (Portal :8000 + T01-T06 :8001-:8034)
After=network.target

[Service]
Type=simple
WorkingDirectory=$dest
EnvironmentFile=-$dest/.env
Environment=EVENT_BASE_URL=http://$host:8024
ExecStart=$dest/.venv/bin/python $dest/saig_full_manager.py run
KillMode=mixed
TimeoutStopSec=25
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
UNIT

systemctl daemon-reload
systemctl enable --now saig-full.service

# 6. Wait for services to come online
echo "Waiting for 30 services to boot..."
sleep 22
.venv/bin/python "$dest/saig_full_manager.py" check || true
free -h
echo "PORT_80_CHECK:"
curl -sI --max-time 4 http://127.0.0.1:80/ | head -n 3 || true
echo "DEPLOY_SCRIPT_DONE"
