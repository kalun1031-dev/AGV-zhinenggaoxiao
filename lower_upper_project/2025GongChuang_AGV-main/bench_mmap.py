"""Benchmark GPU TRT mmap推理"""
import cv2, numpy as np, time, sys, os, mmap, struct, json

INPUT_SIZE = 1 * 3 * 640 * 640 * 4

fd_in = os.open('/dev/shm/trt_yolo_input', os.O_RDWR)
fd_out = os.open('/dev/shm/trt_yolo_output', os.O_RDWR)
mm_in = mmap.mmap(fd_in, INPUT_SIZE, mmap.MAP_SHARED)
mm_out = mmap.mmap(fd_out, 65536, mmap.MAP_SHARED)

# Get frame
cap = cv2.VideoCapture(1, cv2.CAP_V4L2)
ret, frame = cap.read()
cap.release()
if not ret:
    frame = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
    print("No camera, using random")
else:
    print("Camera frame:", frame.shape)

img_h, img_w = frame.shape[:2]

# Preprocess
r = 640.0 / max(img_h, img_w)
new_w, new_h = int(img_w * r), int(img_h * r)
resized = cv2.resize(frame, (new_w, new_h))
dw, dh = (640 - new_w) // 2, (640 - new_h) // 2
padded = np.full((640, 640, 3), 114, dtype=np.uint8)
padded[dh:dh+new_h, dw:dw+new_w] = resized
blob = padded.astype(np.float32)
blob = blob[:, :, ::-1] / 255.0
blob = np.transpose(blob, (2, 0, 1))
blob = np.expand_dims(blob, axis=0)
blob = np.ascontiguousarray(blob, dtype=np.float32)
blob_bytes = blob.tobytes()

fid = 1
# Warmup x3
for _ in range(3):
    mm_in.seek(0); mm_in.write(blob_bytes)
    mm_in.seek(INPUT_SIZE - 16)
    mm_in.write(struct.pack('>III', fid, img_w, img_h) + b'\x00'*4)
    for _ in range(10000):
        mm_out.seek(65536 - 8)
        if struct.unpack('>I', mm_out.read(4))[0] == fid: break
        time.sleep(0.0005)
    fid += 1

# Benchmark
times = []
for _ in range(30):
    t0 = time.time()
    mm_in.seek(0); mm_in.write(blob_bytes)
    mm_in.seek(INPUT_SIZE - 16)
    mm_in.write(struct.pack('>III', fid, img_w, img_h) + b'\x00'*4)
    for _ in range(10000):
        mm_out.seek(65536 - 8)
        if struct.unpack('>I', mm_out.read(4))[0] == fid: break
        time.sleep(0.0005)
    mm_out.seek(0)
    rdata = mm_out.read(65536)
    result = json.loads(rdata.split(b'\x00')[0])
    times.append((time.time()-t0)*1000)
    fid += 1

avg = sum(times)/len(times)
dets = len(result) if isinstance(result, list) else 0
fps = 1000/avg
print("GPU TRT mmap: avg={:.0f}ms min={:.0f}ms max={:.0f}ms => {:.1f} FPS ({} detections)".format(
    avg, min(times), max(times), fps, dets))
if dets > 0 and isinstance(result, list):
    for d in result[:3]:
        print("  {} conf={:.2f}".format(d.get("n","?"), d.get("c",0)))

mm_in.close(); mm_out.close()
os.close(fd_in); os.close(fd_out)
