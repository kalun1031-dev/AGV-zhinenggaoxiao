"""Fix update_step background color issue"""
path = "/home/kalun/agv_上位机/HMI/competition_pages.py"
with open(path, "r") as f:
    content = f.read()

old = '        btn.setStyleSheet(\n            "QPushButton{background:{};color:{};text-align:left;padding:6px 10px;"\n            "border:1px solid {};border-radius:4px;}}".format(bg, fg, fg))'

new = '        btn.setStyleSheet(\n            "QPushButton{{background:{};color:{};text-align:left;padding:6px 10px;"\n            "border:1px solid {};border-radius:4px;}}".format(bg, fg, fg))'

# Only fix if the old pattern is found
content = content.replace(old, new)

with open(path, "w") as f:
    f.write(content)
print("Fixed update_step KeyError")
