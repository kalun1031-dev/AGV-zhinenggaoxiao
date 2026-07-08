#!/usr/bin/env python3
"""图片标注辅助工具 —— 从采集的原始图片创建YOLO格式数据集"""
import os
import sys
import shutil
import random


def organize_dataset(raw_dir: str, out_dir: str, val_ratio: float = 0.2):
    """
    将采集的原始图片复制到 YOLO 目录结构
    输入: raw_dir/tv/*.jpg, raw_dir/apple/*.jpg, ...
    输出:
      out_dir/
        images/train/  images/val/
        labels/train/  labels/val/
        dataset.yaml
    """
    classes = ["tv", "apple", "clothes", "toothbrush", "ac", "banana", "tissue", "orange", "fridge"]
    cls_to_id = {c: i for i, c in enumerate(classes)}

    # 创建目录
    for split in ["train", "val"]:
        os.makedirs(os.path.join(out_dir, "images", split), exist_ok=True)
        os.makedirs(os.path.join(out_dir, "labels", split), exist_ok=True)

    # 收集所有图片
    all_images = []
    for cls_name in classes:
        cls_raw = os.path.join(raw_dir, cls_name)
        if not os.path.isdir(cls_raw):
            continue
        for fname in os.listdir(cls_raw):
            if fname.lower().endswith((".jpg", ".jpeg", ".png")):
                all_images.append((fname, cls_name, cls_raw))

    if not all_images:
        print("错误: 没有找到图片!")
        print(f"请确保目录结构: {raw_dir}/tv/*.jpg, {raw_dir}/apple/*.jpg 等")
        return

    # 随机分成 train/val
    random.shuffle(all_images)
    n_val = max(1, int(len(all_images) * val_ratio))
    val_set = set(all_images[:n_val])
    train_set = set(all_images[n_val:])

    # 复制文件
    stats = {}
    for fname, cls_name, src_dir in all_images:
        split = "val" if (fname, cls_name, src_dir) in val_set else "train"
        stats.setdefault(cls_name, {"train": 0, "val": 0})[split] += 1

        src_img = os.path.join(src_dir, fname)
        dst_img = os.path.join(out_dir, "images", split, f"{cls_name}_{fname}")
        shutil.copy2(src_img, dst_img)

        # 创建空的 label 文件
        label_name = os.path.splitext(f"{cls_name}_{fname}")[0] + ".txt"
        dst_label = os.path.join(out_dir, "labels", split, label_name)
        if not os.path.exists(dst_label):
            # 创建空label（占位，等待标注）
            with open(dst_label, "w") as f:
                pass

    # 统计
    print("\n数据集组织完成:")
    print(f"{'类别':<12} {'训练':<8} {'验证':<8}")
    print("-" * 28)
    for cls_name in classes:
        s = stats.get(cls_name, {"train": 0, "val": 0})
        print(f"{cls_name:<12} {s['train']:<8} {s['val']:<8}")
    print(f"\n总图片: {len(all_images)} (训练:{len(train_set)}, 验证:{n_val})")
    print(f"输出目录: {out_dir}")
    print(f"\n下一步: 用 labelImg 标注图片")
    print(f"  pip install labelImg")
    print(f"  labelImg {out_dir}/images/train/ {out_dir}/labels/train/ classes.txt")


def create_classes_file(out_dir: str):
    """创建 classes.txt (labelImg 用)"""
    path = os.path.join(out_dir, "classes.txt")
    with open(path, "w") as f:
        for c in ["tv", "apple", "clothes", "toothbrush", "ac", "banana", "tissue", "orange", "fridge"]:
            f.write(c + "\n")
    print(f"classes.txt 创建: {path}")


if __name__ == "__main__":
    raw = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser(
        "~/agv_上位机/dataset"
    )
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        os.path.dirname(__file__), "dataset", "yolo_dataset"
    )
    organize_dataset(raw, out)
    create_classes_file(out)
