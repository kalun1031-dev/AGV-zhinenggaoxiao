import os

path = os.path.expanduser('~/agv_上位机/video_processor.py')
with open(path, 'r') as f:
    c = f.read()

orig = c

# Fix 1: Replace "continue" with proper handling when QR camera read fails
old1 = '''                ret_scan, FrameScan = cap_scan.read()
                if not ret_scan:
                    print("无法读取扫码摄像头数据")
                    continue'''

new1 = '''                ret_scan, FrameScan = cap_scan.read()
                if not ret_scan:
                    ret_scan = False
                    FrameScan = None'''

if old1 in c:
    c = c.replace(old1, new1)
    print('Fix 1: OK - removed continue from QR read fail')
else:
    print('Fix 1: FAIL - pattern not found')

# Fix 2: When same camera index used for QR, disable QR
old2 = '''        if self.QR_Camera_En:
            import sys
            backend = cv2.CAP_V4L2 if sys.platform == "linux" else cv2.CAP_ANY
            cap_scan = cv2.VideoCapture(self.qr_camera_index, backend)
            cap_scan.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap_scan.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

            if not cap_scan.isOpened():
                print("无法打开扫码用摄像头, 仅使用主摄像头")
                cap_scan.release()
                self.QR_Camera_En = False
            else:
                print("扫码用摄像头已启动")
                gMODEL.QRdata.set("准备出发")'''

new2 = '''        if self.QR_Camera_En:
            import sys
            backend = cv2.CAP_V4L2 if sys.platform == "linux" else cv2.CAP_ANY

            if self.qr_camera_index == self.camera_index:
                print("QR与主摄像头同索引, 禁用QR")
                self.QR_Camera_En = False
                cap_scan = None
            else:
                cap_scan = cv2.VideoCapture(self.qr_camera_index, backend)
                cap_scan.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                cap_scan.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

                if not cap_scan.isOpened():
                    print("无法打开扫码用摄像头, 仅使用主摄像头")
                    cap_scan.release()
                    self.QR_Camera_En = False
                else:
                    print("扫码用摄像头已启动")
                    gMODEL.QRdata.set("准备出发")'''

if old2 in c:
    c = c.replace(old2, new2)
    print('Fix 2: OK - auto-disable QR when same index')
else:
    print('Fix 2: FAIL - pattern not found')

if c != orig:
    with open(path, 'w') as f:
        f.write(c)
    import py_compile
    py_compile.compile(path, doraise=True)
    print('Syntax: OK')
else:
    print('No changes')
