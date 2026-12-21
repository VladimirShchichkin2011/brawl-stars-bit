"""Обучение YOLO на датасете из Roboflow.
Ищет zip из Roboflow в папке bs-bot, распаковывает в dataset/, чинит пути в data.yaml,
обучает yolo11n на GPU, кладёт лучшую модель в models/bs_v1.pt и рисует предсказания в pred_check/.
"""
import glob
import os
import shutil
import sys
import time
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(ROOT, "dataset")
LOG = os.path.join(ROOT, "train_log.txt")


def log(msg):
    print(msg, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S ") + str(msg) + "\n")


def find_zip():
    zips = [z for z in glob.glob(os.path.join(ROOT, "*.zip"))]
    downloads = os.path.join(os.path.expanduser("~"), "Downloads")
    zips += glob.glob(os.path.join(downloads, "*brawl*.zip")) + glob.glob(os.path.join(downloads, "*roboflow*.zip"))
    zips = [z for z in zips if os.path.getsize(z) > 100_000]
    if not zips:
        return None
    return max(zips, key=os.path.getmtime)


def prepare_dataset():
    z = find_zip()
    if z is None:
        if os.path.exists(os.path.join(DATA_DIR, "data.yaml")):
            log("zip не найден, использую уже распакованную папку dataset/")
            return fix_yaml()
        log("ОШИБКА: не нашёл zip из Roboflow ни в bs-bot, ни в Загрузках.")
        sys.exit(1)
    log(f"Датасет: {z}")
    if os.path.exists(DATA_DIR):
        shutil.rmtree(DATA_DIR)
    with zipfile.ZipFile(z) as zf:
        zf.extractall(DATA_DIR)
    # если внутри zip одна вложенная папка — поднимаем её
    if not os.path.exists(os.path.join(DATA_DIR, "data.yaml")):
        found = glob.glob(os.path.join(DATA_DIR, "**", "data.yaml"), recursive=True)
        if not found:
            log("ОШИБКА: в архиве нет data.yaml. Скачай формат YOLOv11 (или YOLOv8).")
            sys.exit(1)
        inner = os.path.dirname(found[0])
        for name in os.listdir(inner):
            shutil.move(os.path.join(inner, name), os.path.join(DATA_DIR, name))
    return fix_yaml()


def fix_yaml():
    import yaml
    p = os.path.join(DATA_DIR, "data.yaml")
    with open(p, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    names = cfg["names"]
    if isinstance(names, dict):
        names = [names[k] for k in sorted(names)]
    out = {"path": DATA_DIR.replace("\\", "/"), "names": names, "nc": len(names)}
    for split, folder in (("train", "train"), ("val", "valid"), ("test", "test")):
        d = os.path.join(DATA_DIR, folder, "images")
        if os.path.isdir(d) and os.listdir(d):
            out[split] = f"{folder}/images"
    if "val" not in out:
        log("ВНИМАНИЕ: нет валидационной выборки, использую train как val (метрики будут завышены)")
        out["val"] = out["train"]
    with open(p, "w", encoding="utf-8") as f:
        yaml.safe_dump(out, f, allow_unicode=True, sort_keys=False)
    for split in ("train", "val", "test"):
        if split in out:
            n = len(os.listdir(os.path.join(DATA_DIR, out[split])))
            log(f"  {split}: {n} картинок")
    log(f"  классы: {names}")
    return p


def main():
    open(LOG, "w").close()
    import torch
    from ultralytics import YOLO

    log(f"torch {torch.__version__}, cuda={torch.cuda.is_available()}")
    if torch.cuda.is_available():
        log(f"GPU: {torch.cuda.get_device_name(0)}")
    device = 0 if torch.cuda.is_available() else "cpu"

    yaml_path = prepare_dataset()

    model = YOLO("yolo11n.pt")
    t0 = time.time()
    model.train(
        data=yaml_path,
        epochs=120,
        patience=40,
        imgsz=960,   # кадры 16:9 без растяжения; бойцы остаются достаточно крупными
        batch=8,
        device=device,
        workers=2,
        project=os.path.join(ROOT, "runs"),
        name="bs_v1",
        exist_ok=True,
        # цвет важен (зелёный/синий/красный = я/союзник/враг), поэтому оттенок не сдвигаем
        hsv_h=0.0,
        fliplr=0.5,
        mosaic=1.0,
        plots=True,
        verbose=False,
    )
    log(f"Обучение заняло {(time.time() - t0) / 60:.1f} мин")

    best = os.path.join(ROOT, "runs", "bs_v1", "weights", "best.pt")
    os.makedirs(os.path.join(ROOT, "models"), exist_ok=True)
    dst = os.path.join(ROOT, "models", "bs_v1.pt")
    shutil.copy(best, dst)
    log(f"Модель сохранена: {dst}")

    m = YOLO(dst)
    res = m.val(data=yaml_path, imgsz=960, device=device, workers=2, verbose=False, plots=False)
    log(f"mAP50 = {res.box.map50:.3f}   mAP50-95 = {res.box.map:.3f}")
    names = m.names
    for i, c in enumerate(res.box.ap_class_index):
        log(f"  {names[int(c)]:6s}  mAP50={res.box.ap50[i]:.3f}  P={res.box.p[i]:.3f}  R={res.box.r[i]:.3f}")

    # картинки с предсказаниями для глазной проверки
    pred_dir = os.path.join(ROOT, "pred_check")
    if os.path.exists(pred_dir):
        shutil.rmtree(pred_dir)
    src = glob.glob(os.path.join(DATA_DIR, "test", "images", "*")) or glob.glob(os.path.join(DATA_DIR, "valid", "images", "*"))
    frames = sorted(glob.glob(os.path.join(ROOT, "frames", "*.jpg")))[::40]
    for p in src[:15] + frames:
        r = m.predict(p, device=device, conf=0.35, imgsz=960, verbose=False)[0]
        os.makedirs(pred_dir, exist_ok=True)
        r.save(filename=os.path.join(pred_dir, os.path.basename(p)))
    log(f"Примеры предсказаний: {pred_dir}")
    log("ГОТОВО")


class Tee:
    """Дублирует весь вывод консоли в train_full_log.txt, чтобы ошибки было видно потом."""
    def __init__(self, stream, f):
        self.stream, self.f = stream, f

    def write(self, s):
        try:
            self.stream.write(s)
        except Exception:
            pass
        self.f.write(s)
        self.f.flush()

    def flush(self):
        try:
            self.stream.flush()
        except Exception:
            pass
        self.f.flush()

    def isatty(self):
        return False


if __name__ == "__main__":
    import multiprocessing
    import traceback
    multiprocessing.freeze_support()
    full = open(os.path.join(ROOT, "train_full_log.txt"), "w", encoding="utf-8")
    sys.stdout = Tee(sys.stdout, full)
    sys.stderr = Tee(sys.stderr, full)
    try:
        main()
        print("DONE")
    except SystemExit:
        raise
    except Exception:
        traceback.print_exc()
        log("ОШИБКА, подробности в train_full_log.txt")
