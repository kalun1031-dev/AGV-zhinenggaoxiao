"""Update video_processor.py with detection data flow for Qt GUI"""
path = "/home/kalun/agv_上位机/video_processor.py"

with open(path, "r") as f:
    content = f.read()

# 1. Add detections field to __init__
content = content.replace(
    "self._last_frame = None",
    "self._last_frame = None\n        self._last_detections = None  # YOLO检测结果用于Qt显示"
)

# 2. Store detections in process_competition_frame
content = content.replace(
    "if gMODEL.detect_mode in (\"yolo\", \"auto\"):\n            result = self.yolo_detect(frame)\n            if result is not None:\n                item_id, conf, cx, cy, bbox = result\n                gMODEL.detected_item_id.set(item_id)\n                gMODEL.detected_confidence.set(conf)",
    "if gMODEL.detect_mode in (\"yolo\", \"auto\"):\n            result = self.yolo_detect(frame)\n            if result is not None:\n                item_id, conf, cx, cy, bbox = result\n                gMODEL.detected_item_id.set(item_id)\n                gMODEL.detected_confidence.set(conf)"
)

# 3. Update put_frame_to_queue to include detections
old_q = '    def put_frame_to_queue(self, frame, mask, qr_frame=None):\n        """将处理后的帧放入队列"""\n        frame_data = {\n            "frame": frame,\n            "mask": mask,\n            "qr_frame": qr_frame,\n            "relative_x": self.relative_x,\n            "relative_y": self.relative_y,\n        }'
new_q = '    def put_frame_to_queue(self, frame, mask, qr_frame=None):\n        """将处理后的帧放入队列"""\n        detections = getattr(self, "_last_detections", None)\n        frame_data = {\n            "frame": frame,\n            "mask": mask,\n            "qr_frame": qr_frame,\n            "relative_x": self.relative_x,\n            "relative_y": self.relative_y,\n            "detections": detections,\n        }'
content = content.replace(old_q, new_q)

# 4. Pass detections to put_frame_to_show
content = content.replace(
    "self.put_frame_to_show(frame, mask)",
    "self.put_frame_to_show(frame, mask, getattr(self, \"_last_detections\", None))"
)

# 5. Update yolo_detect to store detection list
old_yd = """        # 1. TensorRT GPU
        if not _TRT_AVAILABLE:
            _load_trt_yolo()
        if _TRT_AVAILABLE:
            result = _trt_client.yolo_detect(frame)
            if result is not None:
                return result
            return None

        # 2. ONNX (cv_dnn_yolo)"""

new_yd = """        # 1. TensorRT GPU
        if not _TRT_AVAILABLE:
            _load_trt_yolo()
        if _TRT_AVAILABLE:
            self._last_detections = _trt_client.detect(frame)
            result = _trt_client.yolo_detect(frame)
            if result is not None:
                return result
            return None

        # 2. ONNX (cv_dnn_yolo)"""

content = content.replace(old_yd, new_yd)

with open(path, "w") as f:
    f.write(content)
print("Updated video_processor.py OK")
