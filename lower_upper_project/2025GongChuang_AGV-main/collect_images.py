#!/usr/bin/env python3
"""Jetson Nano 图片采集工具 —— 采集 Robocom 9 类物品图片用于 YOLO 训练"""
import cv2
import os
import sys
import time

SAVE_DIR = os.path.expanduser("~/agv_上位机/dataset")
CLASSES = {
    0: "tv",
    1: "apple",
    2: "clothes",
    3: "toothbrush",
    4: "ac",
    5: "banana",
    6: "tissue",
    7: "orange",
    8: "fridge",
}
CLASS_CN = {
    0: "电视机",
    1: "苹果",
    2: "衣服",
    3: "牙刷",
    4: "空调",
    5: "香蕉",
    6: "卫生纸",
    7: "橘子",
    8: "冰箱",
}


def collect_images():
    menu = " ".join("{}={}".format(i, CLASS_CN[i]) for i in sorted(CLASSES))
    cls_id = int(input("采集哪一类？\n{}\n> ".format(menu)))
    if cls_id not in CLASSES:
        print("无效选择")
        return

    cls_name = CLASSES[cls_id]
    out_dir = os.path.join(SAVE_DIR, cls_name)
    os.makedirs(out_dir, exist_ok=True)

    # 已有图片数
    existing = len([f for f in os.listdir(out_dir) if f.endswith(".jpg")])
    print(f"类别: {cls_id} {CLASS_CN[cls_id]} / {cls_name}, 已有 {existing} 张")
    print("按 SPACE 拍照, 按 Q 退出, 按 C 换类")
    print(f"图片保存到: {out_dir}")

    cap = cv2.VideoCapture(0, cv2.CAP_V4L2)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    time.sleep(0.5)

    if not cap.isOpened():
        print("无法打开摄像头!")
        return

    count = 0
    while True:
        ret, frame = cap.read()
        if not ret:
            continue

        # 画准星和标签
        h, w = frame.shape[:2]
        cv2.line(frame, (w // 2 - 20, h // 2), (w // 2 + 20, h // 2), (0, 255, 0), 1)
        cv2.line(frame, (w // 2, h // 2 - 20), (w // 2, h // 2 + 20), (0, 255, 0), 1)
        cv2.putText(
            frame, f"Class: {cls_name} | Count: {count}",
            (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2,
        )
        cv2.putText(
            frame, "SPACE:Capture | Q:Quit | C:Change class",
            (10, h - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1,
        )
        cv2.imshow("Capture", frame)

        key = cv2.waitKey(1) & 0xFF
        if key == ord(" "):  # 空格拍照
            fname = os.path.join(out_dir, f"{cls_name}_{int(time.time())}.jpg")
            cv2.imwrite(fname, frame)
            count += 1
            print(f"[{count}] {fname}")
        elif key == ord("q"):
            break
        elif key == ord("c"):
            break

    cap.release()
    cv2.destroyAllWindows()
    print(f"\n共采集 {count} 张 {cls_name} 图片")
    print(f"总路径: {out_dir}")
    return out_dir


if __name__ == "__main__":
    while True:
        collect_images()
        again = input("\n继续采集？(y/n) > ")
        if again.lower() != "y":
            break
    print("完成! 图片在 ~/agv_上位机/dataset/ 下")
    print("用 scp 传到 Windows:")
    print("  scp -r kalun@192.168.137.2:~/agv_上位机/dataset/  .")
