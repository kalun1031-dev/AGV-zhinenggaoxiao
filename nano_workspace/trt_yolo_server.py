#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TensorRT YOLOv5 TCP server used by new_vision.TRTClient.

Protocol:
  client -> server: uint32 blob_len, uint32 original_w, uint32 original_h, blob bytes
  server -> client: uint32 json_len, json bytes
"""

import argparse
import json
import os
import socket
import struct
import time

import numpy as np
import tensorrt as trt

try:
    import pycuda.autoinit  # noqa: F401
    import pycuda.driver as cuda
except Exception as exc:
    raise SystemExit("pycuda is required on Jetson Nano: {}".format(exc))


BASE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_ENGINE = os.path.join(BASE, "models", "robocom_v2_best.engine")
DEFAULT_NAMES = os.path.join(BASE, "models", "coco.names")
INPUT_SIZE = 640

CN_NAMES = {
    "person": "人", "backpack": "背包", "handbag": "手提包", "suitcase": "行李箱",
    "bottle": "瓶子", "wine glass": "酒杯", "cup": "杯子", "fork": "叉子",
    "knife": "刀", "spoon": "勺子", "bowl": "碗", "banana": "香蕉",
    "apple": "苹果", "sandwich": "三明治", "orange": "橙子", "broccoli": "西兰花",
    "carrot": "胡萝卜", "hot dog": "热狗", "pizza": "披萨", "donut": "甜甜圈",
    "cake": "蛋糕", "chair": "椅子", "couch": "沙发", "potted plant": "盆栽",
    "bed": "床", "dining table": "餐桌", "toilet": "马桶", "tv": "电视",
    "laptop": "笔记本电脑", "mouse": "鼠标", "remote": "遥控器", "keyboard": "键盘",
    "cell phone": "手机", "microwave": "微波炉", "oven": "烤箱", "toaster": "烤面包机",
    "sink": "水槽", "refrigerator": "冰箱", "book": "书", "clock": "时钟",
    "vase": "花瓶", "scissors": "剪刀", "teddy bear": "玩偶", "hair drier": "吹风机",
    "toothbrush": "牙刷",
}

APPLIANCES = set(["tv", "laptop", "mouse", "remote", "keyboard", "cell phone", "microwave", "oven", "toaster", "refrigerator"])
FRUIT_FOOD = set(["banana", "apple", "orange", "broccoli", "carrot", "sandwich", "hot dog", "pizza", "donut", "cake"])


def load_names(path):
    with open(path, "r", encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]


def read_exact(sock, size):
    data = b""
    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            return None
        data += chunk
    return data


def nms(boxes, scores, iou_thres):
    if len(boxes) == 0:
        return []
    x1, y1, x2, y2 = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
    areas = np.maximum(0, x2 - x1) * np.maximum(0, y2 - y1)
    order = scores.argsort()[::-1]
    keep = []
    while order.size > 0:
        i = order[0]
        keep.append(int(i))
        if order.size == 1:
            break
        xx1 = np.maximum(x1[i], x1[order[1:]])
        yy1 = np.maximum(y1[i], y1[order[1:]])
        xx2 = np.minimum(x2[i], x2[order[1:]])
        yy2 = np.minimum(y2[i], y2[order[1:]])
        w = np.maximum(0.0, xx2 - xx1)
        h = np.maximum(0.0, yy2 - yy1)
        inter = w * h
        iou = inter / (areas[i] + areas[order[1:]] - inter + 1e-6)
        order = order[1:][iou <= iou_thres]
    return keep


def group_for(name):
    if name in APPLIANCES:
        return "家电"
    if name in FRUIT_FOOD:
        return "水果"
    return "日用品"


class TRTInfer(object):
    def __init__(self, engine_path, names_path, conf_thres, iou_thres, max_det):
        self.names = load_names(names_path)
        self.conf_thres = conf_thres
        self.iou_thres = iou_thres
        self.max_det = max_det
        self.logger = trt.Logger(trt.Logger.WARNING)
        with open(engine_path, "rb") as f, trt.Runtime(self.logger) as runtime:
            self.engine = runtime.deserialize_cuda_engine(f.read())
        if self.engine is None:
            raise RuntimeError("failed to load TensorRT engine: {}".format(engine_path))
        self.context = self.engine.create_execution_context()
        self._allocate()

    def _binding_count(self):
        return self.engine.num_bindings

    def _binding_name(self, idx):
        return self.engine.get_binding_name(idx)

    def _binding_shape(self, idx):
        shape = tuple(self.engine.get_binding_shape(idx))
        if -1 in shape:
            shape = tuple(self.context.get_binding_shape(idx))
        return shape

    def _allocate(self):
        self.bindings = [None] * self._binding_count()
        self.host_inputs = {}
        self.host_outputs = {}
        self.device_inputs = {}
        self.device_outputs = {}
        self.stream = cuda.Stream()
        for idx in range(self._binding_count()):
            shape = self._binding_shape(idx)
            dtype = trt.nptype(self.engine.get_binding_dtype(idx))
            size = int(np.prod(shape))
            host = cuda.pagelocked_empty(size, dtype)
            device = cuda.mem_alloc(host.nbytes)
            self.bindings[idx] = int(device)
            if self.engine.binding_is_input(idx):
                self.input_idx = idx
                self.input_shape = shape
                self.host_inputs[idx] = host
                self.device_inputs[idx] = device
            else:
                self.output_idx = idx
                self.output_shape = shape
                self.host_outputs[idx] = host
                self.device_outputs[idx] = device
        print("TRT engine ready input={} output={}".format(self.input_shape, self.output_shape))

    def infer(self, blob, orig_w, orig_h):
        arr = np.frombuffer(blob, dtype=np.float32)
        expected = int(np.prod(self.input_shape))
        if arr.size != expected:
            raise ValueError("bad input blob size: got {}, expected {}".format(arr.size, expected))

        np.copyto(self.host_inputs[self.input_idx], arr.ravel())
        cuda.memcpy_htod_async(self.device_inputs[self.input_idx], self.host_inputs[self.input_idx], self.stream)
        self.context.execute_async_v2(bindings=self.bindings, stream_handle=self.stream.handle)
        cuda.memcpy_dtoh_async(self.host_outputs[self.output_idx], self.device_outputs[self.output_idx], self.stream)
        self.stream.synchronize()
        output = np.array(self.host_outputs[self.output_idx], copy=True).reshape(self.output_shape)
        return self.decode(output, orig_w, orig_h)

    def decode(self, output, orig_w, orig_h):
        pred = output.reshape(-1, output.shape[-1])
        obj = pred[:, 4]
        cls_probs = pred[:, 5:]
        cls_ids = np.argmax(cls_probs, axis=1)
        cls_scores = cls_probs[np.arange(cls_probs.shape[0]), cls_ids]
        scores = obj * cls_scores
        mask = scores >= self.conf_thres
        if not np.any(mask):
            return []

        pred = pred[mask]
        scores = scores[mask]
        cls_ids = cls_ids[mask]
        xywh = pred[:, :4]
        boxes = np.empty((xywh.shape[0], 4), dtype=np.float32)
        boxes[:, 0] = xywh[:, 0] - xywh[:, 2] / 2
        boxes[:, 1] = xywh[:, 1] - xywh[:, 3] / 2
        boxes[:, 2] = xywh[:, 0] + xywh[:, 2] / 2
        boxes[:, 3] = xywh[:, 1] + xywh[:, 3] / 2

        keep_all = []
        for cid in np.unique(cls_ids):
            idxs = np.where(cls_ids == cid)[0]
            keep = nms(boxes[idxs], scores[idxs], self.iou_thres)
            keep_all.extend(idxs[k] for k in keep)
        keep_all = sorted(keep_all, key=lambda i: float(scores[i]), reverse=True)[: self.max_det]

        scale = float(INPUT_SIZE) / float(max(orig_h, orig_w))
        nw, nh = int(orig_w * scale), int(orig_h * scale)
        dw, dh = (INPUT_SIZE - nw) // 2, (INPUT_SIZE - nh) // 2
        results = []
        for i in keep_all:
            cid = int(cls_ids[i])
            name = self.names[cid] if 0 <= cid < len(self.names) else str(cid)
            box = boxes[i].copy()
            box[[0, 2]] = (box[[0, 2]] - dw) / scale
            box[[1, 3]] = (box[[1, 3]] - dh) / scale
            box[[0, 2]] = np.clip(box[[0, 2]], 0, orig_w)
            box[[1, 3]] = np.clip(box[[1, 3]], 0, orig_h)
            x1, y1, x2, y2 = [float(v) for v in box]
            results.append({
                "i": cid,
                "n": name,
                "cn": CN_NAMES.get(name, name),
                "g": group_for(name),
                "c": float(scores[i]),
                "b": [int(round(x1)), int(round(y1)), int(round(x2)), int(round(y2))],
                "x": int(round((x1 + x2) / 2)),
                "y": int(round((y1 + y2) / 2)),
            })
        return results


def serve_client(conn, addr, infer):
    print("client connected", addr)
    try:
        while True:
            header = read_exact(conn, 12)
            if header is None:
                break
            blob_len, orig_w, orig_h = struct.unpack(">III", header)
            blob = read_exact(conn, blob_len)
            if blob is None:
                break
            try:
                dets = infer.infer(blob, orig_w, orig_h)
            except Exception as exc:
                print("inference error:", exc)
                dets = []
            payload = json.dumps(dets, ensure_ascii=False).encode("utf-8")
            conn.sendall(struct.pack(">I", len(payload)) + payload)
    finally:
        try:
            conn.close()
        except Exception:
            pass
        print("client closed", addr)


def main():
    parser = argparse.ArgumentParser(description="YOLOv5 TensorRT TCP server")
    parser.add_argument("--host", default=os.environ.get("YOLO_TRT_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("YOLO_TRT_PORT", "9999")))
    parser.add_argument("--engine", default=os.environ.get("ENGINE_PATH", DEFAULT_ENGINE))
    parser.add_argument("--names", default=os.environ.get("NAMES_PATH", DEFAULT_NAMES))
    parser.add_argument("--conf", type=float, default=float(os.environ.get("YOLO_CONF", "0.25")))
    parser.add_argument("--iou", type=float, default=float(os.environ.get("YOLO_IOU", "0.45")))
    parser.add_argument("--max-det", type=int, default=int(os.environ.get("YOLO_MAX_DET", "20")))
    args = parser.parse_args()

    infer = TRTInfer(args.engine, args.names, args.conf, args.iou, args.max_det)
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((args.host, args.port))
    sock.listen(4)
    print("YOLO TRT server listening on {}:{} engine={}".format(args.host, args.port, args.engine))
    while True:
        conn, addr = sock.accept()
        serve_client(conn, addr, infer)


if __name__ == "__main__":
    main()
