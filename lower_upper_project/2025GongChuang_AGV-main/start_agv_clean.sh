#!/bin/bash
xhost + 2>/dev/null; xset s off; xset -dpms; xset s noblank
chmod 666 /dev/ttyUSB0 /dev/ttyCH343USB? 2>/dev/null
export LD_LIBRARY_PATH=/usr/lib/aarch64-linux-gnu/tegra:/usr/lib/aarch64-linux-gnu:$LD_LIBRARY_PATH
export DISPLAY=:0
export QT_QPA_PLATFORM_PLUGIN_PATH=/home/kalun/miniforge3/envs/agv/lib/qt6/plugins
export QT_QPA_PLATFORM=xcb
export PYTHONPATH=/home/kalun/agv_上位机
cd /home/kalun/agv_上位机
export QT_QPA_PLATFORM_PLUGIN_PATH=/home/kalun/miniforge3/envs/agv/lib/qt6/plugins
exec /home/kalun/miniforge3/envs/agv/bin/python /home/kalun/agv_上位机/main.py
