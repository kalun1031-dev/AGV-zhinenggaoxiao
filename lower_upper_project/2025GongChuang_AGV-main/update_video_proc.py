"""Update video_processor.py to integrate TRT GPU acceleration"""
import re

path = "/home/kalun/agv_上位机/video_processor.py"
with open(path, "r") as f:
    content = f.read()

# Step 1: Add TRT support imports after _ONNX_AVAILABLE
old = "_ONNX_AVAILABLE = False"
new_import = """_ONNX_AVAILABLE = False

# TensorRT GPU 加速支持
_TRT_AVAILABLE = False
_trt_client = None

def _load_trt_yolo():
    global _TRT_AVAILABLE, _trt_client
    if not hasattr(_load_trt_yolo, "_warned"):
        _load_trt_yolo._warned = False
    try:
        from trt_client import get_trt_client
        _trt_client = get_trt_client()
        if _trt_client.available:
            _TRT_AVAILABLE = True
            print("[Vision] TensorRT GPU YOLO 已启用")
            return True
    except Exception as e:
        if not _load_trt_yolo._warned:
            print("[Vision] TensorRT 不可用: {}".format(e))
            _load_trt_yolo._warned = True
    return False"""

content = content.replace(old, new_import, 1)

# Step 2: Update yolo_detect to try TRT first
old_func_head = '    def yolo_detect(self, frame):\n        """YOLO'
new_func = '''    def yolo_detect(self, frame):
        """YOLO: TRT GPU > ONNX CPU > ultralytics"""
        global _YOLO_AVAILABLE, _yolo_model, _ONNX_AVAILABLE, _TRT_AVAILABLE, _trt_client

        # 1. 优先 TensorRT GPU
        if not _TRT_AVAILABLE:
            _load_trt_yolo()
        if _TRT_AVAILABLE:
            result = _trt_client.yolo_detect(frame)
            if result is not None:
                return result
            return None

        # 2. 回退 ONNX (cv_dnn_yolo)'''

# Find the exact function start
lines = content.split('\n')
new_lines = []
i = 0
while i < len(lines):
    line = lines[i]
    if '    def yolo_detect(self, frame):' in line and 'YOLO' in lines[i+1]:  # function signature
        # Replace with our new version
        new_lines.append('    def yolo_detect(self, frame):')
        new_lines.append('        """YOLO: TRT GPU > ONNX CPU > ultralytics"""')
        new_lines.append('        global _YOLO_AVAILABLE, _yolo_model, _ONNX_AVAILABLE, _TRT_AVAILABLE, _trt_client')
        new_lines.append('')
        new_lines.append('        # 1. TensorRT GPU')
        new_lines.append('        if not _TRT_AVAILABLE:')
        new_lines.append('            _load_trt_yolo()')
        new_lines.append('        if _TRT_AVAILABLE:')
        new_lines.append('            result = _trt_client.yolo_detect(frame)')
        new_lines.append('            if result is not None:')
        new_lines.append('                return result')
        new_lines.append('            return None')
        new_lines.append('')
        new_lines.append('        # 2. ONNX (cv_dnn_yolo)')
        # Skip old function header lines
        i += 1  # skip the """ line
        while i < len(lines):
            if 'if not _YOLO_AVAILABLE and not _ONNX_AVAILABLE:' in lines[i]:
                break
            i += 1
        continue
    new_lines.append(line)
    i += 1

content = '\n'.join(new_lines)

with open(path, "w") as f:
    f.write(content)

print("Updated successfully!")
print("Checking _TRT_AVAILABLE:", "_TRT_AVAILABLE" in content)
print("Checking _load_trt_yolo:", "_load_trt_yolo" in content)
