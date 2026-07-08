"""ArUco 测试 — DICT_5X5_250 比赛专用"""
import cv2, time, os

cap = cv2.VideoCapture(0, cv2.CAP_V4L2)
if not cap.isOpened():
    cap = cv2.VideoCapture("/dev/video0", cv2.CAP_V4L2)
print("Camera:", cap.isOpened())
print("OpenCV:", cv2.__version__)
print("Dictionary: DICT_5X5_250 (比赛确认)")

aruco_dict = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_5X5_250)
params = cv2.aruco.DetectorParameters()
params.adaptiveThreshWinSizeMin = 3
params.adaptiveThreshWinSizeMax = 23
params.minMarkerPerimeterRate = 0.02
params.maxMarkerPerimeterRate = 4.0
detector = cv2.aruco.ArucoDetector(aruco_dict, params)

# 映射
target_map = {1: "A区(肉类)", 2: "B区(蔬菜)", 3: "C区(水果)", 4: "指定区(饮料)"}

print("把 ArUco 码放在摄像头前...")
start = time.time()
while time.time() - start < 30:
    ret, frame = cap.read()
    if not ret: continue

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    corners, ids, rejected = detector.detectMarkers(gray)

    print("ids={}  rejected={}".format(
        ids.flatten().tolist() if ids is not None else None, len(rejected)), end="\r")

    if ids is not None:
        mid = int(ids[0][0])
        zone = target_map.get(mid, "未知")
        print("\n>>> 检测到 ID={} → {}".format(mid, zone))
        cv2.aruco.drawDetectedMarkers(frame, corners, ids)
        cv2.putText(frame, "ID={} -> {}".format(mid, zone),
                    (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)

    cv2.imshow("ArUco Test (5x5_250)", frame)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
print("\nDone")
