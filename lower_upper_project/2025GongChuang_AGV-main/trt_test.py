import cv2, time, sys, os
sys.path.insert(0, os.path.expanduser("~/agv_上位机"))
from trt_client import get_trt_client

cap = cv2.VideoCapture(0, cv2.CAP_V4L2)
time.sleep(0.5)
ret, frame = cap.read()
cap.release()

if not ret:
    print("CAM FAIL")
else:
    print("Frame:", frame.shape)
    trt = get_trt_client()
    print("TRT:", trt.available)
    if trt.available:
        dets = trt.detect(frame)
        n = len(dets) if dets else 0
        print("Dets:", n)
        if dets:
            for d in dets[:3]:
                iid = d.get("i")
                conf = d.get("c")
                print("  id=%s conf=%.2f" % (iid, conf))
