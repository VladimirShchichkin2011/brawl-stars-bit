# Brawl Stars bot (YOLO + rules)

Experimental bot that plays Brawl Stars in the BlueStacks emulator on Windows.

* **Vision:** YOLO11n trained on 291 hand-corrected frames. Classes: `me`, `ally`, `enemy`, `box`.
  Validation mAP50 = 0.925 (me 0.95, ally 0.94, box 0.93, enemy 0.88).
* **Control:** rule-based fighter (`bot.py`) that sends keyboard input to BlueStacks with SendInput scan codes.
  Tested with Shelly in the training ground.

## App

`BS Bot.bat` opens the control app (local server on 127.0.0.1 + Chrome app window): start/stop the bot and the commander, choose bot version (`versions/`), YOLO model, brawler, commander model, chat with the commander, win/loss statistics. `make_shortcut.bat` puts a desktop shortcut with the logo.

## Key mapping (BlueStacks)

| Action | Key |
|---|---|
| Move | W A S D |
| Attack, auto-aim | Space |
| Super, auto-aim | E |
| Gadget | F |
| Hypercharge | Q |

## Files

| File | Purpose |
|---|---|
| `bot.py` / `bot.bat` | Plays the game. F8 pauses or resumes, F9 quits. Keys are only sent while the BlueStacks window is in focus. |
| `menus.py` / `templates/` | Menu automation over ADB: taps PLAY in the lobby and PLAY AGAIN on the results screen (template matching), presses Android Back only on an unknown screen when nothing has been seen for 12 s. |
| `obstacles.py` | Obstacle vision: floor colour around the brawler's feet (k-means) gives a walkable mask; detours around visible walls, line-of-sight check before shooting. |
| `stats.py` / `stats.bat` | Win statistics from `results.jsonl` (place read from the results screen with OCR). |
| `live_view.py` | Shows what the model sees. Sends no input. |
| `train.py` | Trains YOLO from a Roboflow YOLOv11 zip on the GPU. |
| `commander.py` / `commander.bat` | LLM tactician (any OpenAI-compatible model behind OpenWebUI). Chooses the mode during a match and tunes `config.json` after each match, within fixed bounds. Auto-rollback if survival time drops. |
| `rollback.py` / `rollback.bat` | Restore the previous `config.json` from `config_history/`. |
| `config.json` | All bot parameters plus `mode` (`auto`/`aggressive`/`defensive`/`farm`). Hot-reloaded every second. |
| `models/bs_v1.pt` | Trained detector, v1. |
| `tools/` | Frame capture over ADB, auto-labelling draft, setup scripts. |

## Setup (Windows)

```
python -m venv yolo-env
yolo-env\Scripts\pip install torch torchvision --index-url https://download.pytorch.org/whl/cu129
yolo-env\Scripts\pip install -r requirements.txt
```

## Status

* v1: working baseline (tag `v1-working`).
* v2: poison gas avoidance (HSV colour mask), stuck detection from camera motion (phase correlation), self-as-enemy filter, `config.json` hot reload, `status.json` and `matches.jsonl` for the tactician.
* v3: own HP bar reading, retreat at low HP, attacks only confirmed targets, power-cube pickup, brawler presets (Edgar, El Primo, Shelly).
* v4: plays matches back to back (menu automation over ADB), auto-focus of the BlueStacks window, `max_matches` limit.
* v5: obstacle vision + line of sight, duel rule (one weaker enemy -> fight instead of retreat), placement OCR and win stats.
* v2 tactician: `commander.py` (OpenWebUI API). Put the address and model ID in `commander.json` and the API key in `api_key.txt` (both git-ignored).

Use it on your own account at your own risk: automating play is against Supercell's terms of service.
