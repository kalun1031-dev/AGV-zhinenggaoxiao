#!/usr/bin/env python3
import csv
import os
import random
import time
import urllib.request
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dataset_openimages_ruikang"
CACHE = ROOT / ".cache" / "openimages"

CLASS_MAP = {
    "/m/07c52": (0, "tv"),
    "/m/014j1m": (1, "apple"),
    "/m/09j2d": (2, "clothes"),
    "/m/012xff": (3, "toothbrush"),
    "/m/09qck": (5, "banana"),
    "/m/09gtd": (6, "tissue"),
    "/m/0cyhj_": (7, "orange"),
    "/m/040b_t": (8, "fridge"),
}

NAMES = ["tv", "apple", "clothes", "toothbrush", "ac", "banana", "tissue", "orange", "fridge"]
CN = ["电视机", "苹果", "衣服", "牙刷", "空调", "香蕉", "卫生纸", "橘子", "冰箱"]

FILES = {
    "class_desc": (
        "oidv7-class-descriptions-boxable.csv",
        "https://storage.googleapis.com/openimages/v7/oidv7-class-descriptions-boxable.csv",
    ),
    "val_ann": (
        "validation-annotations-bbox.csv",
        "https://storage.googleapis.com/openimages/v5/validation-annotations-bbox.csv",
    ),
    "val_img": (
        "validation-images-with-rotation.csv",
        "https://storage.googleapis.com/openimages/2018_04/validation/validation-images-with-rotation.csv",
    ),
}


def download(url, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.stat().st_size > 0:
        return
    print(f"[download] {url}")
    urllib.request.urlretrieve(url, path)


def fetch_csvs():
    for name, (filename, url) in FILES.items():
        download(url, CACHE / filename)


def load_image_urls():
    urls = {}
    with (CACHE / FILES["val_img"][0]).open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            urls[row["ImageID"]] = row.get("Thumbnail300KURL") or row.get("OriginalURL")
    return urls


def collect_annotations(per_class=80):
    selected_images = defaultdict(set)
    all_boxes = defaultdict(list)
    with (CACHE / FILES["val_ann"][0]).open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    random.Random(20260701).shuffle(rows)
    for row in rows:
        cls = CLASS_MAP.get(row["LabelName"])
        if cls is None or row.get("Confidence") != "1":
            continue
        class_id, _ = cls
        if len(selected_images[class_id]) >= per_class and row["ImageID"] not in selected_images[class_id]:
            continue
        selected_images[class_id].add(row["ImageID"])
        all_boxes[row["ImageID"]].append(row)
    wanted = set()
    for image_ids in selected_images.values():
        wanted.update(image_ids)
    return wanted, all_boxes


def download_image(url, path, retries=3):
    headers = {"User-Agent": "Mozilla/5.0"}
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = resp.read()
            if len(data) < 1024:
                raise RuntimeError("image too small")
            path.write_bytes(data)
            return True
        except Exception as exc:
            if attempt == retries - 1:
                print(f"[warn] image download failed: {url} ({exc})")
                return False
            time.sleep(1.5)
    return False


def write_dataset(per_class=80, val_ratio=0.2):
    fetch_csvs()
    urls = load_image_urls()
    wanted, boxes_by_image = collect_annotations(per_class=per_class)
    for split in ["train", "val"]:
        (OUT / "images" / split).mkdir(parents=True, exist_ok=True)
        (OUT / "labels" / split).mkdir(parents=True, exist_ok=True)

    ids = sorted(wanted)
    random.Random(20260701).shuffle(ids)
    val_count = max(1, int(len(ids) * val_ratio))
    val_ids = set(ids[:val_count])
    counts = defaultdict(int)
    images_ok = 0

    for image_id in ids:
        split = "val" if image_id in val_ids else "train"
        img_path = OUT / "images" / split / f"{image_id}.jpg"
        label_path = OUT / "labels" / split / f"{image_id}.txt"
        url = urls.get(image_id)
        if not url:
            continue
        if not img_path.exists() and not download_image(url, img_path):
            continue
        lines = []
        for row in boxes_by_image[image_id]:
            class_id, _ = CLASS_MAP[row["LabelName"]]
            xmin, xmax = float(row["XMin"]), float(row["XMax"])
            ymin, ymax = float(row["YMin"]), float(row["YMax"])
            x = (xmin + xmax) / 2
            y = (ymin + ymax) / 2
            w = max(0.0, xmax - xmin)
            h = max(0.0, ymax - ymin)
            lines.append(f"{class_id} {x:.6f} {y:.6f} {w:.6f} {h:.6f}")
            counts[class_id] += 1
        label_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        images_ok += 1

    yaml = OUT / "dataset.yaml"
    yaml.write_text(
        "path: " + str(OUT).replace("\\", "/") + "\n"
        "train: images/train\n"
        "val: images/val\n"
        "nc: 9\n"
        "names:\n"
        + "\n".join(f"  {i}: {name}" for i, name in enumerate(NAMES))
        + "\n",
        encoding="utf-8",
    )
    report = OUT / "README_DEPLOYED.md"
    report.write_text(
        "# Open Images 睿抗 9 类数据集\n\n"
        "来源: Open Images V7/V5 validation bbox + image URL index。\n\n"
        "当前公开框标注覆盖 8 类；`ac/空调` 在 Open Images boxable 600 类中不存在，因此保留类别 ID 4 但未伪造标注。\n\n"
        "| id | en | cn | boxes |\n"
        "|---:|---|---|---:|\n"
        + "\n".join(f"| {i} | {NAMES[i]} | {CN[i]} | {counts.get(i, 0)} |" for i in range(len(NAMES)))
        + f"\n\n图片数: {images_ok}\n",
        encoding="utf-8",
    )
    print(f"[done] {OUT}")
    print(report.read_text(encoding="utf-8"))


if __name__ == "__main__":
    write_dataset()
