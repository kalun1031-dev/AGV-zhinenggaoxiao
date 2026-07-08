"""Fix cv2 config.py to not override QT_QPA_PLATFORM_PLUGIN_PATH"""
path = "/home/kalun/miniforge3/envs/agv/lib/python3.10/site-packages/cv2/config.py"
with open(path, "r") as f:
    content = f.read()

old = '    os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = os.path.join(\n        os.path.dirname(os.path.abspath(__file__)), "qt", "plugins"\n    )'
new = '    # DISABLED: use PySide6 qt plugins\n    pass\n    # os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = os.path.join(\n    #     os.path.dirname(os.path.abspath(__file__)), "qt", "plugins"\n    # )'

if old in content:
    content = content.replace(old, new)
    with open(path, "w") as f:
        f.write(content)
    print("Fixed cv2 config.py: QT override disabled")
else:
    print("Pattern not found, checking current content...")
    lines = content.split("\n")
    for i, line in enumerate(lines):
        if "QT_QPA" in line or "PLATFORM_PLUGIN" in line:
            print("  Line {}: {}".format(i+1, line))
