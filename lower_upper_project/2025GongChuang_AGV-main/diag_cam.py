"""Diagnose camera / display issue on AGV"""
import cv2, numpy as np, sys, os, time

sys.path.insert(0, "/home/kalun/agv_上位机")

# --- 1. Camera hardware ---
print("=== 1. Camera raw ===")
cap = cv2.VideoCapture(0, cv2.CAP_V4L2)
if cap.isOpened():
    ret, frame = cap.read()
    if ret:
        print("Camera: {}x{} mean={:.0f}".format(frame.shape[1], frame.shape[0], np.mean(frame)))
    else:
        print("Read FAILED")
    cap.release()
else:
    print("Cannot open camera 0")

# --- 2. Test the full display chain ---
print("=== 2. QImage conversion ===")
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage

app = QApplication(sys.argv)

test_frame = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
f = cv2.cvtColor(test_frame, cv2.COLOR_BGR2RGB)
qimg = QImage(f.data, f.shape[1], f.shape[0], f.strides[0], QImage.Format_RGB888)
print("QImage: {}x{} null={}".format(qimg.width(), qimg.height(), qimg.isNull()))

# --- 3. VisionPage test ---
print("=== 3. VisionPage ===")
from HMI.competition_pages import VisionPage
vp = VisionPage()
vp.resize(800, 600)
print("cam_label size:", vp.cam_label.width(), "x", vp.cam_label.height())
vp.set_camera_frame(qimg)
print("cam_label pixmap:", vp.cam_label.pixmap() is not None)

# --- 4. Check presenter frame flow ---
print("=== 4. Presenter frame flow ===")
import presenter as pr
# Check if check_video_frames timer is running
print("Presenter module loaded")

# --- 5. Check video_processor frame flow ---
print("=== 5. VideoProcessor camera ===")
import video_processor as vp
print("VideoProcessor module loaded")

print("=== Diagnostic complete ===")
app.quit()
