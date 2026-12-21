# Brawl Stars bot (YOLO + rules)

Experimental bot that plays Brawl Stars in the BlueStacks emulator on Windows.

* **Vision:** YOLO11n trained on 291 hand-corrected frames. Classes: `me`, `ally`, `enemy`, `box`.
  Validation mAP50 = 0.925 (me 0.95, ally 0.94, box 0.93, enemy 0.88).
* **Control:** rule-based fighter (`bot.py`) that sends keyboard input to BlueStacks with SendInput scan codes.
  Tested with Shelly in the training ground.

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
| `live_view.py` | Shows what the model sees. Sends no input. |
| `train.py` | Trains YOLO from a Roboflow YOLOv11 zip on the GPU. |
| `models/bs_v1.pt` | Trained detector, v1. |
| `tools/` | Frame capture over ADB, auto-labelling draft, setup scripts. |

## Setup (Windows)

```
python -m venv yolo-env
yolo-env\Scripts\pip install torch torchvision --index-url https://download.pytorch.org/whl/cu129
yolo-env\Scripts\pip install -r requirements.txt
```

## Status

v1 is a working baseline. Known issues:
* The camera follows the player, so detecting "stuck against a wall" by the player's screen position gives false positives.
* The detector sometimes labels the player as an enemy at very short distance.

Use it on your own account at your own risk: automating play is against Supercell's terms of service.
