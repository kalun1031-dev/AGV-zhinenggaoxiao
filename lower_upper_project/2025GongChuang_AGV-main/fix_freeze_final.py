"""Fix freeze: replace .format() with string concat to avoid CSS {} conflict"""
import os

path = "/home/kalun/agv_上位机/HMI/competition_pages.py"
with open(path, "r") as f:
    content = f.read()

# Find and replace the problematic .format() call in update_step
old = '        ss = "QPushButton{{background:{};color:{};text-align:left;padding:6px 10px;border:1px solid {};border-radius:4px;}}".format(bg, fg, fg)'
new = '        ss = "QPushButton{background:" + bg + ";color:" + fg + ";text-align:left;padding:6px 10px;border:1px solid " + fg + ";border-radius:4px;}"'

content = content.replace(old, new)

with open(path, "w") as f:
    f.write(content)

# Clear pycache
for root, dirs, files in os.walk("/home/kalun/agv_上位机"):
    for d in dirs:
        if d == "__pycache__":
            cache_path = os.path.join(root, d)
            for f in os.listdir(cache_path):
                os.remove(os.path.join(cache_path, f))
            os.rmdir(cache_path)
print("Fixed + cache cleared")
