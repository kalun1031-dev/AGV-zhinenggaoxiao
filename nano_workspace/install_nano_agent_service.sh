#!/usr/bin/env bash
set -e
APP_DIR="$(cd "$(dirname "$0")" && pwd)"
SERVICE=/etc/systemd/system/agv-nano-agent.service

sudo tee "$SERVICE" >/dev/null <<EOF
[Unit]
Description=AGV Nano WiFi HTTP Agent
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=$APP_DIR
ExecStart=$APP_DIR/start_nano_agent.sh
Restart=always
RestartSec=2
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable agv-nano-agent.service
sudo systemctl restart agv-nano-agent.service
sudo systemctl status agv-nano-agent.service --no-pager
