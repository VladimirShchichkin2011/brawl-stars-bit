"""LLM-тактик для бота Brawl Stars.

Работает рядом с bot.py (отдельное окно). Модель на DGX через OpenWebUI API:
  * во время боя раз в N секунд: status.json + скриншот -> модель выбирает режим (mode);
  * после каждого матча: статистика последних матчей -> модель подстраивает параметры;
  * каждое изменение config.json сохраняется в config_history/ (откат: rollback.bat);
  * автооткат: если после изменения параметров 3 матча подряд в среднем хуже - возврат.

Настройки - commander.json (адрес, модель). API-ключ - в файле api_key.txt (одна строка).
Ключ НЕ кладётся в config/репозиторий и не отправляется никуда, кроме твоего OpenWebUI.
"""
import base64
import json
import os
import shutil
import sys
import time
import urllib.request

import cv2
import mss
import numpy as np

from live_view import find_bluestacks, client_rect

ROOT = os.path.dirname(os.path.abspath(__file__))
CFG_PATH = os.path.join(ROOT, "config.json")
STATUS_PATH = os.path.join(ROOT, "status.json")
MATCHES_PATH = os.path.join(ROOT, "matches.jsonl")
RESULTS_PATH = os.path.join(ROOT, "results.jsonl")       # место в каждом матче (бот читает с экрана итогов)
HIST_DIR = os.path.join(ROOT, "config_history")
CMD_CFG_PATH = os.path.join(ROOT, "commander.json")
KEY_PATH = os.path.join(ROOT, "api_key.txt")
LOG_PATH = os.path.join(ROOT, "commander_log.jsonl")

DEFAULT_CMD = {
    "base_url": "http://ADDRESS-OF-DGX:8080",   # адрес OpenWebUI, как в браузере
    "model": "MODEL-ID-FROM-OPENWEBUI",
    "battle_every_s": 5,
    "send_screenshot": True,
    "timeout_s": 25,
    "auto_rollback_matches": 3,
    "auto_rollback_drop": 0.15,               # хуже на 15% по времени жизни -> откат
}

MODES = ["auto", "aggressive", "defensive", "farm"]
# что тактику разрешено менять, и в каких пределах
BOUNDS = {
    "chase_factor": (0.4, 1.2),
    "retreat_factor": (0.0, 0.8),
    "fire_every": (0.2, 1.0),
    "gas_radius": (0.12, 0.40),
    "gas_danger": (0.06, 0.20),
    "wander_change": (1.0, 6.0),
    "hp_retreat": (0.2, 0.6),
    "hp_resume": (0.5, 0.9),
    "super_finish_hp": (0.2, 0.6),
    "super_engage_hp": (0.4, 1.0),
    "low_hp_weight": (0.0, 2.0),
    "fight_back_range": (0.12, 0.35),   # мало здоровья, но враг ближе этого - деремся, а не убегаем
}

SYSTEM = """You are the tactical commander of a Brawl Stars bot (mode: Showdown and others).
The brawler is named in the status (El Primo = melee tank with a jump super; Shelly = short-range shotgun).
A fast rule-based controller plays in real time; you only choose its high-level behaviour.

Modes:
- "aggressive": chase enemies hard, stay close (good when enemies are few/weak, Shelly's super is useful).
- "defensive": keep max distance, retreat early (good when outnumbered or several enemies are visible).
- "farm": break power cube boxes, avoid fights (good early in Showdown when boxes are visible).
- "auto": balanced default.
Poison gas always has priority and is handled by the controller.

Answer with ONE JSON object only, no other text."""


def log(entry):
    entry["t"] = time.strftime("%Y-%m-%d %H:%M:%S")
    print(json.dumps(entry, ensure_ascii=False), flush=True)
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save_config(new_cfg, why):
    """Пишем config.json атомарно, старую версию - в историю."""
    os.makedirs(HIST_DIR, exist_ok=True)
    if os.path.exists(CFG_PATH):
        shutil.copy(CFG_PATH, os.path.join(HIST_DIR, time.strftime("%Y%m%d_%H%M%S") + ".json"))
    tmp = CFG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(new_cfg, f, indent=2, ensure_ascii=False)
    os.replace(tmp, CFG_PATH)
    log({"event": "config_changed", "why": why})


