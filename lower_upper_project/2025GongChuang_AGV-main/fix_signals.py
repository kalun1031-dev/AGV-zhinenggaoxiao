"""Add missing signals to TaskPage"""
path = "/home/kalun/agv_上位机/HMI/competition_pages.py"
with open(path, "r") as f:
    lines = f.readlines()

new_lines = []
for line in lines:
    new_lines.append(line)
    if "class TaskPage(QWidget):" in line:
        new_lines.append("    signal_go = Signal()\n")
        new_lines.append("    signal_stop = Signal()\n")
        new_lines.append("    signal_return_f = Signal()\n")

with open(path, "w") as f:
    f.writelines(new_lines)
print("Fixed: added signals to TaskPage")
