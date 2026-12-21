"""Авторазметка кадров Brawl Stars по полоскам здоровья.
Зелёная полоска — я (me), голубая — союзник (ally), красная — враг или ящик (enemy/box).
Рамка бойца строится от полоски вниз. Это ЧЕРНОВИК: его нужно проверить и поправить."""
import os, sys, cv2, numpy as np

CLASSES = ["me", "ally", "enemy", "box"]
# HSV-диапазоны цветов полосок (OpenCV: H 0..179)
RANGES = {
    "me":    [((45, 120, 150), (75, 255, 255))],
    "ally":  [((88, 150, 170), (102, 255, 255))],
    "red":   [((0, 140, 150), (6, 255, 255)), ((172, 140, 150), (179, 255, 255))],
}


def find_bars(img):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    H, W = img.shape[:2]
    out = []
    for name, rngs in RANGES.items():
        m = np.zeros((H, W), np.uint8)
        for lo, hi in rngs:
            m |= cv2.inRange(hsv, np.array(lo), np.array(hi))
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((3, 9), np.uint8))
        n, lab, st, _ = cv2.connectedComponentsWithStats(m)
        for i in range(1, n):
            x, y, w, h, area = st[i]
            if not (6 <= h <= 24 and 30 <= w <= 160 and w / h >= 3.0):
                continue
            if area / (w * h) < 0.45:          # полоска почти сплошная
                continue
            if y < 150 or y > H - 60:          # верхний счёт и низ экрана
                continue
            out.append((name, x, y, w, h))
    return out


def body_box(bar, H, W):
    name, x, y, w, h = bar
    cx = x + w / 2
    bw = max(110, w * 1.25)
    top = y - 40                       # захватываем ник над полоской
    bottom = y + h + 150               # тело бойца под полоской
    x1, x2 = max(0, cx - bw / 2), min(W, cx + bw / 2)
    return x1, max(0, top), x2, min(H, bottom)


def label_image(path):
    img = cv2.imread(path)
    H, W = img.shape[:2]
    boxes = []
    for bar in find_bars(img):
        name = bar[0]
        cls = {"me": 0, "ally": 1, "red": 2}[name]
        boxes.append((cls, *body_box(bar, H, W)))
    # оставляем максимум одного "me" — самую широкую зелёную полоску
    mes = [b for b in boxes if b[0] == 0]
    if len(mes) > 1:
        keep = max(mes, key=lambda b: b[3] - b[1])
        boxes = [b for b in boxes if b[0] != 0] + [keep]
    return img, boxes


def save_yolo(boxes, W, H, path):
    with open(path, "w") as f:
        for c, x1, y1, x2, y2 in boxes:
            f.write(f"{c} {(x1+x2)/2/W:.5f} {(y1+y2)/2/H:.5f} {(x2-x1)/W:.5f} {(y2-y1)/H:.5f}\n")


def draw(img, boxes):
    col = {0: (0, 255, 0), 1: (255, 200, 0), 2: (0, 0, 255), 3: (0, 165, 255)}
    for c, x1, y1, x2, y2 in boxes:
        cv2.rectangle(img, (int(x1), int(y1)), (int(x2), int(y2)), col[c], 3)
        cv2.putText(img, CLASSES[c], (int(x1), int(y1) - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.8, col[c], 2)
    return img


if __name__ == "__main__" and len(sys.argv) == 3:
    src, out = sys.argv[1], sys.argv[2]
    os.makedirs(os.path.join(out, "labels"), exist_ok=True)
    os.makedirs(os.path.join(out, "preview"), exist_ok=True)
    for f in sorted(os.listdir(src)):
        if not f.endswith(".jpg"):
            continue
        img, boxes = label_image(os.path.join(src, f))
        H, W = img.shape[:2]
        save_yolo(boxes, W, H, os.path.join(out, "labels", f[:-4] + ".txt"))
        cv2.imwrite(os.path.join(out, "preview", f), cv2.resize(draw(img, boxes), (960, 540)))
    print("ok")


def build_upload(src="to_label", dst="roboflow_upload"):
    """Готовит папку для загрузки в Roboflow: картинки + черновая разметка + data.yaml."""
    import shutil
    im_dir = os.path.join(dst, "train", "images")
    lb_dir = os.path.join(dst, "train", "labels")
    pv_dir = "preview"
    for d in (im_dir, lb_dir, pv_dir):
        os.makedirs(d, exist_ok=True)
    files = sorted(f for f in os.listdir(src) if f.endswith(".jpg"))
    stats = [0] * len(CLASSES)
    for k, f in enumerate(files):
        img, boxes = label_image(os.path.join(src, f))
        H, W = img.shape[:2]
        shutil.copy(os.path.join(src, f), os.path.join(im_dir, f))
        save_yolo(boxes, W, H, os.path.join(lb_dir, f[:-4] + ".txt"))
        cv2.imwrite(os.path.join(pv_dir, f), cv2.resize(draw(img, boxes), (960, 540)))
        for b in boxes:
            stats[b[0]] += 1
        if (k + 1) % 50 == 0:
            print(f"  размечено {k + 1}/{len(files)}")
    with open(os.path.join(dst, "data.yaml"), "w", encoding="utf-8") as fh:
        fh.write("train: train/images\nval: train/images\n"
                 f"nc: {len(CLASSES)}\nnames: {CLASSES}\n")
    print(f"Готово: {len(files)} кадров. Найдено рамок: "
          + ", ".join(f"{c}={n}" for c, n in zip(CLASSES, stats)))
    print(f"Папка для Roboflow: {dst}. Картинки с рамками для просмотра: {pv_dir}")


if __name__ == "__main__" and len(sys.argv) == 1:
    build_upload()