def ask_llm(cmd, key, user_text, image_bgr=None):
    content = [{"type": "text", "text": user_text}]
    if image_bgr is not None:
        small = cv2.resize(image_bgr, (960, int(image_bgr.shape[0] * 960 / image_bgr.shape[1])))
        ok, buf = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 70])
        b64 = base64.b64encode(buf.tobytes()).decode()
        content.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}})
    body = {
        "model": cmd["model"],
        "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": content}],
        "temperature": 0.2,
        "stream": False,
    }
    url = cmd["base_url"].rstrip("/") + "/api/chat/completions"
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    with urllib.request.urlopen(req, timeout=cmd["timeout_s"]) as r:
        data = json.loads(r.read().decode())
    text = data["choices"][0]["message"]["content"]
    # модели любят оборачивать JSON в ```json ... ``` или думать вслух - достаём первый {...}
    if "</think>" in text:
        text = text.split("</think>")[-1]
    s, e = text.find("{"), text.rfind("}")
    if s < 0 or e < 0:
        raise ValueError(f"no JSON in answer: {text[:200]}")
    return json.loads(text[s:e + 1])


def resolve_model(cmd, key):
    """В OpenWebUI имя в интерфейсе (например «bonsai-27b · PQ2_0») может отличаться от ID.
    Берём список моделей с сервера и находим подходящую."""
    url = cmd["base_url"].rstrip("/") + "/api/models"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {key}"})
    with urllib.request.urlopen(req, timeout=cmd["timeout_s"]) as r:
        data = json.loads(r.read().decode())
    models = data.get("data", data) if isinstance(data, dict) else data
    ids = [(m.get("id"), m.get("name") or m.get("id")) for m in models if isinstance(m, dict) and m.get("id")]
    want = cmd["model"].lower()
    for mid, name in ids:
        if want in (mid.lower(), str(name).lower()):
            return mid, ids
    words = [w for w in want.replace("·", " ").replace(":", " ").split() if w]
    for mid, name in ids:
        hay = (mid + " " + str(name)).lower()
        if all(w in hay for w in words):
            return mid, ids
    return None, ids


def clamp_params(params):
    out = {}
    for k, v in (params or {}).items():
        if k in BOUNDS and isinstance(v, (int, float)):
            lo, hi = BOUNDS[k]
            out[k] = round(min(hi, max(lo, float(v))), 3)
    return out


