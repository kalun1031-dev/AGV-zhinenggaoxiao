#!/bin/sh
echo 1a86 e5e3 > /sys/bus/usb-serial/drivers/ch341-uart/new_id 2>/dev/null
echo 1a86 809c > /sys/bus/usb-serial/drivers/ch341-uart/new_id 2>/dev/null
echo 0843 5740 > /sys/bus/usb/drivers/cdc_acm/new_id 2>/dev/null
echo 1a86 e5e3 > /sys/bus/usb/drivers/usb_ch343/new_id 2>/dev/null
echo 1a86 809c > /sys/bus/usb/drivers/usb_ch343/new_id 2>/dev/null
sleep 1
# Trigger udev
udevadm trigger 2>/dev/null
sleep 2
ls -la /dev/ttyUSB* /dev/ttyACM* /dev/ttyCH*
