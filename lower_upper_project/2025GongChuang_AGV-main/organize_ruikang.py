#!/usr/bin/env python3
"""
睿抗数据集整理 — 按 80/20 分拆 train/val，生成 dataset.yaml
"""
import os
import sys
import shutil
import random
import argparse

# 睿抗9类 (保持与标注一致)
CLASSES = ["tv", "ac", "fridge", "tissue", "clothes", "toothbrush", "banana", "apple", "orange"]
NC = len(CLASSES)

def organize(source_dir: str, dest_dir: str, val_ratio: float = 0.2, seed: int = 42):
    """
    源目录结构:
      source_dir/images/*.jpg
      source_dir/labels/*.txt

    目标目录结构:
      dest_dir/images/train/*.jpg
      dest_dir/images/val/*.jpg
      dest_dir/labels/train/*.txt
      dest_dir/labels/val/*.txt
      dest_dir/dataset.yaml
    """
    random.seed(seed)
    os.makedirs(f"{dest_dir}/images/train", exist_ok=True)
    os.makedirs(f"{dest_dir}/images/val", exist_ok=True)
    os.makedirs(f"{dest_dir}/labels/train", exist_ok=True)
    os.makedirs(f"{dest_dir}/labels/val", exist_ok=True)

    src_imgs = source_dir + "/images"
    src_lbls = source_dir + "/labels"

    files = sorted([f for f in os.listdir(src_imgs) if f.lower().endswith((".jpg", ".jpeg", ".png"))])
    if not files:
        print(f"错误: {src_imgs} 中没有图片")
        sys.exit(1)

    random.shuffle(files)
    n_val = max(1, int(len(files) * val_ratio))
    val_set = set(files[:n_val])
    train_set = set(files[n_val:])

    stats = {"train": 0, "val": 0}
    for fname in files:
        split = "val" if fname in val_set else "train"

        # 复制图片
        shutil.copy2(f"{src_imgs}/{fname}", f"{dest_dir}/images/{split}/{fname}")

        # 复制标签 (jpg→txt 或 png→txt)
        base = os.path.splitext(fname)[0]
        txt_name = base + ".txt"
        src_txt = f"{src_lbls}/{txt_name}"
        dst_txt = f"{dest_dir}/labels/{split}/{txt_name}"
        if os.path.exists(src_txt):
            shutil.copy2(src_txt, dst_txt)
        else:
            print(f"警告: 缺少标签 {src_txt}")
            # 创建空标签占位
            open(dst_txt, "w").close()

        stats[split] += 1

    # 生成 dataset.yaml
    yaml_path = f"{dest_dir}/dataset.yaml"
    with open(yaml_path, "w") as f:
        f.write(f"# 睿抗 包裹识别数据集 ({NC}类)\n")
        f.write(f"path: {os.path.abspath(dest_dir)}\n")
        f.write("train: images/train\n")
        f.write("val: images/val\n\n")
        f.write(f"nc: {NC}\n")
        f.write("names:\n")
        for i, name in enumerate(CLASSES):
            f.write(f"  {i}: {name}\n")

    print(f"\n{'='*50}")
    print(f"数据集整理完成!")
    print(f"总图片: {len(files)}")
    print(f"  训练: {stats['train']}")
    print(f"  验证: {stats['val']}")
    print(f"  类别({NC}): {CLASSES}")
    print(f"  输出: {dest_dir}")
    print(f"  dataset.yaml: {yaml_path}")
    print(f"{'='*50}")

    # 统计每类数量
    cls_counts = {i: 0 for i in range(NC)}
    for split in ["train", "val"]:
        lbl_dir = f"{dest_dir}/labels/{split}"
        if not os.path.isdir(lbl_dir):
            continue
        for txt in os.listdir(lbl_dir):
            if not txt.endswith(".txt"):
                continue
            with open(f"{lbl_dir}/{txt}") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        cls_id = int(line.split()[0])
                        if cls_id in cls_counts:
                            cls_counts[cls_id] += 1

    print("\n每类标注框数量:")
    for i, cnt in cls_counts.items():
        print(f"  {i}: {CLASSES[i]:12s} → {cnt} 个框")

    return yaml_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", help="源 yolo_dataset 目录 (含 images/ labels/)")
    parser.add_argument("dest", nargs="?", default=os.path.join(os.path.dirname(__file__), "dataset_ruikang"),
                        help="目标数据集目录")
    parser.add_argument("--val-ratio", type=float, default=0.2, help="验证集比例")
    args = parser.parse_args()
    organize(args.source, args.dest, args.val_ratio)
