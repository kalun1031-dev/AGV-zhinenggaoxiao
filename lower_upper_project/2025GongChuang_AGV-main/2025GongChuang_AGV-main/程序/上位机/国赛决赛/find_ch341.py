import os, subprocess

print("=== 所有深度CH341芯片搜索 ===")
result = subprocess.run(
    ["find", "/sys/bus/usb/devices", "-name", "idProduct", "-maxdepth", "6"],
    capture_output=True, text=True, timeout=10
)
for line in result.stdout.strip().split("\n"):
    if not line.strip():
        continue
    pid = open(line.strip()).read().strip()
    base = os.path.dirname(line.strip())
    vid_path = os.path.join(base, "idVendor")
    if not os.path.exists(vid_path):
        continue
    vid = open(vid_path).read().strip()
    if vid == "1a86" and pid == "7523":
        drv = os.path.basename(os.readlink(base + "/driver")) if os.path.islink(base + "/driver") else "none"
        name = os.path.basename(base)
        prd = open(os.path.join(base, "product")).read().strip() if os.path.exists(os.path.join(base, "product")) else "?"
        has_tty = len([x for x in os.listdir(base) if "tty" in x]) if os.path.isdir(base) else 0
        print("{} drv={} tty_count={} [{}]".format(name, drv, has_tty, prd))
