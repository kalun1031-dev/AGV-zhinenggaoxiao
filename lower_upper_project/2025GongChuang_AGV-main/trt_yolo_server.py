#!/usr/bin/env python3.6
"""
TensorRT YOLO GPU 推理服务 v3 - TCP localhost 版
接收 float32 blob (4字节约定长度+数据), 返回 JSON 结果
"""
import sys, os, json, struct, time, socket, ctypes, ctypes.util
import numpy as np
import tensorrt as trt

# ====== CUDA Runtime API ======
_libcudart = ctypes.CDLL(ctypes.util.find_library("cudart"))
cudaSuccess = 0

_libcudart.cudaMalloc.restype = int
_libcudart.cudaMalloc.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_size_t]
_libcudart.cudaFree.restype = int
_libcudart.cudaFree.argtypes = [ctypes.c_void_p]
_libcudart.cudaMemcpy.restype = int
_libcudart.cudaMemcpy.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int]
cudaMemcpyHostToDevice = 1
cudaMemcpyDeviceToHost = 2
_libcudart.cudaMallocHost.restype = int
_libcudart.cudaMallocHost.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_size_t]
_libcudart.cudaFreeHost.restype = int
_libcudart.cudaFreeHost.argtypes = [ctypes.c_void_p]
_libcudart.cudaStreamCreate.restype = int
_libcudart.cudaStreamCreate.argtypes = [ctypes.POINTER(ctypes.c_void_p)]
_libcudart.cudaStreamSynchronize.restype = int
_libcudart.cudaStreamSynchronize.argtypes = [ctypes.c_void_p]

def ce(err, msg="CUDA"):
    if err != cudaSuccess:
        raise RuntimeError("{}: code={}".format(msg, err))

# ====== YOLO 后处理：Robocom v2 9 类 ======
CONF_THRESH = 0.25
IOU_THRESH = 0.45

ROBOCOM_CN = [
    "\u7535\u89c6\u673a",
    "\u82f9\u679c",
    "\u8863\u670d",
    "\u7259\u5237",
    "\u536b\u751f\u7eb8",
    "\u9999\u8549",
    "\u7a7a\u8c03",
    "\u6a58\u5b50",
    "\u51b0\u7bb1",
]
ROBOCOM_EN = ["tv", "apple", "clothes", "toothbrush", "tissue", "banana", "ac", "orange", "fridge"]
ROBOCOM_GROUP = [
    "\u5bb6\u7535",
    "\u6c34\u679c",
    "\u65e5\u7528\u54c1",
    "\u65e5\u7528\u54c1",
    "\u65e5\u7528\u54c1",
    "\u6c34\u679c",
    "\u5bb6\u7535",
    "\u6c34\u679c",
    "\u5bb6\u7535",
]

TRT_LOGGER = trt.Logger(trt.Logger.WARNING)


def nms(boxes, scores, thr):
    x1, y1, x2, y2 = boxes[:,0], boxes[:,1], boxes[:,2], boxes[:,3]
    a = (x2-x1)*(y2-y1)
    order = scores.argsort()[::-1]
    keep = []
    while order.size:
        i = order[0]; keep.append(i)
        xx1 = np.maximum(x1[i], x1[order[1:]])
        yy1 = np.maximum(y1[i], y1[order[1:]])
        xx2 = np.minimum(x2[i], x2[order[1:]])
        yy2 = np.minimum(y2[i], y2[order[1:]])
        w = np.maximum(0., xx2-xx1); h = np.maximum(0., yy2-yy1)
        inter = w*h; iou = inter/(a[i]+a[order[1:]]-inter)
        order = order[np.where(iou<=thr)[0]+1]
    return keep


def _extract_yolov5_rows(output):
    arr = np.squeeze(output)
    if arr.ndim != 2:
        raise RuntimeError("Unsupported TRT output shape: {}".format(tuple(output.shape)))

    # YOLOv5 export: [N, 5 + nc] where columns are cx,cy,w,h,obj,classes...
    if arr.shape[-1] == 14:
        rows = arr
        boxes = rows[:, :4]
        obj = rows[:, 4]
        class_scores = rows[:, 5:]
        return boxes, class_scores * obj[:, None]

    raise RuntimeError("TRT engine must be YOLOv5 Robocom v2 with 9 classes; output shape was {}".format(tuple(output.shape)))


