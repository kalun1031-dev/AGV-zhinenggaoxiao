import os, glob, cv2

os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = "/home/kalun/miniforge3/envs/agv/lib/qt6/plugins"
import cv2

print("AFTER CV2 IMPORT:")
print("  QT_QPA_PLATFORM_PLUGIN_PATH:", os.environ.get("QT_QPA_PLATFORM_PLUGIN_PATH"))

for f in sorted(glob.glob(os.path.join(os.path.dirname(cv2.__file__), "config*.py"))):
    with open(f) as fh:
        for i, line in enumerate(fh.readlines()):
            if "QT_QPA" in line and "os.environ" in line and "#" not in line:
                print(f"  ACTIVE OVERRIDE: {os.path.basename(f)}:{i+1}: {line.rstrip()}")
            elif "QT_QPA" in line:
                print(f"  found: {os.path.basename(f)}:{i+1}: {line.rstrip()}")
