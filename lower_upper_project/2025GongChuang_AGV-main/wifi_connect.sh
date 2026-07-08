#!/bin/bash
# WiFi connection script for Jetson

if [ -z "${AGV_SUDO_PASSWORD:-}" ]; then
    echo "Set AGV_SUDO_PASSWORD before running this script."
    exit 1
fi

if [ -z "${AGV_WIFI_SSID:-}" ] || [ -z "${AGV_WIFI_PASSWORD:-}" ]; then
    echo "Set AGV_WIFI_SSID and AGV_WIFI_PASSWORD before running this script."
    exit 1
fi

echo "$AGV_SUDO_PASSWORD" | sudo -S ip link set wlan0 up 2>/dev/null
sleep 1

# Scan for networks
echo "Scanning WiFi..."
echo "$AGV_SUDO_PASSWORD" | sudo -S iwlist wlan0 scan 2>/dev/null | grep 'ESSID' | head -10

echo ""
echo "Attempting connection to ${AGV_WIFI_SSID}..."

# Create NM connection
echo "$AGV_SUDO_PASSWORD" | sudo -S bash -c "cat > /etc/NetworkManager/system-connections/agv-wifi.nmconnection" << NMEOF
[connection]
id=agv-wifi
type=wifi
interface-name=wlan0
autoconnect=true
permissions=

[wifi]
mode=infrastructure
ssid=${AGV_WIFI_SSID}

[wifi-security]
key-mgmt=wpa-psk
psk=${AGV_WIFI_PASSWORD}

[ipv4]
method=auto

[ipv6]
method=auto
NMEOF

echo "$AGV_SUDO_PASSWORD" | sudo -S chmod 600 /etc/NetworkManager/system-connections/agv-wifi.nmconnection
echo "$AGV_SUDO_PASSWORD" | sudo -S nmcli con reload
sleep 2

# Try nmcli first
echo "$AGV_SUDO_PASSWORD" | sudo -S nmcli con up agv-wifi 2>&1
sleep 6

ip addr show wlan0 | grep inet && echo "WiFi CONNECTED!" || echo "WiFi failed, trying wpa_supplicant..."