def postprocess(output, img_w, img_h):
    boxes, scores = _extract_yolov5_rows(output)
    cls_ids = np.argmax(scores, 1)
    confs = np.max(scores, 1)
    mask = confs > CONF_THRESH
    boxes, confs, cls_ids = boxes[mask], confs[mask], cls_ids[mask]
    if not len(boxes): return "[]"

    b = np.copy(boxes)
    b[:,0] = (boxes[:,0]-boxes[:,2]/2)*img_w/640.
    b[:,1] = (boxes[:,1]-boxes[:,3]/2)*img_h/640.
    b[:,2] = (boxes[:,0]+boxes[:,2]/2)*img_w/640.
    b[:,3] = (boxes[:,1]+boxes[:,3]/2)*img_h/640.

    idx = nms(b, confs, IOU_THRESH)
    items = []
    for i in idx:
        cls = int(cls_ids[i])
        if cls < 0 or cls >= len(ROBOCOM_CN):
            continue
        bx = b[i]
        items.append({"i": cls,
                      "n": ROBOCOM_EN[cls],
                      "cn": ROBOCOM_CN[cls],
                      "g": ROBOCOM_GROUP[cls],
                      "c": round(float(confs[i]), 3),
                      "x": round(float((bx[0]+bx[2])/2), 1),
                      "y": round(float((bx[1]+bx[3])/2), 1),
                      "b": [round(float(x), 1) for x in bx]})
    return json.dumps(items, separators=(",",":"))


def recv_exact(sock, n):
    data = b""
    while len(data) < n:
        chunk = sock.recv(n - len(data))
        if not chunk: return None
        data += chunk
    return data


def main():
    ep = os.environ.get("TRT_ENGINE_PATH", "/home/kalun/agv_上位机/models/yolov5n_ruikang.engine")
    port = int(os.environ.get("TRT_PORT", "9999"))

    print("[TRT] Loading engine...", file=sys.stderr)
    runtime = trt.Runtime(TRT_LOGGER)
    with open(ep, "rb") as f:
        engine = runtime.deserialize_cuda_engine(f.read())
    ctx = engine.create_execution_context()

    bindings = []
    for i in range(engine.num_bindings):
        shape = engine.get_binding_shape(i)
        dtype = trt.nptype(engine.get_binding_dtype(i))
        size = int(trt.volume(shape)) * dtype().itemsize
        d = ctypes.c_void_p(); h = ctypes.c_void_p()
        ce(_libcudart.cudaMalloc(ctypes.byref(d), size))
        ce(_libcudart.cudaMallocHost(ctypes.byref(h), size))
        bindings.append({"d":d,"h":h,"size":size,"shape":shape,"input":engine.binding_is_input(i)})
        if engine.binding_is_input(i):
            ctx.set_binding_shape(i, shape)

    stream = ctypes.c_void_p()
    ce(_libcudart.cudaStreamCreate(ctypes.byref(stream)))

    ib, ob = bindings[0], bindings[1]
    out_arr = np.ctypeslib.as_array(
        ctypes.cast(ob["h"], ctypes.POINTER(ctypes.c_float)),
        shape=(int(trt.volume(ob["shape"])),))

    # TCP server
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("127.0.0.1", port))
    server.listen(1)
    print("[TRT TCP] Listening on 127.0.0.1:{}".format(port), file=sys.stderr)

    fc = 0; t0 = time.time()

    while True:
        conn, addr = server.accept()
        print("[TRT TCP] Client connected: {}".format(addr), file=sys.stderr)

        while True:
            # Read: 4B length + 4B img_w + 4B img_h + float32 blob
            header = recv_exact(conn, 12)
            if not header: break
            blob_len = struct.unpack(">I", header[:4])[0]
            img_w = struct.unpack(">I", header[4:8])[0]
            img_h = struct.unpack(">I", header[8:12])[0]
            blob_data = recv_exact(conn, blob_len)
            if not blob_data: break

            fc += 1

            # H2D
            ctypes.memmove(ib["h"], blob_data, ib["size"])
            ce(_libcudart.cudaMemcpy(ib["d"], ib["h"], ib["size"], cudaMemcpyHostToDevice))

            # Inference
            ctx.execute_async_v2(
                bindings=[b["d"].value for b in bindings],
                stream_handle=stream.value)

            # D2H
            ce(_libcudart.cudaMemcpy(ob["h"], ob["d"], ob["size"], cudaMemcpyDeviceToHost))
            ce(_libcudart.cudaStreamSynchronize(stream))

            # Postprocess
            result_str = postprocess(out_arr.reshape(ob["shape"]), img_w, img_h)
            if fc % 30 == 0 and result_str != "[]":
                try:
                    top = json.loads(result_str)[0]
                    print("[TRT DET] id={} en={} cn={} conf={}".format(
                        top.get("i"), top.get("n"), top.get("cn"), top.get("c")), file=sys.stderr)
                except Exception:
                    pass
            result_bytes = result_str.encode()

            # Send: 4B length + JSON
            conn.sendall(struct.pack(">I", len(result_bytes)) + result_bytes)

            if fc % 30 == 0:
                e = time.time() - t0
                print("[TRT TCP] {:.1f} FPS ({:.0f}ms) {} frames".format(
                    fc/e, 1000*e/fc, fc), file=sys.stderr)

        conn.close()
        print("[TRT TCP] Client disconnected", file=sys.stderr)


if __name__ == "__main__":
    main()
