with open("/home/kalun/agv_上位机/video_processor.py", "r") as f:
    lines = f.readlines()

new_lines = []
skip_dup = False
for i, line in enumerate(lines):
    if skip_dup:
        # Skip duplicate docstring and duplicate global after ultralytics fallback marker
        if '"""YOLO' in line and '优先' not in line:
            continue
        if line.strip().startswith('global _YOLO_AVAILABLE, _yolo_model') and '_ONNX_AVAILABLE' not in line:
            continue
        skip_dup = False
    if '# 原 ultralytics 路径' in line:
        new_lines.append(line)
        skip_dup = True
        continue
    new_lines.append(line)

with open("/home/kalun/agv_上位机/video_processor.py", "w") as f:
    f.writelines(new_lines)

print("Fixed!")