def read_matches():
    if not os.path.exists(MATCHES_PATH):
        return []
    with open(MATCHES_PATH, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def read_results():
    if not os.path.exists(RESULTS_PATH):
        return []
    with open(RESULTS_PATH, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def score_of(places, durations):
    """Чем меньше, тем лучше: среднее место (если есть), иначе минус среднее время жизни."""
    if places:
        return sum(places) / len(places), "среднее место"
    if durations:
        return -sum(durations) / len(durations), "время жизни"
    return None, ""


def main():
    if not os.path.exists(CMD_CFG_PATH):
        with open(CMD_CFG_PATH, "w", encoding="utf-8") as f:
            json.dump(DEFAULT_CMD, f, indent=2, ensure_ascii=False)
    cmd = dict(DEFAULT_CMD)
    cmd.update(load_json(CMD_CFG_PATH, {}))
    if "ADDRESS-OF-DGX" in cmd["base_url"] or "MODEL-ID" in cmd["model"]:
        print("Заполни commander.json: base_url (адрес OpenWebUI) и model (ID модели).")
        return
    if not os.path.exists(KEY_PATH):
        print("Создай файл api_key.txt и вставь туда API-ключ из OpenWebUI (Settings -> Account -> API keys).")
        return

    with open(KEY_PATH, encoding="utf-8") as f:
        key0 = f.read().strip()
    try:
        mid, ids = resolve_model(cmd, key0)
        if mid is None:
            print(f"Модель '{cmd['model']}' не найдена. Есть: " + ", ".join(f"{i} ({n})" for i, n in ids))
            return
        if mid != cmd["model"]:
            print(f"Модель: '{cmd['model']}' -> ID '{mid}'")
            cmd["model"] = mid
    except Exception as e:
        print(f"Не смог получить список моделей ({e}) - пробую с ID как есть")
    try:
        t0 = time.time()
        ans = ask_llm(cmd, key0, 'Connection test. Reply exactly: {"ok": true}')
        print(f"Связь с моделью есть ({time.time() - t0:.1f} с): {ans}")
    except Exception as e:
        print(f"Нет связи с моделью: {e}")
        print("Проверь base_url и model в commander.json и ключ в api_key.txt.")
        return

    hwnd, _ = find_bluestacks()
    sct = mss.MSS() if hasattr(mss, "MSS") else mss.mss()
    n_matches = len(read_matches())
    pending = None     # {"before": avg_duration, "prev_cfg": cfg, "start_idx": n}
    rejected = []      # изменения, которые уже откатили - не повторять
    last_battle = 0
    print("Тактик запущен. Ctrl+C - выход.")

    while True:
        time.sleep(0.5)
        with open(KEY_PATH, encoding="utf-8") as f:
            key = f.read().strip()            # перечитываем: ключи часто меняются
        status = load_json(STATUS_PATH, {})
        cfg = load_json(CFG_PATH, {})
        now = time.time()

        # ---- 1. во время боя: выбор режима ----
        if status.get("in_battle") and now - last_battle > cmd["battle_every_s"]:
            last_battle = now
            img = None
            if cmd["send_screenshot"] and hwnd:
                try:
                    img = np.ascontiguousarray(np.asarray(sct.grab(client_rect(hwnd)))[:, :, :3])
                except Exception:
                    img = None
            q = (f"Brawler: {cfg.get('brawler')}. Live status from the vision system:\n" + json.dumps(status) +
                 f"\nCurrent mode: {cfg.get('mode')}. Choose the mode for the next few seconds.\n"
                 'Reply: {"mode": "auto|aggressive|defensive|farm", "reason": "<short>"}')
            try:
                t0 = time.time()
                try:
                    ans = ask_llm(cmd, key, q, img)
                except Exception as e:
                    if img is None:
                        raise
                    # модель без зрения (или сервер не принял картинку) - дальше только текст
                    cmd["send_screenshot"] = False
                    log({"event": "no_vision", "why": str(e)[:200]})
                    ans = ask_llm(cmd, key, q, None)
                mode = ans.get("mode")
                log({"event": "battle_decision", "answer": ans, "latency_s": round(time.time() - t0, 2)})
                if mode in MODES and mode != cfg.get("mode"):
                    cfg["mode"] = mode
                    save_config(cfg, f"mode -> {mode}: {ans.get('reason', '')}")
            except Exception as e:
                log({"event": "llm_error", "where": "battle", "error": str(e)[:300]})

        # ---- 2. после матча: настройка параметров + автооткат ----
        matches = read_matches()
        if len(matches) > n_matches:
            n_matches = len(matches)
            results = read_results()
            if pending and n_matches - pending["start_idx"] >= cmd["auto_rollback_matches"]:
                after_pl = [r["place"] for r in results[pending["res_idx"]:]]
                after_du = [m["duration"] for m in matches[pending["start_idx"]:]]
                after, what = score_of(after_pl if pending["by_place"] else [], after_du)
                before = pending["before"]
                worse = (after - before > 1.0) if pending["by_place"] else (after > before * (1 - cmd["auto_rollback_drop"]))
                if before is not None and after is not None and worse:
                    save_config(pending["prev_cfg"], f"AUTO-ROLLBACK: {what} стало хуже ({before:.1f} -> {after:.1f})")
                    rejected.append(pending["changes"])
                else:
                    log({"event": "change_kept", "metric": what, "before": before, "after": after})
                pending = None
            if pending is None:
                recent = matches[-8:]
                places = [r["place"] for r in results[-8:]]
                q = (f"Brawler: {cfg.get('brawler')}. Solo Showdown, 10 players: place 1 = win, 1-4 = gain trophies.\n"
                     f"Places in the last matches (lower is better): {places}\n"
                     "Per-match stats (duration = survival time in seconds, more is better; "
                     "time_in_gas_danger should be ~0; stuck_events should be low; retreats/hp_min show fleeing):\n" +
                     "\n".join(json.dumps(m) for m in recent) +
                     "\nCurrent parameters:\n" + json.dumps({k: cfg.get(k) for k in BOUNDS}) +
                     "\nAllowed ranges:\n" + json.dumps(BOUNDS) +
                     ("\nThese changes were tried and made things worse, do NOT repeat them: " + json.dumps(rejected[-5:])
                      if rejected else "") +
                     "\nSuggest small changes (at most 3 parameters) to survive longer and win more fights.\n"
                     'Reply: {"params": {"name": value, ...}, "reason": "<short>"}')
                try:
                    ans = ask_llm(cmd, key, q)
                    changes = clamp_params(ans.get("params"))
                    log({"event": "tuning", "answer": ans, "applied": changes})
                    if changes and changes in rejected:
                        log({"event": "tuning_skipped", "why": "это изменение уже откатывали", "changes": changes})
                        changes = {}
                    if changes:
                        k = cmd["auto_rollback_matches"]
                        pl = [r["place"] for r in results[-k:]]
                        du = [m["duration"] for m in recent[-k:]]
                        before, _ = score_of(pl, du)
                        pending = {"before": before, "by_place": bool(pl), "prev_cfg": dict(cfg), "changes": changes,
                                   "start_idx": n_matches, "res_idx": len(results)}
                        cfg.update(changes)
                        save_config(cfg, f"tuning {changes}: {ans.get('reason', '')}")
                except Exception as e:
                    log({"event": "llm_error", "where": "tuning", "error": str(e)[:300]})


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
