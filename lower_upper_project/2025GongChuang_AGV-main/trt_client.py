"""TCP TensorRT YOLO 客户端 - Python 3.10"""
import socket, struct, json, time, numpy as np, cv2, os, atexit, sys

INPUT_SIZE = 1 * 3 * 640 * 640 * 4
PORT = 9999


class TRTYOLOTCP:
    def __init__(self, host="127.0.0.1", port=PORT):
        self.host = host
        self.port = port
        self._sock = None
        self._available = False
        self.connect()
        atexit.register(self.disconnect)

    def connect(self):
        try:
            self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self._sock.settimeout(10)
            self._sock.connect((self.host, self.port))
            self._sock.settimeout(5)
            self._available = True
        except Exception as e:
            self._available = False

    def disconnect(self):
        if self._sock:
            try:
                self._sock.close()
            except Exception:
                pass
            self._sock = None
        self._available = False

    @property
    def available(self):
        return self._available and self._sock is not None

    def preprocess(self, frame):
        img_h, img_w = frame.shape[:2]
        r = 640.0 / max(img_h, img_w)
        new_w, new_h = int(img_w * r), int(img_h * r)
        resized = cv2.resize(frame, (new_w, new_h))
        dw, dh = (640 - new_w) // 2, (640 - new_h) // 2
        padded = np.full((640, 640, 3), 114, dtype=np.uint8)
        if dh >= 0 and dw >= 0:
            padded[dh:dh + new_h, dw:dw + new_w] = resized
        blob = padded.astype(np.float32)
        blob = blob[:, :, ::-1] / 255.0
        blob = np.transpose(blob, (2, 0, 1))
        blob = np.expand_dims(blob, axis=0)
        return np.ascontiguousarray(blob, dtype=np.float32), img_w, img_h

    def _send_exact(self, data):
        if not self._sock:
            return False
        try:
            self._sock.sendall(data)
            return True
        except Exception:
            self._available = False
            return False

    def _recv_exact(self, n):
        if not self._sock:
            return None
        try:
            data = b""
            while len(data) < n:
                chunk = self._sock.recv(n - len(data))
                if not chunk:
                    return None
                data += chunk
            return data
        except Exception:
            self._available = False
            return None

    def detect(self, frame):
        if not self.available:
            return []

        blob, img_w, img_h = self.preprocess(frame)
        blob_data = blob.tobytes()

        header = struct.pack(">III", len(blob_data), img_w, img_h)
        if not self._send_exact(header + blob_data):
            return []

        raw = self._recv_exact(4)
        if not raw:
            return []
        data_len = struct.unpack(">I", raw)[0]
        data = self._recv_exact(data_len)
        if not data:
            return []

        try:
            return json.loads(data.decode("utf-8"))
        except Exception:
            return []

    def yolo_detect(self, frame):
        dets = self.detect(frame)
        if not dets:
            return None
        best = max(dets, key=lambda d: d.get("c", 0))
        bbox = best.get("b", [0, 0, 0, 0])
        return (best.get("i", 0), best.get("c", 0),
                best.get("x", 0), best.get("y", 0), bbox)


_trt_client = None


def get_trt_client(host="127.0.0.1", port=PORT):
    global _trt_client
    if _trt_client is None:
        _trt_client = TRTYOLOTCP(host, port)
    return _trt_client
