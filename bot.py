"""Brawl Stars bot v6.9.4 (Эль Примо / Шелли / Эдгар / Джеки / Гас / Булл / Фрэнк / Беа, правила + настройки из config.json).

Видит игру через YOLO (models/bs_v2.pt) + цветовую маску ядовитого газа.
Жмёт клавиши BlueStacks: WASD, Space - атака (прицельно - правая кнопка мыши), E - супер, Shift - супер без направления, F - гаджет, Q - гиперзаряд.

Что нового в v2:
  * газ: маска по цвету, бот убегает от газа и не идёт к целям в газе;
  * застревание определяется по сдвигу карты (камера следует за бойцом), а не по позиции на экране;
  * враг, совпадающий с собой, отбрасывается;
  * все числа - в config.json, файл перечитывается на лету (его будет править LLM-тактик);
  * status.json (раз в секунду) и matches.jsonl (итог каждого матча) - данные для тактика.

v6.9.4: бот видит кнопки супера, гаджета и гиперзаряда (Buttons) и жмёт их, только когда они готовы: раньше E вслепую, а нажатие
на пустой супер игра считает обычным выстрелом - отсюда стрельба в воздух. Через стену не бьём ни врага, ни ящик. Ложные враги (красный забор праздничной карты): стоит и здоровье не убывает - больше туда не бьём (Fakes).
v6.9.3: Беа, первый снайпер: патрон один ("ammo"), бьёт на 10 блоков, держится дальше Гаса; супер "slow" - рой пчёл,
замедляет: и в бою, и чтобы оторваться от того, кто догоняет.
v6.9.2: пуш без остановки: кубки ни на что не влияют, после сбоя исполнитель пробует снова сам.
v6.9.1: цель - любое число кубков: все кубки полные (прайм и 500 - это 1500), число праймов читаем на карточке бойца.
v6.9: новый боец Фрэнк (танк): молот достаёт на 6 блоков, но замах долгий, поэтому подходим ближе и бьём наверняка; супер
"blast" - оглушающий удар по близкому врагу. Меню: «Повторный вход» после обрыва связи, праздничные окна поверх лобби.
Командир собирает награды и прокачивает бойцов за монеты и очки силы (account.py).
v6.8.1: бот не проскакивает цель. goals.hold смотрит и на цель, поставленную на паузу, если боец тот же; кнопка
«Запустить» в приложении такую цель продолжает; после 1000 кубков счёт идёт дальше (1296), а не заново.
v6.8: командир выбирает любого из 111 бойцов игры. Бой не менялся; новое - cardnames.py: имена на карточках читаем сами
по буквам (OCR без русского языка «БУЛЛ» не видел вовсе), foreman.py листает список и проверяет выбор по рамке.
v6.7.4: новый боец Булл (танк). Супер "charge" - рывок на 11 блоков насквозь через врагов и стены: к далёкому врагу,
добить раненого, до которого не достаёт дробовик, и для побега; не рвёмся, если конец рывка в газу или в толпе.
v6.7.3: доводим дело до конца. (1) BoxGoal: начатый ящик помним на карте и доламываем; важнее него - враг на опасном
расстоянии, раненый рядом, урон, газ, мало здоровья; (2) Foes: здоровье врагов помним, даже когда полоску не видно
(короче 10% она не читается, и враг с 200 HP считался здоровым), раненого в досягаемости не меняем на соседа;
(3) bar_hidden: значок щита закрывает край своей полоски - полное здоровье читалось как 78%, отсюда ложные
«бьют, а врага не вижу» в v6.7.2; (4) hpread: 2209, прочитанное как 220, больше не пугает.
v6.7.2: бой дальника. (1) Steady: линия огня считается чистой только после нескольких чистых кадров подряд - меньше
выстрелов в стену и дёрганья у ящиков; (2) кубик берём, если он не ведёт к врагу; (3) бьют, а врага не видно - уходим
и ставим щит, а не стоим; (4) bar_full: полное здоровье меряется по частой длине полоски, а не по одной ошибке;
(5) nav.out_of_gas держит выбранный выход из газа, а не меняет его каждые полсекунды.
v6.7.1: (1) agent.py: в чате отвечает и решает модель, а действия - инструменты с проверкой; сказать «готово» без
подтверждения она не может; (2) foreman.py: настоящие экраны выбора бойца (список листается вбок, «ВЫБРАТЬ» слева
внизу), после выбора сверяем кубки и значок в лобби; (3) прайм: фиолетовый значок и счёт с нуля; (4) hands.py: слепая
модель больше не объявляет дело сделанным и не нажимает ИГРАТЬ.
v6.7: цели командира. goals.py (фразы, счёт кубков), foreman.py (исполнитель: выбирает бойца, запускает бота, следит,
отчитывается), menus.py: набрали нужные кубки - новый бой не начинаем; кубки бойца читаются и в лобби; распознаватель
больше не переворачивает надписи (из-за этого после 900 кубков число терялось).
v6.6: Гас играет как дальник. (1) "aim": курсор на врага + правая кнопка мыши, с упреждением ("shot_lead"), только в
пределах "shot_range" блоков и пока есть патроны; (2) стены: obstacles.shot() и память карты nav.shot_wall() - любая
стена на линии отменяет выстрел (вода не мешает, вспышки тоже), до двух пробных выстрелов за матч в незнакомую
преграду; (3) "keep_dist": враг ближе 5 блоков - отходит и стреляет на ходу; (4) щит - Shift (супер без направления)
на себя, союзнику не чаще раза в "ally_shield_every" с; (5) меню: «ИГРАТЬ СНОВА» с отсчётом и поднятой рукой,
серая кнопка, подарки «ПОБЕДЫ ДНЯ».
v6.5: меню (menus.py): нет «ИГРАТЬ СНОВА» - «ДАЛЕЕ», «ВЫЙТИ», и из лобби ИГРАТЬ; кнопка не срабатывает - то же
самое; окна после матча закрывает сам, покупки не нажимает.
v6.4: (1) кубики усиления: модель bs_v2 их видит (пятый класс "cube"), cubes.py помнит, где лежат, бот идёт к ним,
пока не исчезнут; рядом враг - сначала драка; (2) Гас: дальний боец, супер "shield" - щит на себя, когда бьют или
подошли вплотную, в паре - на раненого союзника.
v6.3: (1) здоровье числом (hpread.py: цифры над полоской). Осталось не больше "hp_flee" (1000) - отходим и
лечимся, даже если враг рядом; по пути отстреливаемся, прыгуны (Эль Примо, Эдгар) ещё и отпрыгивают супером;
отдыхаем до "hp_flee_until" полного здоровья, лучше в кустах; (2) Джеки: бьёт вокруг себя и сквозь стены
("through_walls"), супер "pull" стягивает врагов - прицел не нужен.
v6.2: движение. (1) nav.py: карта боя в памяти (стены, газ, ящики, где уже были), маршрут A* по ней, цель
держим до конца, клавиши меняем, только когда это нужно; убраны случайные прогулки, пять спорящих обходов и
«поворот раз в секунду» в драке; (2) сдвиг карты меряем по точкам (раньше выходило ~64% настоящего сдвига, и
бот думал, что упёрся); (3) цель, пропавшую на кадр, помним 0.35 с; (4) «кубик» тактики - раз за матч, а не
каждые 3 с; (5) в одиночном столкновении не ходим за «союзником», которого там не бывает; (6) прыжок
Эль Примо - на 2 блока дальше по ходу врага ("super_lead"), остальным бойцам и атакам упреждения нет.
v6.1: победы в паре («Твоя команда лучше всех!») и «Место: 6» читаются; командир работает и с медленными моделями.
v6.0: бот учится. (1) Мозг (brain.py): раз в 3 с выбирает тактику по опыту своих матчей; командир - учитель;
(2) новая тактика hide - спрятаться в кустах и переждать; (3) карта боя буквами для командира (scene.json);
(5) снимок экрана - в отдельном потоке, бот его больше не ждёт (кадров в секунду почти вдвое больше);
(4) незнакомые экраны: командир нажимает сам (hands.py), бот запоминает и дальше справляется без него.
v5.6: стены. (1) Ящик бьём, а его здоровье не падает box_patience секунд - значит, бьём в стену:
перестаём стрелять, обходим ящик и пробуем с другой стороны; 4 стороны не помогли - на 20 с бросаем;
(2) выстрелы не прошли или упёрлись - запоминаем цвет стены на весь матч (obstacles.py: blame).
v5.5: стабильность и скорость. (1) бой подтверждается и при 1-3 кадрах/с (раньше бот стоял, и игра
выкидывала за неактивность); (2) надпись «Осталось ...» OCR читает один раз, дальше она узнаётся по
картинке - OCR в бою больше не занимает процессор; снимок экрана через ADB в бою реже; Windows не
замедляет процесс бота; (3) ошибка захвата экрана (блокировка, сон) не роняет бота: ждёт и в меню
ничего не жмёт; пока бот работает, компьютер не засыпает ("keep_awake"); (4) победы и кубки в
статистике, «ПЕРЕЗАГРУЗИТЬ» после отключения (menus.py); (5) раз в 30 с в лог пишется, на что уходит
время кадра.
v5.4: (0) враг вплотную больше не «пропадает»: раньше всех врагов ближе 3.5% ширины к центру своего
бойца бот считал собой и не бил - теперь собой считается только рамка, почти совпадающая с нашей;
мало здоровья, но враг РЯДОМ (ближе fight_back_range) -> не убегаем, а деремся: бьём и прыгаем
супером (ближнему бойцу от врага не убежать - раньше бот поворачивался спиной и погибал, не атакуя).
Убегаем, только если враги далеко: тогда можно отойти и восстановиться. Выключается "fight_back": false.
v5.3: (1) клавиши жмутся только в ПОДТВЕРЖДЁННОМ бою: кроме своего бойца на экране должна быть
надпись «Осталось бойцов/команд» или таймер матча (OCR в фоне). В командном лобби бойцы тоже стоят
на экране - раньше бот принимал лобби за бой и жал WASD, а раскладка BlueStacks тыкала кнопки меню;
(2) приоритеты в команде: сначала враги, которые бьют союзника, потом ближние; за далёкими врагами
от команды не убегаем; (3) меню (menus.py): «ИГРАТЬ» в лобби - раз в 20 с (в команде лобби остаётся,
пока лидер не запустит - частые нажатия переключали «готов»), «Назад» - только после матча,
незнакомые экраны сохраняются в debug/unknown/ (по ним можно сделать новые кнопки);
в команде с друзьями: видит на кнопке «ГОТОВО» -> один раз жмёт F.
v5.2: следует за союзником (дуо/трио): если врагов нет, держится рядом с ближайшим союзником
(не дальше ally_far), по пути ломает только ящики рядом; союзника не видно - идёт туда, где видел его
последний раз; при отступлении уходит к союзнику. Выключается в config: "follow_ally": false.
v5.1: (1) газ: направление выхода ищется лучами по маске газа (раньше обход стен разворачивал
бойца обратно в газ - пол в газе другого цвета и казался стеной); из газа уходим с запасом и не
идём к целям, путь к которым идёт через газ; (2) у стен держит одну сторону обхода, а к цели,
до которой 4 с не получается дойти, временно не идёт - больше не топчется туда-сюда;
(3) ящик бьёт и при неуверенной детекции (раньше стоял рядом и ждал); (4) отступление - только если
здоровье низкое 0.4 с подряд (одиночная ошибка полоски не считается), а если без видимых врагов
здоровье падает - не стоит, а уходит от места, где последний раз видел врага.
v5: видит преграды (obstacles.py: цвет пола вокруг ног -> маска стен), обходит их по картинке,
не стреляет сквозь стены; дуэль - один враг и у него меньше здоровья, чем у нас -> добиваем, а не бежим;
место в матче читается с экрана итогов (OCR) -> results.jsonl, процент побед - stats.bat.
v4.3: после гибели сам жмёт «Выйти»; снимки для отладки хранятся только за последний матч
(config "debug_shots": "last_match" | "off" | "keep"), старые удаляются автоматически.
v4.2: (1) обход препятствий «вдоль стены» с памятью тупиков вместо случайных рывков;
(2) видит здоровье врагов: добивает раненых, супер - по здоровью цели (добить / не тратить зря).
v4.1: клавиши жмутся ТОЛЬКО в подтверждённом бою (свой боец виден >=60% кадров за 1.5 с
и ADB не видит лобби/итоги/подбор) - раньше WASD на экранах меню нажимали кнопки
раскладки BlueStacks и уводили в Brawl Pass. Меню обрабатываются в фоновом потоке.
v4: играет по кругу сам - в лобби жмёт ИГРАТЬ, после матча ИГРАТЬ СНОВА (menus.py, через ADB).
v3.3: стартует сам (окно BlueStacks выводится на передний план автоматически);
упреждение убрано; отступление только при здоровье <= 40%; к газу можно подходить ближе.
v3: читает свою полоску здоровья; при низком здоровье или резком уроне - не атакует
и уходит от врагов, пока не восстановится. Атакует только подтверждённые цели
(видны 2 кадра подряд), чтобы не бить воздух.

Безопасность: клавиши жмутся только когда окно BlueStacks активно. F8 - пауза, F9 - выход.
"""
import ctypes
import ctypes.wintypes as wt
import json
import math
import os
import random
import re
import subprocess
import sys
import threading
import time
from collections import deque

import cv2
import mss
import numpy as np
from ultralytics import YOLO

from live_view import find_bluestacks, client_rect
import brain
from cubes import Cubes
from hpread import HpReader
from menus import MenuNavigator, make_ocr
from nav import DIRS, TILE, Movers, Nav, lead, tiles_between
from obstacles import ObstacleMap

ROOT = os.environ.get("BS_ROOT") or os.path.dirname(os.path.abspath(__file__))  # общая папка бота (задаёт приложение)
MODEL = os.environ.get("BS_MODEL") or os.path.join(ROOT, "models", "bs_v2.pt" if os.path.exists(os.path.join(ROOT, "models", "bs_v2.pt")) else "bs_v1.pt")  # модель YOLO (выбирается в приложении)
LOG = os.path.join(ROOT, "bot_log.txt")
CFG_PATH = os.path.join(ROOT, "config.json")
STATUS_PATH = os.path.join(ROOT, "status.json")
MATCHES_PATH = os.path.join(ROOT, "matches.jsonl")

DEFAULT_CFG = {
    "brawler": "el_primo",       # для справки; числа ниже - уже под этого бойца
    "mode": "auto",              # auto | aggressive | defensive | farm  (выбирает тактик)
    "fight_style": "stick",      # stick - держаться вплотную (танк), strafe - кружить на дистанции (Шелли)
    "conf": 0.40,
    "hud_top": 0.13,
    "attack_range": 0.13,        # доли ширины окна
    "chase_factor": 0.6,        # бежим к врагу, пока дальше attack_range*chase_factor
    "retreat_factor": 0.0,      # отступаем, если ближе attack_range*retreat_factor
    "fire_every": 0.25,
    "super_every": 1.0,
    "super_min": 0.13,            # супер жмём, когда враг дальше super_min и ближе super_max (доли ширины)
    "super_max": 0.30,
    "super_lead": -1.0,          # прыжок с упреждением: на столько блоков дальше по ходу врага (-1 - по бойцу: Эль Примо 2, остальные 0)
    "gadget_range": 0.10,
    "gadget_every": 3.0,
    "hyper_every": 3.0,
    "gas_danger": 0.07,          # газ ближе этого - бросаем всё и убегаем
    "gas_target_block": 0.06,    # цель, у которой газ ближе этого (или путь к ней через газ), игнорируем
    "gas_exit_margin": 0.04,     # вышли из газа - отходим ещё на столько, только потом снова к целям
    "give_up_time": 4.0,
    "fight_back": True,          # мало здоровья, но враг рядом - деремся, а не убегаем
    "fight_back_range": 0.22,    # «рядом» = ближе этого (доли ширины; не меньше 1.2 дальности атаки)
    "hud_gate": True,            # бой = свой боец + надпись «Осталось ...»/таймер сверху (false - только по бойцу)
    "follow_ally": True,         # держаться рядом с союзником (в соло-режиме союзников нет - ни на что не влияет)
    "ally_near": 0.07,           # ближе к союзнику не подходим (не толкаемся)
    "ally_far": 0.15,            # дальше - догоняем
    "ally_box_range": 0.22,      # ящики дальше этого не ломаем, если отходим от союзника
    "ally_memory": 4.0,          # союзник пропал из кадра - столько секунд идём туда, где его видели         # к цели не удаётся подойти столько секунд - на время её бросаем
    "retreat_confirm": 0.4,      # здоровье должно быть низким столько секунд подряд, чтобы отступить
    "gas_self_excl": 0.06,       # вокруг себя газ не ищем (кольцо под бойцом зелёное)
    "gas_min_blob": 120,         # минимальный размер облака газа (пикс. на картинке 320 px)
    "cube_conf": 0.42,           # с какой уверенности верим, что это кубик усиления
    "cube_range": 0.60,          # идём к кубикам не дальше этого (доли ширины экрана), 0 - не собирать
    "shield_hp": 0.65,           # Гас: щит на себя, если здоровья меньше и враг достаёт
    "pickup_time": 2.0,          # сколько секунд идём за кубком после сломанного ящика
    "hp_bar_full": 0.054,        # длина полной полоски здоровья (доли ширины), уточняется в матче
    "hp_retreat": 0.40,          # здоровья меньше - отступаем и не атакуем
    "hp_flee": 1000,             # осталось столько здоровья (ЧИСЛОМ, у любого бойца) или меньше - отходим и лечимся, 0 - выключить
    "hp_flee_until": 0.45,       # лечимся после этого до такой доли полного здоровья
    "keep_dist": 0.0,            # дальник: враг ближе этого (в блоках) - отходим и стреляем на ходу, 0 - выключено
    "aim": False,                # True - стрелять прицельно (курсор на врага + правая кнопка мыши), иначе автоприцел игры (пробел)
    "shot_range": 8.6,           # прицельный выстрел: дальность в блоках (у Гаса 9.33, оставляем запас)
    "shot_speed": 9.0,           # скорость снаряда, блоков в секунду - для упреждения
    "shot_lead": 0.8,            # какую часть упреждения брать (0 - целиться туда, где враг сейчас)
    "reload": 1.5,               # перезарядка одного патрона, с - чтобы не щёлкать впустую
    "ammo": 3,                   # сколько патронов у бойца (у Беа - один)
    "ally_shield_every": 15.0,   # Гас: щит союзнику не чаще раза в столько секунд
    "through_walls": False,      # атака проходит сквозь стены (Джеки)
    "hp_resume": 0.70,           # отступаем, пока не восстановится до этого
    "hp_burst_drop": 1.01,       # потеряли столько за hp_burst_window секунд - тоже отступаем
    "hp_burst_window": 2.0,
    "retreat_min_time": 2.5,
    "confirm_dist": 0.05,        # цель подтверждена, если и в прошлом кадре рядом была такая же
    "attack_conf": 0.45,
    "super_type": "jump",        # jump - прыжок (Эдгар, Эль Примо), blast - мощный выстрел (Шелли), pull - стянуть врагов к себе (Джеки), shield - щит (Гас), charge - рывок насквозь (Булл)
    "charge_tiles": 11.0,        # длина рывка в блоках: он всегда летит до конца, даже если враг ближе
    "super_finish_hp": 0.40,     # враг слабее этого - суперим, чтобы добить
    "super_engage_hp": 0.75,     # прыжок в драку - только если у врага не больше этого (и у нас >= 50%)
    "blast_min_hp": 0.30,        # мощный супер не тратим на почти мёртвого - добьём обычной атакой
    "enemy_bar_full": 0.042,     # длина полной полоски врага (доли ширины)
    "low_hp_weight": 0.8,        # насколько охотнее выбираем раненого врага, а не ближайшего
    "debug_shots": "last_match",  # снимки в debug/: last_match - только за последний матч, off - не сохранять, keep - копить
    "auto_menus": True,          # сам жмёт ИГРАТЬ / ИГРАТЬ СНОВА между матчами
    "max_matches": 0,            # остановиться после стольких матчей (0 - без ограничения)
    "stuck_window": 1.0,
    "stuck_min_move": 0.012,
    "self_enemy_dist": 0.035,
    "brain": True,               # учиться на своих матчах и выбирать тактику по опыту
    "brain_control_every": 4,    # каждый такой матч - без мозга, для честного сравнения (0 - никогда)
    "box_patience": 3.0,         # бьём ящик столько секунд, а здоровье не падает -> между нами стена
    "preview_w": 640,
    "preview_fps": 8,            # как часто обновлять окно с картинкой (на игру бота не влияет)
    "keep_awake": True,          # пока бот работает, компьютер не засыпает и экран не гаснет
}
# режим тактика = множители к базовым числам бойца
MODE_MULT = {
    "aggressive": {"chase_factor": 0.8, "retreat_factor": 0.5},
    "defensive": {"chase_factor": 1.2, "retreat_factor": 1.6},
    "farm": {},
    "hide": {"chase_factor": 1.2, "retreat_factor": 1.2},
    "auto": {},
}


class Config:
    def __init__(self):
        self.mtime = 0
        self.raw = dict(DEFAULT_CFG)     # как в файле, без множителей режима
        self.override = None             # режим, который выбрал мозг (None - режим из файла)
        self.data = dict(DEFAULT_CFG)
        if not os.path.exists(CFG_PATH):
            with open(CFG_PATH, "w", encoding="utf-8") as f:
                json.dump(DEFAULT_CFG, f, indent=2, ensure_ascii=False)
        self.reload()

    def reload(self):
        try:
            m = os.path.getmtime(CFG_PATH)
            if m == self.mtime:
                return False
            with open(CFG_PATH, encoding="utf-8") as f:
                new = json.load(f)
            d = dict(DEFAULT_CFG)
            d.update({k: v for k, v in new.items() if k in DEFAULT_CFG})
            if "aim" not in new:             # настройки от прошлой версии: Гас с v6.6 стреляет прицельно
                d["aim"] = d["brawler"] == "gus"
                d["keep_dist"] = 5.0 if d["aim"] else 0.0
            self.raw, self.mtime = d, m
            self.use(self.override)
            return True
        except Exception as e:       # битый JSON от тактика не должен ронять бота
            log(f"config.json не прочитан ({e}), оставляю прежние настройки")
            self.mtime = os.path.getmtime(CFG_PATH) if os.path.exists(CFG_PATH) else 0
            return False

    def use(self, mode):
        """Включить режим (None - вернуться к режиму из файла)."""
        self.override = mode
        d = dict(self.raw)
        d["mode"] = mode or d["mode"]
        for k, mul in MODE_MULT.get(d["mode"], {}).items():
            d[k] = d[k] * mul
        self.data = d

    def __getitem__(self, k):
        return self.data[k]


# ---------------- клавиатура (SendInput, скан-коды) ----------------
user32 = ctypes.windll.user32
SC = {"w": 0x11, "a": 0x1E, "s": 0x1F, "d": 0x20, "space": 0x39, "e": 0x12, "f": 0x21, "q": 0x10, "shift": 0x2A}
SC_IDLE = 0x64                              # F13: ничего не делает (см. Keys.super_self)
VK_F8, VK_F9 = 0x77, 0x78


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD), ("dwFlags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]


class _U(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wt.DWORD), ("u", _U)]


def _send(scan, up):
    flags = 0x0008 | (0x0002 if up else 0)
    inp = INPUT(type=1, u=_U(ki=KEYBDINPUT(0, scan, flags, 0, None)))
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


def _mouse(up):
    """Правая кнопка мыши: в раскладке BlueStacks это прицельный выстрел в сторону курсора."""
    inp = INPUT(type=0, u=_U(mi=MOUSEINPUT(0, 0, 0, 0x0010 if up else 0x0008, 0, None)))
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


class Steady:
    """Свободна ли линия огня - с выдержкой. Ответ карты от кадра к кадру мигает, и бот стрелял в стену в каждый
    «просвет», а заодно то стоял, то шёл. Стреляем, только когда несколько кадров подряд чисто."""
    def __init__(self, up, down):
        self.up, self.down, self.v, self.p, self.t, self.open = up, down, 0.0, None, 0.0, False

    def feed(self, clear, p, now, w):
        if self.p is None or now - self.t > 0.6 or math.hypot(p[0] - self.p[0], p[1] - self.p[1]) / w > 0.06:
            self.v, self.open = 0.0, False                 # другая цель - проверяем заново
        self.p, self.t = p, now
        self.v = min(1.0, self.v + self.up) if clear else max(0.0, self.v - self.down)
        self.open = self.v >= 0.99 or (self.open and self.v > 0.35)
        return self.open


def bar_full(L, default):
    """Длина полной полоски: самая длинная из тех, что видели много раз. Раньше брали просто самую длинную, и одна
    ошибка измерения до конца матча превращала полное здоровье в 78%."""
    L = np.array([x for x in L if x > 0.042])
    if len(L) < 8:
        return default
    n = np.array([(np.abs(L - x) < 0.0015).sum() for x in L])
    return float(np.median(L[np.abs(L - L[n >= max(6, 0.2 * len(L))].max()) < 0.0015])) if (n >= max(6, 0.2 * len(L))).any() else default


class Buttons:
    """Кнопки справа внизу. Супер: синий кружок - не накоплен, оранжевый - готов. Гаджет: зелёный - готов, серый - нет.
    sup / gad / hyp: True - готово, False - нет, None - не видно (тогда играем как раньше, вслепую)."""
    R0, SIDE = 27 / 1920, (0.74, 0.90, 0.72, 0.94)       # радиус кружка и где его искать (доли кадра)

    def __init__(self):
        self.pos, self.sup, self.gad, self.hyp, self.t = None, None, None, None, -9.0

    @staticmethod
    def _hsv(img, x, y, r):
        c = img[max(0, int(y - r)):int(y + r) + 1, max(0, int(x - r)):int(x + r) + 1]
        return cv2.cvtColor(c, cv2.COLOR_BGR2HSV) if c.size else None

    @staticmethod
    def _part(q, h1, h2, s1, v1, s2=255, v2=255):
        return 0.0 if q is None else float(((q[..., 0] >= h1) & (q[..., 0] <= h2) & (q[..., 1] >= s1) & (q[..., 1] <= s2)
                                            & (q[..., 2] >= v1) & (q[..., 2] <= v2)).mean())

    def find(self, img):
        """Синий кружок пустого супера: цвет у него на всех картах один и тот же."""
        h, w = img.shape[:2]
        x1, x2, y1, y2 = int(self.SIDE[0] * w), int(self.SIDE[1] * w), int(self.SIDE[2] * h), int(self.SIDE[3] * h)
        q = cv2.cvtColor(img[y1:y2, x1:x2], cv2.COLOR_BGR2HSV)
        m = cv2.inRange(q, (102, 155, 132), (108, 192, 166))
        r = self.R0 * w
        k = max(3, int(r * 0.5)) | 1
        n, _, S, C = cv2.connectedComponentsWithStats(cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((k, k), np.uint8)))
        for i in range(1, n):
            if all(1.4 * r < v < 2.9 * r for v in S[i][2:4]) and S[i][4] > 0.45 * S[i][2] * S[i][3]:
                self.pos = (x1 + S[i][0] + S[i][2] / 2, y1 + S[i][1] + S[i][3] / 2)
                return True
        return False

    def look(self, img, now):
        w = img.shape[1]
        r = self.R0 * w
        if self.pos is None:
            if now - self.t < 0.3:
                return
            self.t = now
            if not self.find(img):
                return
            fresh = True
        else:
            fresh = False
        x, y = self.pos
        q = self._hsv(img, x, y, 34 / 1920 * w)
        if q is not None and q.shape[0] == q.shape[1]:   # только кольцо вокруг черепа: сам череп белый в обоих случаях
            c = (q.shape[0] - 1) / 2
            yy, xx = np.ogrid[:q.shape[0], :q.shape[1]]
            d = np.hypot(xx - c, yy - c) * 1920 / w
            q = q[(d > 21) & (d < 33)][None]
        blue, orange = self._part(q, 101, 109, 150, 125, 200, 170), self._part(q, 18, 28, 190, 210)
        self.sup = True if orange > 0.6 else False if blue > 0.6 else None
        if fresh and self.sup is not False:      # нашли что-то похожее, но не кружок супера
            self.pos = self.sup = None
            return
        if self.sup is not None:
            self.t = now
        elif now - self.t > 6:                  # кнопки давно не видно - может, окно изменилось: ищем заново
            self.pos = None
        g = self._hsv(img, x + 117 / 1920 * w, y + 102 / 1920 * w, r * 1.3)
        green, grey = self._part(g, 55, 66, 200, 60), self._part(g, 0, 179, 0, 0, 60, 150)
        self.gad = True if green > 0.3 else False if grey > 0.3 or green < 0.05 else None
        p = self._hsv(img, x - 97 / 1920 * w, y + 99 / 1920 * w, r * 0.9)
        self.hyp = self._part(p, 138, 158, 90, 215) > 0.3


class Keys:
    def __init__(self):
        self.held = set()
        self.taps = {"space": 0, "e": 0, "f": 0, "q": 0, "aim": 0}

    def set_move(self, keys):
        for k in self.held - keys:
            _send(SC[k], True)
        for k in keys - self.held:
            _send(SC[k], False)
        self.held = set(keys)

    def tap(self, k):
        _send(SC[k], False)
        time.sleep(0.04)
        _send(SC[k], True)
        self.taps[k] += 1

    def shoot(self, rect, x, y):
        """Прицельный выстрел: курсор в точку окна, щелчок правой кнопкой."""
        aim_at(rect, x, y)
        _mouse(False)
        time.sleep(0.05)
        _mouse(True)
        self.taps["space"] += 1
        self.taps["aim"] += 1

    def super_self(self):
        """Супер без направления (Shift в раскладке - просто нажатие на кнопку супера)."""
        _send(SC["shift"], False)
        time.sleep(0.04)
        _send(SC["shift"], True)
        _send(SC_IDLE, False)            # пять Shift подряд включают в Windows «залипание клавиш» - разбавляем
        _send(SC_IDLE, True)
        self.taps["e"] += 1

    def release_all(self):
        self.set_move(set())


def clean_debug():
    """Удаляем снимки из debug/ (и debug/menus/) - вызывается при старте и в начале каждого матча."""
    removed = 0
    for sub in ("", "menus"):
        d = os.path.join(ROOT, "debug", sub)
        if not os.path.isdir(d):
            continue
        for f in os.listdir(d):
            if f.lower().endswith(".jpg"):
                try:
                    os.remove(os.path.join(d, f))
                    removed += 1
                except OSError:
                    pass
    return removed


def focus_window(hwnd, rect=None):
    """Выводим BlueStacks на передний план, чтобы не надо было кликать по нему руками."""
    try:
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9)                 # SW_RESTORE, если свёрнуто
        kernel32 = ctypes.windll.kernel32
        fg = user32.GetForegroundWindow()
        fg_tid = user32.GetWindowThreadProcessId(fg, None)
        my_tid = kernel32.GetCurrentThreadId()
        user32.AttachThreadInput(fg_tid, my_tid, True)  # «прицепляемся» к активному окну - так Windows разрешает смену фокуса
        user32.keybd_event(0x12, 0, 0, 0)
        user32.keybd_event(0x12, 0, 2, 0)
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
        user32.AttachThreadInput(fg_tid, my_tid, False)
        if user32.GetForegroundWindow() != hwnd and rect:
            # запасной вариант: клик по пустой верхней полосе BlueStacks (там нет игровых кнопок)
            user32.SetCursorPos(int(rect["left"] + rect["width"] * 0.5), int(rect["top"] + 8))
            for flag in (0x0002, 0x0004):
                inp = INPUT(type=0, u=_U(mi=MOUSEINPUT(0, 0, 0, flag, 0, None)))
                user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))
                time.sleep(0.03)
    except Exception:
        pass
    time.sleep(0.1)
    return user32.GetForegroundWindow() == hwnd


def aim_at(rect, x, y):
    """Ставим курсор на цель внутри окна BlueStacks: прицельный супер летит в сторону курсора."""
    user32.SetCursorPos(int(rect["left"] + x), int(rect["top"] + y))
    time.sleep(0.03)


def pressed_once(vk, state={}):
    down = bool(user32.GetAsyncKeyState(vk) & 0x8000)
    was = state.get(vk, False)
    state[vk] = down
    return down and not was


def log(msg):
    line = time.strftime("%H:%M:%S ") + msg
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


# ---------------- зрение: газ и движение камеры ----------------
GAS_W = 320


def gas_points(img, hud_top, me_xy=None, me_excl=0.06, min_blob=60):
    """Координаты пикселей газа (в масштабе полного кадра). Газ - светло-мятные облака.
    Мелкие пятна (эффекты, кольцо под бойцом) отбрасываются, круг вокруг себя - тоже."""
    h, w = img.shape[:2]
    gh = int(h * GAS_W / w)
    small = cv2.resize(img, (GAS_W, gh), interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    m = cv2.inRange(hsv, (45, 65, 165), (63, 145, 240))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    m[: int(gh * hud_top)] = 0
    if me_xy is not None:
        cv2.circle(m, (int(me_xy[0] * GAS_W / w), int(me_xy[1] * GAS_W / w)), int(me_excl * GAS_W), 0, -1)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    keep = np.zeros(n, bool)
    keep[1:] = stats[1:, cv2.CC_STAT_AREA] >= min_blob
    m = np.where(keep[lab], 255, 0).astype(np.uint8)
    ys, xs = np.nonzero(m)
    k = w / GAS_W
    return xs.astype(np.float32) * k, ys.astype(np.float32) * k, m


def gas_ray(gm, w, me, ang, r0, max_d, hud_y):
    """Луч от себя по маске газа: (где начинается газ, сколько идти до чистого места).
    Всё в долях ширины кадра. Край экрана и полоса интерфейса - «не знаем»: ни газ, ни чистое место."""
    H, W = gm.shape
    k = W / w
    c, sn = math.cos(ang), math.sin(ang)
    step = 2.0 / k
    need = 0.03 * w
    r, hit, exit_d, run, run_start = r0 * w, None, None, 0.0, None
    while r <= max_d * w:
        x, y = int((me[0] + c * r) * k), int((me[1] + sn * r) * k)
        if 0 <= x < W and hud_y <= y < H:
            if gm[y, x]:
                if hit is None:
                    hit = r / w
                run, run_start = 0.0, None
            else:
                if run_start is None:
                    run_start = r
                run += step
                if exit_d is None and run >= need:
                    exit_d = (run_start - r0 * w) / w
        r += step
    return (hit if hit is not None else max_d), (exit_d if exit_d is not None else max_d)


# ---------------- подтверждение боя по надписи сверху ----------------
_CYR = str.maketrans("осталнкмерхвуьбцдОСТАЛНКМЕРХВУЬБЦД", "octanhkmepxbyb6udOCTANHKMEPXBYB6UD")
HUD_LEFT = re.compile(r"(oc?ta[nh]?oc|octa|ta[nh]oc|komah|6oiu|6oui|left)")   # «Осталось бойцов/команд» (OCR путает кириллицу с латиницей)
HUD_TIMER = re.compile(r"^\d[:;.]\d\d$")                                       # таймер матча 2:46


class HudWatcher:
    """В фоне читает верх экрана: в бою там «Осталось бойцов: 7» (шоудаун) или таймер (3 на 3).
    В лобби, на итогах и в подборе этого нет - значит, клавиши там не жмём, даже если YOLO видит бойца."""
    def __init__(self):
        self.ok_t = 0.0
        self.frame = None
        self.engine = None
        self.err = None
        self.kind = None                        # "solo" (бойцов) | "duo" (команд) | "timer" (3 на 3)
        self.tpl = None                         # (маска надписи, ширина кадра) - по ней узнаём бой без OCR
        try:
            self.engine = make_ocr()
        except Exception as e:                  # нет OCR - проверка выключается, работаем как раньше
            self.err = str(e)
            return
        threading.Thread(target=self._loop, daemon=True).start()

    @staticmethod
    def _white(img):
        """Белые буквы надписи (фон карты почти никогда не чисто белый). Масштаб - ширина 960."""
        h, w = img.shape[:2]
        roi = cv2.resize(img[:int(0.16 * h), :int(0.45 * w)], None, fx=960 / w, fy=960 / w,
                         interpolation=cv2.INTER_AREA if w > 960 else cv2.INTER_LINEAR)
        return cv2.inRange(roi, (205, 205, 205), (255, 255, 255))

    def quick(self, img):
        """Та же надпись, что прочитал OCR, на том же месте? (доли миллисекунды)"""
        if self.tpl is None or self.tpl[1] != img.shape[1]:
            return False
        t, _, (x, y) = self.tpl
        m = self._white(img)
        m = m[max(0, y - 4):y + t.shape[0] + 4, max(0, x - 4):x + t.shape[1] + 4]
        if m.shape[0] < t.shape[0] or m.shape[1] < t.shape[1] or not m.any():
            return False
        return float(cv2.matchTemplate(m, t, cv2.TM_CCOEFF_NORMED).max()) > 0.7

    def learn(self, img, box, k):
        """Запоминаем слово «Осталось» (левая часть надписи: число справа меняется)."""
        kk = 960 / img.shape[1] / k                      # из координат OCR в масштаб 960
        x1, y1 = int(min(q[0] for q in box) * kk), int(min(q[1] for q in box) * kk)
        x2, y2 = int(max(q[0] for q in box) * kk), int(max(q[1] for q in box) * kk)
        x2 = x1 + int((x2 - x1) * 0.45)
        t = self._white(img)[max(0, y1):y2, max(0, x1):x2]
        if t.size and t.shape[1] > 40 and 0.12 < (t > 0).mean() < 0.8:
            self.tpl = (t.copy(), img.shape[1], (max(0, x1), max(0, y1)))

    def check(self, img):
        h, w = img.shape[:2]
        k = 960 / w * 1.5
        for name, (x1, x2, y1, y2) in (("left", (0, .45, 0, .16)), ("center", (.35, .65, 0, .13))):
            crop = cv2.resize(img[int(y1 * h):int(y2 * h), int(x1 * w):int(x2 * w)], None, fx=k, fy=k)
            r, _ = self.engine(crop)
            for b, t in ((x[0], x[1]) for x in (r or [])):
                tt = t.translate(_CYR).lower().replace(" ", "")
                if name == "left" and HUD_LEFT.search(tt):
                    self.kind = "duo" if re.search(r"k[o0]m", tt) else "solo"
                    self.learn(img, b, k)
                    return True
                if name == "center" and HUD_TIMER.match(t.strip()):
                    self.kind = "timer"
                    return True
        return False

    def _loop(self):
        while True:
            img, self.frame = self.frame, None
            if img is None:
                time.sleep(0.2)
                continue
            try:
                if self.check(img):
                    self.ok_t = time.time()
            except Exception:
                pass
            time.sleep(0.3)


class Grabber:
    """Снимает экран в отдельном потоке. Снимок занимает ~67 мс - больше, чем всё остальное вместе; раньше бот
    ждал его каждый кадр, теперь снимок делается, пока бот думает, и всегда готов самый свежий."""
    def __init__(self, new_sct):
        self.new_sct, self.rect, self.frame, self.err, self.seq, self.got = new_sct, None, None, None, 0, 0
        self.ms = 0.0
        self.cond = threading.Condition()
        # CAPTUREBLT заставляет Windows ждать перерисовку рабочего стола; для окна игры он не нужен
        for name in ("mss.windows", "mss.windows.gdi"):
            m = sys.modules.get(name)
            if m is not None and hasattr(m, "CAPTUREBLT"):
                m.CAPTUREBLT = 0
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        sct = None
        while True:
            rect = self.rect
            if rect is None:
                time.sleep(0.01)
                continue
            t0 = time.perf_counter()
            try:
                if sct is None:
                    sct = self.new_sct()
                img = np.ascontiguousarray(np.asarray(sct.grab(rect))[:, :, :3])
                if not img[::16, ::16].any():
                    raise RuntimeError("экран чёрный")
                err = None
            except Exception as e:
                img, err = None, e
                try:
                    sct.close()
                except Exception:
                    pass
                sct = None
            self.ms = 0.9 * self.ms + 0.1 * (time.perf_counter() - t0) * 1000
            with self.cond:
                self.frame, self.err, self.seq = img, err, self.seq + 1
                self.cond.notify_all()
            time.sleep(0.5 if err else max(0.002, 0.028 - (time.perf_counter() - t0)))     # не чаще ~35 раз в секунду

    def get(self, rect, timeout=2.0):
        """Самый свежий кадр, которого ещё не видели. Ошибка съёмки - исключение."""
        if rect != self.rect:                     # окно подвинули - старый кадр не годится
            with self.cond:
                self.rect, self.got = dict(rect), self.seq + (1 if self.rect else 0)
        with self.cond:
            if not self.cond.wait_for(lambda: self.seq > self.got, timeout):
                raise RuntimeError("снимок экрана не приходит")
            self.got = self.seq
            if self.err is not None:
                raise self.err
            return self.frame


class Prof:
    """На что уходит время кадра. Раз в 30 с - строка в лог."""
    def __init__(self):
        self.sum, self.n, self.t, self.last_log = {}, 0, 0.0, time.time()
        self.text = ""
        self.grab = None

    def start(self):
        self.t = time.perf_counter()

    def lap(self, name):
        t = time.perf_counter()
        self.sum[name] = self.sum.get(name, 0.0) + t - self.t
        self.t = t

    def frame(self):
        self.n += 1
        if time.time() - self.last_log > 30 and self.n >= 5:
            total = sum(self.sum.values()) / self.n * 1000
            self.text = f"кадр {total:.0f} мс: " + ", ".join(
                f"{k} {v / self.n * 1000:.0f}" for k, v in sorted(self.sum.items(), key=lambda q: -q[1]))
            log("СКОРОСТЬ " + self.text + (f" (снимок в фоне {self.grab():.0f})" if self.grab else ""))
            self.sum, self.n, self.last_log = {}, 0, time.time()


def windows_boost(keep_awake):
    """Windows 11 замедляет фоновые процессы без активного окна - просим этого не делать.
    keep_awake: пока процесс жив, не гасить экран и не засыпать (при выходе бота всё возвращается само)."""
    try:
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.GetCurrentProcess.restype = wt.HANDLE
        me = k32.GetCurrentProcess()
        k32.SetPriorityClass.argtypes = [wt.HANDLE, wt.DWORD]
        k32.SetPriorityClass(me, 0x00008000)                       # выше обычного

        class Throttle(ctypes.Structure):
            _fields_ = [("Version", wt.ULONG), ("ControlMask", wt.ULONG), ("StateMask", wt.ULONG)]
        st = Throttle(1, 0x1, 0)                                    # EXECUTION_SPEED: не замедлять
        k32.SetProcessInformation.argtypes = [wt.HANDLE, ctypes.c_int, ctypes.c_void_p, wt.DWORD]
        k32.SetProcessInformation(me, 4, ctypes.byref(st), ctypes.sizeof(st))
        if keep_awake:
            k32.SetThreadExecutionState.argtypes = [wt.DWORD]
            k32.SetThreadExecutionState(0x80000000 | 0x1 | 0x2)     # не спать, экран не гасить

        class Power(ctypes.Structure):
            _fields_ = [("ac", ctypes.c_ubyte), ("flag", ctypes.c_ubyte), ("pct", ctypes.c_ubyte),
                        ("saver", ctypes.c_ubyte), ("left", wt.DWORD), ("full", wt.DWORD)]
        pw = Power()
        if k32.GetSystemPowerStatus(ctypes.byref(pw)) and pw.ac == 0:
            log("Ноутбук работает от батареи - видеокарта и процессор замедлены. Подключи зарядку")
    except Exception as e:
        log(f"Настройка скорости Windows не удалась: {e}")


def battle_gate(battle_ok, me_seen, now, hud_fresh, hud_strict):
    """Мы в бою? me_seen = [(t, виден ли свой боец)]. -> (в бою, боец виден, но надписи боя нет)
    Обычно: боец виден в 60% кадров за 1.5 с (минимум 4 кадра). Если кадров мало (1-3 в секунду) - смотрим
    3 с и хватает двух кадров с бойцом, но надпись «Осталось ...» должна быть прочитана только что."""
    win = [v for t, v in me_seen if now - t < 1.5]
    if len(win) >= 4:
        frac = sum(win) / len(win)
        if not battle_ok and frac >= 0.6:
            return (True, False) if hud_fresh else (False, True)
        return battle_ok and frac >= 0.2, False
    win = [v for t, v in me_seen if now - t < 3.0]
    if len(win) < 3:
        return battle_ok, False
    if not battle_ok and sum(win) >= 2:
        return (True, False) if hud_strict else (False, not hud_fresh)
    return battle_ok and sum(win) > 0, False


def ang_diff(a, b):
    return abs((a - b + math.pi) % (2 * math.pi) - math.pi)


class BoxGuard:
    """Следит, падает ли здоровье ящика, пока мы его бьём. Не падает - между нами стена, меняем сторону.
    Ящики помним в координатах карты 60 с вместе со сторонами, с которых они не пробиваются."""
    MAX_TRIES = 4

    def __init__(self):
        self.items = []
        self.cur = None

    def shift(self, dx, dy):
        for it in self.items:
            it["x"] += dx
            it["y"] += dy

    def pick(self, x, y, w, now):
        """Запись про этот ящик (новая, если такого ещё не видели)."""
        self.items = [i for i in self.items if now - i["t"] < 60]
        it = min(self.items, key=lambda i: math.hypot(i["x"] - x, i["y"] - y), default=None)
        if it is None or math.hypot(it["x"] - x, it["y"] - y) / w > 0.05:
            it = {"bad": [], "tries": 0, "goal": None, "until": 0.0, "fire": 0.0, "ref": None, "hp": [], "good": False}
            self.items.append(it)
        it["x"], it["y"], it["t"] = x, y, now
        if it is not self.cur:
            it["fire"], it["hp"], it["ref"] = 0.0, [], None
            self.cur = it
        return it

    @staticmethod
    def feed(it, ratio, firing, dt, patience):
        """ratio - длина полоски (None - не видно). True - стреляем впустую."""
        if ratio is not None:
            it["hp"] = (it["hp"] + [ratio])[-3:]
            if len(it["hp"]) == 3:
                m = sorted(it["hp"])[1]
                if it["ref"] is None or m > it["ref"]:
                    it["ref"] = m
                elif m < it["ref"] * 0.88:            # здоровье упало - попадаем
                    it["ref"], it["fire"], it["good"] = m, 0.0, True
        if firing:
            it["fire"] += dt
        # полоску не видно (закрыта, вспышки) - ждём дольше: живой ящик под огнём столько не держится
        return it["fire"] > (patience if it["ref"] is not None else max(8.0, 2 * patience))

    def flank(self, it, me, w, radius, now, bad_point, cost_point):
        """Не пробивается отсюда: выбираем точку с другой стороны ящика. False - стороны кончились."""
        it["bad"].append(math.atan2(me[1] - it["y"], me[0] - it["x"]))
        it["tries"] += 1
        it["fire"], it["hp"], it["ref"], it["goal"] = 0.0, [], None, None
        if it["tries"] > self.MAX_TRIES:
            return False
        here, best, best_c = it["bad"][-1], None, 1e9
        for k in range(16):
            a = k * math.pi / 8
            if min(ang_diff(a, b) for b in it["bad"]) < math.radians(50):
                continue
            x, y = it["x"] + math.cos(a) * radius * w, it["y"] + math.sin(a) * radius * w
            if bad_point(x, y):
                continue
            c = ang_diff(a, here) / math.pi + cost_point(x, y, it["x"], it["y"])
            if c < best_c:
                best, best_c = a, c
        if best is None:
            return False
        it["goal"], it["until"] = best, now + 4.0
        return True

    @staticmethod
    def flank_step(it, me, w, radius, now):
        """Куда идти, чтобы сменить сторону. None - пришли (или не смогли), можно снова стрелять."""
        if it["goal"] is None:
            return None
        x, y = it["x"] + math.cos(it["goal"]) * radius * w, it["y"] + math.sin(it["goal"]) * radius * w
        d = math.hypot(x - me[0], y - me[1]) / w
        if d < 0.025:
            it["goal"] = None
            return None
        if now > it["until"]:                         # не дошли за 4 с - с той стороны не подойти
            it["bad"].append(it["goal"])
            it["goal"] = None
            return None
        # идём по дуге вокруг ящика, а не сквозь него
        a_me = math.atan2(me[1] - it["y"], me[0] - it["x"])
        turn = (it["goal"] - a_me + math.pi) % (2 * math.pi) - math.pi
        if abs(turn) > math.radians(50):
            a = a_me + math.copysign(math.radians(45), turn)
            r = radius * 1.15
            x, y = it["x"] + math.cos(a) * r * w, it["y"] + math.sin(a) * r * w
        return x, y


class CameraMotion:
    """Сдвиг карты между кадрами. Камера держит бойца в центре, поэтому движение бойца ~ сдвиг карты.
    Следим за ~140 заметными точками карты и берём самую большую группу, сдвинувшуюся одинаково: бойцы и
    снаряды движутся по-своему и не мешают. Прежний способ (фазовая корреляция всего кадра) на настоящих
    кадрах показывал только ~64% сдвига: мешали неподвижные кнопки. Бот думал, что упёрся, хотя шёл."""
    def __init__(self):
        self.prev = None
        self.pts = None

    def update(self, img, hud_top, skip=()):
        """skip - рамки бойцов на прошлом кадре: на них точки не ставим."""
        h, w = img.shape[:2]
        k = 480 / w
        g = cv2.cvtColor(cv2.resize(img, (480, int(h * k)), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        H, W = g.shape
        shift = None                       # None = сдвиг не удалось надёжно измерить
        if self.prev is not None and self.prev.shape == g.shape and self.pts is not None and len(self.pts) >= 8:
            q, st, _ = cv2.calcOpticalFlowPyrLK(self.prev, g, self.pts, None, winSize=(15, 15), maxLevel=2,
                                                criteria=(3, 12, 0.03))
            d = (q - self.pts).reshape(-1, 2)[st.ravel() == 1]
            if len(d) >= 8:
                same = np.abs(d[:, None] - d[None]).max(axis=2) < 0.6
                grp = d[same[int(same.sum(axis=1).argmax())]]
                if len(grp) >= max(6, 0.25 * len(d)):
                    shift = tuple(float(v) / k for v in np.median(grp, axis=0))
        m = np.full((H, W), 255, np.uint8)       # интерфейс и бойцы неподвижны на экране - не по ним мерить
        m[:int(H * hud_top)] = 0
        m[int(H * 0.72):, :int(W * 0.18)] = 0
        m[int(H * 0.62):, int(W * 0.68):] = 0
        m[int(H * 0.33):int(H * 0.66), int(W * 0.44):int(W * 0.56)] = 0
        for x1, y1, x2, y2 in skip:
            m[max(0, int(y1 * k) - 8):int(y2 * k) + 3, max(0, int(x1 * k) - 6):int(x2 * k) + 7] = 0
        self.pts = cv2.goodFeaturesToTrack(g, 140, 0.01, 9, mask=m, blockSize=5)
        self.prev = g
        return shift


def my_hp_bar(img, box, color="green"):
    """Зелёная полоска здоровья над своим бойцом -> (длина_пикс, (x, y)) или None.
    Полоска: несколько строк подряд, где самый длинный зелёный отрезок начинается в одной точке
    (левый край полоски чуть левее центра бойца) и почти одной длины. Ник так ровно не выстраивается."""
    h, w = img.shape[:2]
    x1, y1, x2, y2 = box
    cx, bh = (x1 + x2) / 2, y2 - y1
    rx1, rx2 = int(max(0, cx - 0.07 * w)), int(min(w, cx + 0.07 * w))
    ry1, ry2 = int(max(0, y1 - 0.05 * h)), int(min(h, y1 + 0.6 * bh))
    roi = img[ry1:ry2, rx1:rx2]
    if roi.size == 0:
        return None
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    if color == "green":
        g = cv2.inRange(hsv, (24, 110, 130), (80, 255, 255)) > 0
    elif color == "blue":                   # полоска союзника
        g = cv2.inRange(hsv, (88, 110, 150), (108, 255, 255)) > 0
    else:                                   # красная полоска врага
        g = (cv2.inRange(hsv, (0, 130, 130), (7, 255, 255)) > 0) | (cv2.inRange(hsv, (172, 130, 130), (180, 255, 255)) > 0)
    g = g.astype(np.int8)
    d = np.diff(np.pad(g, ((0, 0), (1, 1))), axis=1)
    runs = []
    for r in range(g.shape[0]):
        st, en = np.nonzero(d[r] == 1)[0], np.nonzero(d[r] == -1)[0]
        if len(st):
            L = en - st
            i = int(L.argmax())
            runs.append((int(st[i]) + rx1, int(L[i])))
        else:
            runs.append((0, 0))
    min_rows = max(3, int(0.005 * h))
    left_lo, left_hi = cx - 0.05 * w, cx - 0.005 * w
    groups, cur = [], []
    for r, (s, L) in enumerate(runs):
        ok = 0.004 * w <= L <= 0.07 * w and left_lo <= s <= left_hi
        if ok and cur and abs(s - cur[-1][1]) <= 3 and abs(L - cur[-1][2]) <= max(3, 0.15 * L):
            cur.append((r, s, L))
        else:
            if len(cur) >= min_rows:
                groups.append(cur)
            cur = [(r, s, L)] if ok else []
    if len(cur) >= min_rows:
        groups.append(cur)
    if not groups:
        return None
    gb = max(groups, key=lambda g: len(g) * np.median([x[2] for x in g]))
    L = int(np.median([x[2] for x in gb]))
    return L, (gb[0][1], ry1 + gb[len(gb) // 2][0])


def bar_hidden(img, bar):
    """Сколько пикселей в начале своей полоски закрыл значок щита (в начале матча и под щитом игра рисует его поверх
    левого края). Без поправки полное здоровье читалось как 78%, и бот думал, что его бьют. Край берём по патронам."""
    L, (x, y) = bar
    w = img.shape[1]
    c = img[max(0, y - int(0.0073 * w)):y + int(0.0078 * w), max(0, x - int(0.0135 * w)):x + 1]
    if c.size == 0:
        return 0
    hsv = cv2.cvtColor(c, cv2.COLOR_BGR2HSV)
    if not 0.13 < float(((hsv[..., 1] < 70) & (hsv[..., 2] > 190)).mean()) < 0.7:
        return 0                                           # белого щитка слева нет
    x0 = max(0, x - int(0.016 * w))
    c = img[y + int(0.006 * w):y + int(0.0135 * w), x0:x + int(0.02 * w)]
    if c.size:
        run, n = 0, (cv2.inRange(cv2.cvtColor(c, cv2.COLOR_BGR2HSV), (6, 150, 170), (20, 255, 255)) > 0).sum(axis=0) >= max(2, 0.0015 * w)
        for i, v in enumerate(n):
            run = run + 1 if v else 0
            if run >= max(4, int(0.004 * w)):
                d = x - (x0 + i - run + 1)
                if 0.0035 * w <= d <= 0.008 * w:
                    return int(d)
                if abs(d) < 0.003 * w:
                    return 0                               # патроны начинаются там же, где полоска: щитка нет
                break
    return int(0.0058 * w)


class Fakes:
    """Ложные «враги»: нейросеть принимает за бойца кусок карты (красный забор, игрушку). Проверяем делом: стреляем несколько
    секунд, а он стоит как вкопанный и здоровье не убывает - значит, это не враг. Место запоминаем и больше туда не бьём."""
    WAIT, SHOTS, HOLD = 3.2, 7, 60.0

    def __init__(self):
        self.spots, self.cur = [], None

    def is_fake(self, p, now, w):
        self.spots = [s for s in self.spots if now < s[2]]
        return any(math.hypot(p[0] - s[0], p[1] - s[1]) / w < 0.022 for s in self.spots)

    @staticmethod
    def save(img, box):
        """Чистый кадр с призраком - на нём потом доучим нейросеть (не больше 40 штук)."""
        try:
            d = os.path.join(ROOT, "debug", "fakes")
            os.makedirs(d, exist_ok=True)
            if len(os.listdir(d)) < 40:
                cv2.imwrite(os.path.join(d, time.strftime("%m%d_%H%M%S_") + "_".join(str(int(v)) for v in box) + ".jpg"), img)
        except OSError:
            pass

    @staticmethod
    def digits(img, box):
        """Над полоской врага игра пишет белыми цифрами его здоровье. У забора цифр нет. (Подсказка: видно их не всегда.)"""
        h, w = img.shape[:2]
        bar = my_hp_bar(img, box, "red")
        if not bar:
            return False
        x, y = bar[1]
        c = img[max(0, int(y - 0.024 * h)):int(y + 0.002 * h), max(0, int(x - 0.002 * w)):int(x + 0.04 * w)]
        return bool(c.size) and float((c.min(axis=2) > 200).mean()) > 0.04

    def shot(self, p, hp, now, w, digits=True):
        """Выстрелили по врагу в точке карты p с долей здоровья hp. -> True: только что поняли, что это не враг."""
        c = self.cur
        if c is None or now - c["last"] > 1.5 or math.hypot(p[0] - c["p"][0], p[1] - c["p"][1]) / w > 0.014 \
                or (hp is not None and c["hp"] is not None and hp < c["hp"] - (0.08 if c["digits"] or digits else 0.2)):
            self.cur = {"p": p, "hp": hp, "t": now, "last": now, "n": 1, "digits": digits}
            return False
        c["n"], c["last"], c["digits"] = c["n"] + 1, now, c["digits"] or digits
        if c["hp"] is None:
            c["hp"] = hp
        k = 1.0 if c["digits"] else 0.45             # цифр над головой не видели ни разу - ждём меньше
        if c["n"] >= self.SHOTS * k and now - c["t"] >= self.WAIT * k:
            self.spots.append((*c["p"], now + (4.0 if c["digits"] else self.HOLD)))      # были цифры - может, настоящий, но за углом
            self.cur = None
            return True
        return False


class Foes:
    """Враги, их здоровье и выбранная цель. Помнит раненого, даже когда его полоску не видно: полоску короче 10% не
    разглядеть, и раньше враг с 200 HP считался почти здоровым - бот бросал его ради соседа."""
    LOW = 0.35

    def __init__(self):
        self.items, self.cur, self.rival = [], None, None

    def shift(self, dx, dy):
        for t in self.items:
            t["x"] += dx; t["y"] += dy

    def feed(self, seen, now, w):
        """seen - [(враг, доля полоски или None)] этого кадра. Координаты экранные, сдвиг камеры уже учтён."""
        free = [t for t in self.items if now - t["t"] < 3.0]
        self.items = []
        pairs = sorted(((math.hypot(center(d)[0] - t["x"], center(d)[1] - t["y"]) / w, i, k)
                        for i, (d, _) in enumerate(seen) for k, t in enumerate(free)), key=lambda p: p[0])
        used_i, used_k = {}, set()
        for q, i, k in pairs:                              # сначала самые близкие пары: соседей не путаем
            t, v = free[k], seen[i][1]
            gap = now - t["t"]
            if gap > 0.4 and v is not None and t["hp"] is not None and v > t["hp"] + 0.25:
                continue                                   # пропадал раненый, а этот здоров - это другой
            if q < 0.05 + 0.07 * min(2.0, gap) and i not in used_i and k not in used_k:
                used_i[i] = free[k]; used_k.add(k)
        for i, (d, v) in enumerate(seen):
            t = used_i.get(i) or {"hp": None, "hp_t": 0.0, "v": []}
            t.update(x=center(d)[0], y=center(d)[1], t=now, d=d)
            if v is not None:
                t["v"].append((now, v))
            t["v"] = [q for q in t["v"] if now - q[0] < 0.7]
            if len(t["v"]) >= 2:
                t["hp"], t["hp_t"] = float(np.median([q[1] for q in t["v"]])), now
            self.items.append(t)
        self.items += [t for k, t in enumerate(free) if k not in used_k]
        if self.cur is not None and not any(t is self.cur for t in self.items):
            self.cur = None

    def of(self, d):
        return next((t for t in self.items if t["d"] is d), None)

    def hp(self, d, now):
        t = self.of(d)
        return t["hp"] if t and t["hp"] is not None and now - t["hp_t"] < 5.0 else None

    def choose(self, cand, now, w, R, dist, weight, bonus=lambda d: 0.0):
        """Кого бьём. Выбрали - держимся: меняем, только если другой заметно выгоднее не один кадр. Раненого в
        досягаемости не бросаем совсем, пока другой не подошёл вплотную или не ранен ещё сильнее."""
        def hp_(d):
            v = self.hp(d, now)
            return 0.7 if v is None else v

        def score(d):
            return dist(d) / R + weight * hp_(d) - bonus(d) - (0.7 if hp_(d) <= self.LOW and dist(d) < 1.25 * R else 0.0)
        best = min(cand, key=score)
        cur = self.cur
        if cur is not None and now - cur["t"] < 0.5 and not any(d is cur["d"] for d in cand):
            if cur["hp"] is not None and cur["hp"] <= 0.5 and now - cur["t"] > 0:
                d = cur["d"]                               # рамку сдвигаем вместе с картой
                sx, sy = cur["x"] - center(d)[0], cur["y"] - center(d)[1]
                cur["d"] = (d[0], d[1], d[2] + sx, d[3] + sy, d[4] + sx, d[5] + sy)
                return cur["d"]                            # раненый мигнул на пару кадров - ждём его, а не хватаем другого
            cur = None
        elif cur is not None and now - cur["t"] >= 0.5:
            cur = None
        if cur is None or best is cur["d"]:
            self.cur, self.rival = self.of(best), None
            return best
        d0, h0, h1 = cur["d"], hp_(cur["d"]), hp_(best)
        close = dist(best) < 0.08 and dist(d0) > 0.14
        if h0 <= self.LOW and dist(d0) < 1.25 * R:
            want = (h1 < h0 - 0.08 and dist(best) <= dist(d0) + 0.03) or (close and h0 > 0.2)
        else:
            want = close or score(best) < score(d0) - 0.45
        if not want:
            self.rival = None
            return d0
        t = self.of(best)
        if self.rival is None or self.rival[0] is not t:
            self.rival = (t, now)
        if now - self.rival[1] < 0.35:
            return d0
        self.cur, self.rival = t, None
        return best


class BoxGoal:
    """Ящик, который решили сломать: место на карте помним, пока его не доломаем (или не выяснится, что его нет)."""
    def __init__(self):
        self.p = None

    def set(self, p, now):
        if self.p is None:
            self.go_t = self.call_t = now
            self.go_d, self.hits, self.hit_t = 9.0, 0, 0.0
        self.p, self.seen = p, now

    def drop(self):
        self.p = None

    def near(self, p, w):
        return self.p is not None and math.hypot(p[0] - self.p[0], p[1] - self.p[1]) / w < 0.045

    def started(self, now):
        return self.p is not None and self.hits > 0 and now - self.hit_t < 5

    def lost(self, visible, now):
        """Его уже нет: место видно, а ящика нет, или слишком давно не видели."""
        return self.p is not None and now - self.seen > (0.9 if visible else 8.0)

    def stuck(self, d, now):
        """Идём, а ближе не становимся и попаданий нет -> True (не дойти). Время драк не считаем."""
        if now - self.call_t > 0.5:
            self.go_t += now - self.call_t
        self.call_t = now
        if d < self.go_d - 0.012 or now - self.hit_t < 3:
            self.go_d, self.go_t = min(d, self.go_d), now
        return now - self.go_t > 7


def iou(a, b):
    """Перекрытие двух рамок (x1, y1, x2, y2): 0 - не касаются, 1 - совпадают."""
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def center(d):
    return (d[2] + d[4]) / 2, (d[3] + d[5]) / 2


def norm(v):
    n = math.hypot(*v)
    return (v[0] / n, v[1] / n) if n > 1e-6 else (0.0, 0.0)


def main():
    open(LOG, "w").close()
    cfg = Config()
    hwnd, title = find_bluestacks()
    if hwnd is None:
        log("Не нашёл окно BlueStacks")
        return
    log(f"Версия {__doc__.split('(')[0].split('bot')[-1].strip()}, окно: {title}. Бот стартует сам. F8 - пауза, F9 - выход. Режим: {cfg['mode']}")

    windows_boost(cfg["keep_awake"])
    try:
        import torch
        torch.set_num_threads(2)             # считает видеокарта, лишние потоки только мешают эмулятору
    except Exception:
        pass
    model = YOLO(MODEL)
    names = model.names
    new_sct = lambda: mss.MSS() if hasattr(mss, "MSS") else mss.mss()
    eyes = Grabber(new_sct)
    prof = Prof()
    prof.grab = lambda: eyes.ms
    last_frame_t = time.time()               # когда последний раз получили картинку экрана
    guard = BoxGuard()                       # бьём ящик или стену перед ним?
    trail = []                               # [x, y, t] - где мы недавно шли (на экране): там точно пол
    grab_fail = None                         # с какого момента экран не снимается
    keys = Keys()
    cam = CameraMotion()
    me_at, legs = None, 0.0                  # где видели себя последний раз (мир, t); от центра рамки до ног
    movable = []                             # рамки бойцов на прошлом кадре
    cv2.namedWindow("bot", cv2.WINDOW_NORMAL)
    cv2.moveWindow("bot", 0, 0)
    cv2.imshow("bot", np.zeros((90, 640, 3), np.uint8))
    cv2.waitKey(1)
    time.sleep(0.3)
    log("BlueStacks на переднем плане" if focus_window(hwnd, client_rect(hwnd)) else
        "Не удалось вывести BlueStacks вперёд - кликни по нему один раз")
    focus_tries = 0
    if cfg["debug_shots"] != "keep":
        n = clean_debug()
        if n:
            log(f"Удалил старые снимки отладки: {n} шт.")
    nav = MenuNavigator(log) if cfg["auto_menus"] else None
    if nav:
        nav.save_shots = cfg["debug_shots"] != "off"
        nav.brawler_fn = lambda: cfg["brawler"]

        def press_ready():
            """Командное лобби: F в раскладке BlueStacks нажимает «ГОТОВО». Только если BlueStacks впереди."""
            if user32.GetForegroundWindow() != hwnd:
                focus_window(hwnd, client_rect(hwnd))
            if user32.GetForegroundWindow() != hwnd:
                return False
            keys.tap("f")
            return True
        nav.ready_fn = press_ready
    last_any_det = time.time()
    matches_done = 0
    me_seen = []             # (t, виден ли свой боец)
    battle_ok = False
    battle_lost_since = time.time()
    hudw = HudWatcher() if cfg["hud_gate"] else None
    if hudw and hudw.engine is None:
        log(f"Нет OCR ({hudw.err}) - бой определяю только по своему бойцу")
        hudw = None
    try:                     # читаем здоровье той же OCR, что и надпись боя
        hpr = HpReader(hudw.engine if hudw else make_ocr())
    except Exception:
        hpr = HpReader(None)
    if hpr.rec is None:
        log("Число здоровья прочитать нечем - сужу только по полоске")
    critical = False         # здоровья совсем мало: отходим и лечимся
    critical_t, critical_off = 0.0, 0.0
    hp_num = None            # здоровье числом
    last_hud_feed = 0.0
    last_hud_warn = 0.0
    if nav:
        nav.kind_fn = lambda: hudw.kind if hudw else None
        nav.battle_slow_fn = lambda: (hudw is not None and time.time() - hudw.ok_t < 1.5
                                      and time.time() - last.get("me_t", 0) < 1.0)

    paused = False
    last = {"fire": 0, "super": 0, "gadget": 0, "hyper": 0, "status": 0, "cfg": 0}
    pilot = None             # nav.Nav - карта, маршрут и выбор клавиш (создаём, когда узнаем размер окна)
    movers = Movers()        # скорости врагов - для прыжка Эль Примо
    orbit = [1, 0.0]         # [сторона, до какого времени] - куда кружим вокруг врага
    kiting = chasing = finish = False # дальник: отходим от врага / подходим на выстрел
    btn, box_wall, fakes = Buttons(), None, Fakes()
    ammo = [3.0, 0.0]        # [патронов по нашему счёту, когда считали] - для прицельной стрельбы
    probes = 0               # сколько пробных выстрелов было в этом матче (не больше двух)
    probe = None             # пробный выстрел сквозь непонятную преграду: (когда смотреть, цвет, здоровье врага, мир x, y)
    wall_since = None        # с какого времени линия до врага закрыта
    lock = None              # [мир x, мир y, t] - враг, которого выбрали: не перескакиваем с одного на другого
    hide_fight = 0.0         # прячемся, но подошёл враг: дерёмся хотя бы до этого времени
    box_near = False         # уже подошли к ящику вплотную
    following = False        # догоняем союзника
    ghosts = {"enemy": [], "box": []}      # цели, которые модель потеряла на миг: (рамка, мир x, мир y, t)
    clinch = False           # враг вплотную: просто бьём, а не бегаем вокруг него
    om = ObstacleMap()
    foes = Foes()            # враги, их здоровье и тот, кого бьём
    goal = BoxGoal()         # ящик, который решили доломать
    engaged = 0.0            # до какого времени враг важнее начатого ящика
    motion = []              # (t, cam_dx, cam_dy, me_x, me_y, moving)
    no_me_since = None
    box_track = None         # [x, y, t] - последний ящик, который ломали
    cubes = Cubes()          # кубики усиления, которые видели
    pickup = None            # [x, y, until] - туда выпал кубок силы
    hp_hist = []             # (t, доля здоровья)
    hp_full = None
    bar_seen = deque(maxlen=400)      # длины своей полоски за матч
    line_enemy, line_box = Steady(0.5, 0.45), Steady(0.27, 0.45)      # врагу хватит 2 чистых кадров, ящику нужно 4
    alarm = [0.0, None]      # бьют, а врага не видно: [до какого времени уходить, от какого места (мир)]
    cube_ok_t = 0.0          # до какого времени не бросаем решение идти за кубиком
    retreat_until = 0
    low_hp_since = None      # с какого момента здоровье ниже порога отступления
    escaping = False         # уходим из газа (с запасом, а не до самой границы)
    ignore = []              # [x, y, до_когда] - цели, к которым не смогли подойти
    prog = None              # [x, y, лучшее_расстояние, когда_было, [(t, x, y) где были]] - продвигаемся ли к цели
    last_enemy = None        # [x, y, t] - где последний раз видели врага
    ally_track = None        # [x, y, t] - где последний раз видели союзника
    prev_allies = []
    last_act = time.time()   # когда последний раз что-то делали (двигались / жали кнопки)
    prev_enemies, prev_boxes = [], []
    match = None             # статистика текущего матча
    mind = None              # brain.Brain - выбирает тактику по опыту
    think_t = 0.0            # когда думали последний раз
    bush_goal = None         # куда бежим прятаться
    advice = {}              # подсказка командира (advice.json)
    frames, t_fps, fps = 0, time.time(), 0.0

    if nav:
        nav.battle_fn = lambda: battle_ok
        nav.run_forever(lambda: (not paused and not battle_ok and time.time() - battle_lost_since > 2.5
                                 and time.time() - last_frame_t < 5       # экран не виден - играть не сможем
                                 and not (cfg["max_matches"] and matches_done >= cfg["max_matches"])))

    while True:
        if pressed_once(VK_F9):
            log("F9 - выход")
            break
        if pressed_once(VK_F8):
            paused = not paused
            log("ПАУЗА" if paused else "ПРОДОЛЖАЮ")
        now = time.time()
        if now - last["cfg"] > 1.0:
            last["cfg"] = now
            if cfg.reload() and cfg.mtime:
                log(f"config.json перечитан, режим: {cfg['mode']}")

        rect = client_rect(hwnd)
        if rect["width"] < 100:
            keys.release_all()
            time.sleep(0.2)
            continue
        prof.lap("прочее") if prof.t else prof.start()
        try:
            img = eyes.get(rect)
        except Exception as e:               # экран заблокирован, гаснет, сон - ждём, а не падаем
            keys.release_all()
            if grab_fail is None:
                grab_fail = now
                battle_ok = False
                log(f"Не вижу экран ({str(e)[:80]}). Жду: разблокируй компьютер, бот продолжит сам")
            time.sleep(1.0)
            continue
        if grab_fail is not None:
            log(f"Экран снова видно (не было {now - grab_fail:.0f} с) - продолжаю")
            grab_fail = None
            prog, motion, cam.prev = None, [], None      # пауза - не «топтание на месте»
            focus_window(hwnd, rect)
        last_frame_t = now
        prof.lap("ждал кадр")
        h, w = img.shape[:2]
        hud = cfg["hud_top"]
        cam_shift = cam.update(img, hud, skip=movable)          # сдвиг карты с прошлого кадра (или None)
        cam_ok = cam_shift is not None
        cdx, cdy = cam_shift if cam_ok else (0.0, 0.0)
        if pilot is None or pilot.w != w:
            pilot = Nav(w)
        pilot.shift(cdx, cdy)
        prof.lap("камера")
        r = model.predict(img, imgsz=960, conf=cfg["conf"], device=0, verbose=False)[0]
        found = list(zip(r.boxes.xyxy.cpu().numpy(), r.boxes.cls.cpu().numpy(), r.boxes.conf.cpu().numpy()))
        prof.lap("нейросеть")

        dets = []
        for b, c, s in found:
            x1, y1, x2, y2 = map(float, b)
            if (y1 + y2) / 2 < hud * h:
                continue
            dets.append((names[int(c)], float(s), x1, y1, x2, y2))

        movable = [d[2:6] for d in dets if d[0] not in ("box", "cube")]

        mes = sorted([d for d in dets if d[0] == "me"], key=lambda d: -d[1])
        enemies = [d for d in dets if d[0] == "enemy"]
        boxes = [d for d in dets if d[0] == "box"]
        allies = [d for d in dets if d[0] == "ally"]

        # --- кто я ---
        fallback = (w / 2, h * 0.55)        # камера держит бойца примерно тут
        if me_at and now - me_at[2] < 0.6:  # только что видели - значит, там и стоим (у края карты это не центр)
            fallback = pilot.screen(me_at[:2])
        if mes:
            mx, my = center(mes[0])
            no_me_since = None
            me_at = [*pilot.world((mx, my)), now]
        else:
            # «враг» прямо в точке, где должен быть я, - скорее всего это я
            near_c = [d for d in enemies if math.hypot(center(d)[0] - fallback[0], center(d)[1] - fallback[1]) / w < 0.06]
            if near_c:
                mx, my = center(near_c[0])
                enemies = [d for d in enemies if d is not near_c[0]]
                no_me_since = None
            else:
                mx, my = fallback
                no_me_since = no_me_since or now
        if mes:
            # «враг» - это мы сами, только если его рамка почти совпадает с нашей. Раньше отбрасывали всех
            # ближе self_enemy_dist по центру - и враг вплотную (ближний бой!) пропадал, бот его не бил
            enemies = [d for d in enemies if iou(d[2:6], mes[0][2:6]) < 0.7
                       and math.hypot(center(d)[0] - mx, center(d)[1] - my) / w > 0.012]
        else:
            enemies = [d for d in enemies if math.hypot(center(d)[0] - mx, center(d)[1] - my) / w > cfg["self_enemy_dist"]]

        # в одиночном столкновении союзников не бывает: модель перепутала. С красной полоской - это враг,
        # остальное не считаем никем (раньше бот шёл за таким «союзником» и не бил его)
        if hudw and hudw.kind == "solo" and allies:
            enemies += [("enemy", *d[1:]) for d in allies if d[1] >= 0.5 and my_hp_bar(img, d[2:6], "red")
                        and not any(iou(d[2:6], e[2:6]) > 0.4 for e in enemies)]
            allies, ally_track = [], None

        # --- подтверждение целей: была рядом в прошлом кадре (с учётом сдвига карты) ---
        def confirmed(d, prev, min_conf):
            x, y = center(d)
            return d[1] >= min_conf and any(
                math.hypot(x - (px + cdx), y - (py + cdy)) / w < cfg["confirm_dist"] for px, py in prev)
        enemies_conf = [d for d in enemies if confirmed(d, prev_enemies, cfg["attack_conf"])]
        # ящик не стреляет в ответ: бьём при любой уверенности модели (когда стоим на ящике, он
        # частично закрыт нами и уверенность падает - раньше из-за этого стояли рядом и ждали)
        boxes_conf = [d for d in boxes if confirmed(d, prev_boxes, cfg["conf"])]
        allies = [d for d in allies if math.hypot(center(d)[0] - mx, center(d)[1] - my) / w > cfg["self_enemy_dist"]]
        allies_conf = [d for d in allies if confirmed(d, prev_allies, cfg["attack_conf"])]
        prev_enemies = [center(d) for d in enemies]
        prev_boxes = [center(d) for d in boxes]

        # --- модель то и дело теряет цель на кадр-другой. Раньше бот тут же бросался к другой, а через миг
        # обратно - отсюда рывки. Подтверждённую цель помним ещё 0.35 с на том же месте карты
        def with_ghosts(name, conf_now, seen_now):
            fresh = [(d, *pilot.world(center(d)), now) for d in conf_now]
            out = []
            for d, x_, y_, t_ in ghosts[name]:
                p_ = pilot.screen((x_, y_))
                if now - t_ < 0.35 and not any(math.hypot(center(q)[0] - p_[0], center(q)[1] - p_[1]) / w < 0.05 for q in seen_now):
                    fresh.append((d, x_, y_, t_))
                    c_ = center(d)
                    if 0 < p_[0] < w and hud * h < p_[1] < h:
                        out.append((d[0], d[1], d[2] + p_[0] - c_[0], d[3] + p_[1] - c_[1], d[4] + p_[0] - c_[0], d[5] + p_[1] - c_[1]))
            ghosts[name] = fresh
            return out
        g_ = with_ghosts("enemy", enemies_conf, enemies)
        enemies, enemies_conf = enemies + g_, enemies_conf + g_
        if fakes.spots:                          # тут уже стреляли и убедились: это забор, а не враг
            enemies = [d for d in enemies if not fakes.is_fake(pilot.world(center(d)), now, w)]
            enemies_conf = [d for d in enemies_conf if not fakes.is_fake(pilot.world(center(d)), now, w)]
        g_ = with_ghosts("box", boxes_conf, boxes)
        boxes, boxes_conf = boxes + g_, boxes_conf + g_
        prev_allies = [center(d) for d in allies]

        # --- своё здоровье по полоске (медиана за 0.6 с - вспышки и эффекты не мешают) ---
        hp = None
        if mes:
            bar = my_hp_bar(img, mes[0][2:6])
            if bar:
                bar = (bar[0] + bar_hidden(img, bar), bar[1])
            hpr.feed(img, mes[0][2:6], bar[1][1] if bar else None,
                     min(1.0, bar[0] / w / (hp_full or cfg["hp_bar_full"])) if bar else None, now)
            if bar and bar[0] / w <= 0.07:
                L = bar[0] / w
                bar_seen.append(L)
                hp_full = bar_full(bar_seen, cfg["hp_bar_full"])
                if L < 1.12 * hp_full:                     # длиннее полной не бывает - это ошибка измерения
                    hp_hist.append((now, min(1.0, L / hp_full)))
        hp_hist = [p_ for p_ in hp_hist if now - p_[0] < max(cfg["hp_burst_window"], 0.6) + 0.5]
        hp_num, hp_max = hpr.value(now)
        if hp_num is not None and hp_max and (hp_num / hp_max < 0.25 or hp_num <= cfg["hp_flee"]):
            # почти пустая полоска жёлтая или красная, её длине верить нельзя - берём число
            hp_hist = [p_ for p_ in hp_hist if now - p_[0] >= 0.6] + [(now - 0.01, hp_num / hp_max), (now, hp_num / hp_max)]
        recent = [v for t_, v in hp_hist if now - t_ < 0.6]
        if len(recent) >= 2:
            hp = float(np.median(recent))
            # резкий урон: сравниваем медианы (было 2 с назад vs сейчас), одиночные выбросы не считаются
            old = [v for t_, v in hp_hist if cfg["hp_burst_window"] - 0.6 < now - t_ <= cfg["hp_burst_window"]]
            burst = len(old) >= 2 and float(np.median(old)) - hp >= cfg["hp_burst_drop"]
            if hp <= cfg["hp_retreat"]:
                low_hp_since = low_hp_since or now
            else:
                low_hp_since = None
            low_ok = low_hp_since is not None and now - low_hp_since >= cfg["retreat_confirm"]
            if low_ok or burst:
                if now > retreat_until and match:
                    match["retreats"] += 1
                retreat_until = max(retreat_until, now + cfg["retreat_min_time"])
            elif now < retreat_until and hp < cfg["hp_resume"]:
                retreat_until = max(retreat_until, now + 0.5)   # продлеваем, пока не восстановимся
            elif now < retreat_until and hp >= cfg["hp_resume"] and retreat_until - now < cfg["retreat_min_time"] - 1.0:
                retreat_until = now                              # восстановились - снова в бой
        retreating = now < retreat_until
        # --- совсем мало здоровья: числом, а если его не прочитать - меньше 1/8 полоски ---
        if cfg["hp_flee"] > 0 and battle_ok:
            low_now = hp_num <= cfg["hp_flee"] if hp_num is not None else hpr.full is None and hp is not None and hp < 0.12
            if low_now and not critical and now > critical_off:
                critical, critical_t = True, now
                log(f"МАЛО ЗДОРОВЬЯ ({hp_num if hp_num is not None else format(hp, '.0%')}) - отхожу лечиться")
                if match and not retreating:
                    match["retreats"] += 1
            elif critical and hp is not None and hp >= cfg["hp_flee_until"]:
                critical = False
                log("Подлечился - снова в бой")
            elif critical and now - critical_t > 25:       # не лечится (или здоровье не видно) - не стоять же вечно
                critical, critical_off = False, now + 10
        else:
            critical = False

        # --- здоровье врагов (полоска над головой, медиана за 0.5 с по каждому врагу) ---
        foes.shift(cdx, cdy)
        seen_ = []
        for d in enemies:
            bar = my_hp_bar(img, d[2:6], "red")
            seen_.append((d, min(1.0, bar[0] / w / cfg["enemy_bar_full"]) if bar and bar[0] / w <= 0.06 else None))
        foes.feed(seen_, now, w)

        def enemy_hp(d):
            return foes.hp(d, now)

        # --- дуэль: враг один и у него меньше здоровья, чем у нас -> не бежим, добиваем ---
        duel = False
        fight_back = False
        fb_hold = now < last.get("fight_back_until", 0)   # начали отбиваться - не бросаем драку из-за мигания врага
        if critical:
            retreating = True                             # тут уже ни дуэлей, ни «отбиваюсь»
        if retreating and not critical and len(enemies) == 1 and hp is not None:
            e1 = enemy_hp(enemies[0])
            if e1 is not None and e1 < hp:
                retreating, duel = False, True
        # --- мало здоровья, но враг вплотную: убегать поздно (догонит и добьёт в спину) - деремся ---
        if retreating and not critical and cfg["fight_back"]:
            fb_range = max(cfg["fight_back_range"], cfg["attack_range"] * 1.2)
            if enemies and min(math.hypot(center(d)[0] - mx, center(d)[1] - my) for d in enemies) / w < fb_range:
                retreating, fight_back = False, True
                last["fight_back_until"] = now + 1.5
            elif fb_hold:
                retreating, fight_back = False, True

        # --- преграды: где пол, где стены (по цвету пола вокруг ног) ---
        if mes:
            feet = (mx, mes[0][5] - 0.15 * (mes[0][5] - mes[0][3]))
            legs = feet[1] - my
        else:
            feet = (mx, my + legs)
        # --- газ ---
        gx, gy, gmask = gas_points(img, hud, (mx, my), cfg["gas_self_excl"], cfg["gas_min_blob"])
        gas_hud_y = int(gmask.shape[0] * hud)
        gas_r0 = cfg["gas_self_excl"] + 0.005
        gas_min, gas_away = 9.9, (0.0, 0.0)
        if len(gx):
            dx, dy = mx - gx, my - gy
            dist = np.hypot(dx, dy) / w
            gas_min = float(dist.min())
            far = dist < 0.5                          # куда в целом отступает газ (вся масса)
            if far.any():
                wgt = 1.0 / np.maximum(dist[far], 0.02)
                gas_away = norm((float((dx[far] / (dist[far] * w) * wgt).sum()),
                                 float((dy[far] / (dist[far] * w) * wgt).sum())))

        for tr_ in trail:
            tr_[0] += cdx; tr_[1] += cdy
        trail = [tr_ for tr_ in trail if now - tr_[2] < 6.0][-60:]
        if mes and (not trail or math.hypot(feet[0] - trail[-1][0], feet[1] - trail[-1][1]) / w > 0.01):
            trail.append([feet[0], feet[1], now])
        guard.shift(cdx, cdy)
        om.update(img, feet, [d[2:6] for d in dets], now, hud, gmask, [(t_[0], t_[1]) for t_ in trail])
        pilot.observe(om.walk, om.known, gmask, feet, now, bool(mes), om.solid() if cfg["aim"] else None)
        if battle_ok:
            pilot.see_boxes([center(d) for d in boxes], now, lambda x, y: not (0.04 * w < x < 0.96 * w and (hud + 0.06) * h < y < 0.94 * h)
                            or (x < 0.2 * w and y > 0.7 * h) or (x > 0.67 * w and y > 0.6 * h))
        if battle_ok:
            def on_screen(x, y):         # видно ли место карты: не под кнопками и не за краем
                sx, sy = pilot.screen((x, y))
                return 0.03 * w < sx < 0.97 * w and (hud + 0.03) * h < sy < 0.96 * h \
                    and not (sx < 0.19 * w and sy > 0.68 * h) and not (sx > 0.66 * w and sy > 0.58 * h)
            cubes.update([pilot.world(center(d)) for d in dets if d[0] == "cube" and d[1] >= cfg["cube_conf"]],
                         now, w, pilot.world(feet), on_screen)
        movers.feed([pilot.world(center(d)) for d in enemies], now, w)

        def in_gas(x, y):
            """Цель в газе или у самого газа, либо дорога к ней идёт через газ."""
            if not len(gx):
                return False
            if float((np.hypot(gx - x, gy - y) / w).min()) < cfg["gas_target_block"]:
                return True
            d_ = math.hypot(x - mx, y - my) / w
            if d_ <= gas_r0:
                return False
            hit, _ = gas_ray(gmask, w, (mx, my), math.atan2(y - my, x - mx), gas_r0, d_, gas_hud_y)
            return hit < d_

        def charge_ok(dx_, dy_, crowd=2):
            """Можно ли рваться в эту сторону: рывок летит на всю длину, конец не должен быть в газу или в толпе."""
            a_, b_ = dx_ / TILE[0], dy_ / TILE[1]
            k_ = cfg["charge_tiles"] / max(1e-6, math.hypot(a_, b_))
            ex, ey = mx + dx_ * k_, my + dy_ * k_
            return not in_gas(ex, ey) and sum(math.hypot(center(d)[0] - ex, center(d)[1] - ey) / w < 0.12 for d in enemies_ok) <= crowd

        # точки на карте сдвигаются вместе с картой
        for ig in ignore:
            ig[0] += cdx; ig[1] += cdy
        ignore = [ig for ig in ignore if now < ig[2]]
        if prog:
            prog[0] += cdx; prog[1] += cdy
        if last_enemy:
            last_enemy[0] += cdx; last_enemy[1] += cdy
        if ally_track:
            ally_track[0] += cdx; ally_track[1] += cdy
        if allies_conf:
            na = min(allies_conf, key=lambda d: math.hypot(center(d)[0] - mx, center(d)[1] - my))
            ally_track = [*center(na), now]
        elif ally_track and now - ally_track[2] > cfg["ally_memory"]:
            ally_track = None
        if enemies:
            ne = min(enemies, key=lambda d: math.hypot(center(d)[0] - mx, center(d)[1] - my))
            last_enemy = [*center(ne), now]

        def ignored(d):
            x, y = center(d)
            return any(math.hypot(x - ig[0], y - ig[1]) / w < 0.07 for ig in ignore)

        enemies_ok = [d for d in enemies if not in_gas(*center(d)) and not ignored(d)]
        boxes_ok = [d for d in boxes if not in_gas(*center(d)) and not ignored(d)]

        # окно предпросмотра «bot» иногда забирает фокус себе - возвращаем его BlueStacks
        fg = user32.GetForegroundWindow()
        if fg != hwnd and focus_tries < 5:
            buf = ctypes.create_unicode_buffer(64)
            user32.GetWindowTextW(fg, buf, 64)
            if buf.value == "bot":
                focus_tries += 1
                focus_window(hwnd)

        if dets:
            last_any_det = now
        # --- строгая проверка «мы в бою»: свой боец виден стабильно и это точно не меню ---
        me_seen.append((now, bool(mes)))
        me_seen = [p_ for p_ in me_seen if now - p_[0] < 3.0]
        menu_now = bool(nav) and nav.menu_now()
        # надпись боя: сначала быстрая проверка по картинке, OCR - только если она не узнала
        if hudw and hudw.quick(img):
            hudw.ok_t = now
        elif hudw and mes and now - last_hud_feed > (0.8 if not battle_ok else 3.0) and now - hudw.ok_t > 2.5:
            hudw.frame = img
            last_hud_feed = now
        hud_fresh = hudw is None or now - hudw.ok_t < (4.0 if hudw.tpl else 8.0)
        hud_alive = hudw is None or now - hudw.ok_t < 20.0
        if menu_now or not hud_alive:
            battle_ok = False
        else:
            battle_ok, no_hud = battle_gate(battle_ok, me_seen, now, hud_fresh, hudw is None or now - hudw.ok_t < 5.0)
            if no_hud and now - last_hud_warn > 30:
                last_hud_warn = now
                log("Вижу бойца, но сверху нет «Осталось ...»/таймера - это лобби или меню, клавиши не жму")
        if battle_ok:
            battle_lost_since = now
        in_battle = battle_ok
        if in_battle:
            btn.look(img, now)
        nav_allow = now - last_any_det > 12
        if nav:
            nav.allow_back = nav_allow
            if cfg["max_matches"] and matches_done >= cfg["max_matches"] and not last.get("limit_logged"):
                log(f"Сыграно {matches_done} матчей - лимит max_matches, в новые не захожу")
                last["limit_logged"] = 1
            # бой вот-вот начнётся - клавиатуре нужен фокус на BlueStacks
            if (nav.screen == "matchmaking" and user32.GetForegroundWindow() != hwnd
                    and now - last.get("focus", 0) > 5):
                last["focus"] = now
                focus_window(hwnd, rect)
        if mes:
            last["me_t"] = now
        # своего бойца нет в кадре дольше 0.3 с - клавиши не жмём вообще (это может быть уже экран итогов).
        # При 2-4 кадрах/с один пропущенный кадр - это уже 0.3-0.5 с, поэтому ждём полтора кадра (до 0.8 с)
        active = (user32.GetForegroundWindow() == hwnd and not paused and in_battle
                  and now - last.get("me_t", 0) < max(0.3, min(0.8, 1.6 / max(fps, 0.5))))

        # надпись «Осталось ...» пропала с экрана - бой кончился, клавиши отпускаем сразу
        if hudw and hudw.tpl and hudw.kind in ("solo", "duo") and now - hudw.ok_t > 1.5 + 1.6 / max(fps, 1):
            active = False

        # --- учёт матча ---
        if in_battle and match is None:
            match = {"start": now, "gas_time": 0.0, "fight_time": 0.0, "stuck": 0, "retreats": 0, "hp_min": 1.0,
                     "taps0": dict(keys.taps), "mode": cfg["mode"], "max_enemies": 0}
            om.reset()                       # новая карта: пол и ящики учим заново
            pilot.reset()
            hpr.reset()
            bar_seen.clear()
            line_enemy.v = line_box.v = cube_ok_t = engaged = 0.0
            foes, goal = Foes(), BoxGoal()
            alarm = [0.0, None]
            critical = False
            lock, movers, following = None, Movers(), False
            fakes = Fakes()
            ammo, probe, wall_since, probes = [3.0, now], None, None, 0
            guard, trail = BoxGuard(), []
            cubes = Cubes()
            bush_goal, think_t, advice = None, 0.0, {}
            if hudw:
                hudw.tpl = None                 # перечитать надпись: «бойцов» (один) или «команд» (пара) - режим мог смениться
            cfg.use(None)
            mind = None
            if cfg["brain"]:
                base = cfg["mode"] if cfg["mode"] in brain.ACTIONS else "auto"
                mind = brain.Brain(cfg["brawler"], base, control_every=cfg["brain_control_every"], log=log)
                mind.begin(now)
            log(f"--- матч начался --- (боец в настройках: {cfg['brawler']}; другой боец - запусти brawler.bat)")
            if cfg["debug_shots"] == "last_match":
                clean_debug()                    # храним снимки только последнего матча
        if match is not None and not in_battle and now - battle_lost_since > 8:
            res = {"end": time.strftime("%Y-%m-%d %H:%M:%S"), "duration": round(now - match["start"], 1),
                   "time_in_gas_danger": round(match["gas_time"], 1), "fight_time": round(match["fight_time"], 1),
                   "stuck_events": match["stuck"], "max_enemies_seen": match["max_enemies"], "mode": match["mode"],
                   "shots": keys.taps["space"] - match["taps0"]["space"], "aimed": keys.taps["aim"] - match["taps0"].get("aim", 0),
                   "supers": keys.taps["e"] - match["taps0"]["e"],
                   "retreats": match["retreats"], "hp_min": round(match["hp_min"], 2), "cubes": cubes.taken}
            with open(MATCHES_PATH, "a", encoding="utf-8") as f:
                f.write(json.dumps(res, ensure_ascii=False) + "\n")
            log(f"--- матч закончился: {res}")
            matches_done += 1
            if mind:
                ep = mind.end(battle_lost_since, {"duration": res["duration"], "hp_min": res["hp_min"]})
                cfg.use(None)
                if ep:                          # учимся в отдельном процессе, чтобы не тормозить игру
                    try:
                        subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "brain.py"),
                                          "train", cfg["brawler"]], env=dict(os.environ, BS_ROOT=ROOT),
                                         creationflags=0x08000000 | 0x00004000 if os.name == "nt" else 0)
                    except OSError as e:
                        log(f"МОЗГ: обучение не запустилось ({e})")
                mind = None
            match = None

        # точки на карте сдвигаются вместе с картой
        if box_track:
            box_track[0] += cdx; box_track[1] += cdy
        if goal.p is not None:
            gx_, gy_ = pilot.screen(goal.p)
            if any(goal.near(pilot.world(center(d)), w) for d in boxes):
                goal.seen = now
            elif goal.lost(battle_ok and on_screen(gx_, gy_), now):
                goal.drop()
            if goal.p is not None and (in_gas(gx_, gy_) or ignored((0, 0, gx_, gy_, gx_, gy_))):
                goal.drop()
        if pickup:
            pickup[0] += cdx; pickup[1] += cdy

        # --- решение ---
        R = cfg["attack_range"]
        state, target = "idle", None
        move = (0.0, 0.0)
        if in_battle:
            dt = 1.0 / max(fps, 1)
            if match:
                match["max_enemies"] = max(match["max_enemies"], len(enemies))
            tgt_dist = None
            way = None               # точка (у ног), к которой идти маршрутом; None - идём прямо по move
            hurry = False            # поворачивать без задержек (бой, газ)
            fdy = feet[1] - my       # цели - это центры бойцов, а ходим ногами
            idle_ok = False          # стоять на месте - нормально (рядом с союзником)
            ally_goal = None
            if cfg["follow_ally"] and ally_track and not in_gas(ally_track[0], ally_track[1]):
                ally_goal = (ally_track[0], ally_track[1])
            def dist_(d):
                return math.hypot(center(d)[0] - mx, center(d)[1] - my) / w

            def line_to(d, box=False, p=None):
                """Долетит ли прицельный выстрел до d: ("clear"|"maybe"|"wall", цвет преграды)."""
                x, y = p or (center(d)[0], d[5] - 0.3 * (d[5] - d[3]) if box else center(d)[1] + fdy)
                v = om.shot(feet, (x, y))
                mem = pilot.shot_wall(feet, (x, y))
                if mem is False:
                    return "clear", None                   # тут всегда был пол, а сейчас просто пролетает снаряд
                return ("wall", None) if v[0] == "clear" and mem else v

            def fire_at(d, box=False):
                """Выстрел. Без прицела - пробел (автоприцел игры). С прицелом - только если враг в досягаемости и
                путь свободен, курсор ставим туда, где враг будет, когда долетит снаряд. True - выстрелили."""
                shot_["why"] = ""
                if not cfg["aim"]:
                    ehp_ = None if box else enemy_hp(d)
                    if ehp_ is not None and ehp_ <= foes.LOW and dist_(d) > 0.03 and any(dist_(e) < dist_(d) - 0.01 for e in enemies_ok if e is not d):
                        # автоприцел игры бьёт ближнего, а добить надо раненого позади него - целимся сами
                        ux, uy = center(d)[0] - feet[0], center(d)[1] + fdy - feet[1]
                        ln = max(1.0, math.hypot(ux, uy))
                        keys.shoot(rect, mx + ux / ln * 0.2 * w, my + uy / ln * 0.2 * w)
                    else:
                        keys.tap("space")
                    last["fire"] = now
                    if not box and fakes.shot(pilot.world(center(d)), ehp_, now, w, fakes.digits(img, d[2:6])):
                        fakes.save(img, d[2:6])
                        log("Стреляю, а он стоит и здоровье не убывает - это не враг, а часть карты. Больше туда не бью")
                    return True
                gx, gy = center(d)[0], (d[5] - 0.3 * (d[5] - d[3]) if box else center(d)[1] + fdy)      # точка на земле под целью
                n = tiles_between(feet, (gx, gy), w)
                if n > cfg["shot_range"]:
                    shot_["why"] = " далеко"
                    return False
                have = min(float(cfg["ammo"]), ammo[0] + (now - ammo[1]) / cfg["reload"])
                if have < 1.0:
                    return False
                tests = [(gx, gy)]
                vel = None if box else movers.velocity(pilot.world(center(d)), w)
                if vel and cfg["shot_lead"] > 0:
                    k_ = min(2.2, math.hypot(*vel) * (n / cfg["shot_speed"] + 0.12) * cfg["shot_lead"])
                    q_ = lead((gx, gy), vel, k_, w)
                    if tiles_between(feet, q_, w) > cfg["shot_range"] + 0.5:
                        shot_["why"] = " убегает"
                        return False                      # пока долетит, враг уйдёт из досягаемости
                    tests.insert(0, q_)
                sure = None
                for q_ in tests:
                    verdict, c_ = line_to(d, box, q_)
                    if verdict == "clear":
                        sure = q_
                        break
                if sure is None:
                    # незнакомая преграда: может, это куст. Редкий пробный выстрел - и запоминаем, прошёл ли он
                    if verdict == "maybe" and not box and shot_["probe"] is None and wall_since and now - wall_since > 0.8 \
                            and now - last.get("probe", 0) > 4 and probes < 2 and enemy_hp(d) is not None:
                        last["probe"] = now
                        shot_["n"] = 1
                        shot_["probe"] = (now + n / cfg["shot_speed"] + 0.55, c_, enemy_hp(d), *pilot.world(center(d)))
                        sure = tests[-1]
                    else:
                        shot_["why"] = " стена"
                        return False
                ux, uy = sure[0] - feet[0], (sure[1] - feet[1]) * TILE[0] / TILE[1]      # джойстик меряет в блоках, а не в пикселях
                ln = max(1.0, math.hypot(ux, uy))
                L = 0.30 * w                              # курсор подальше от себя: направление получается точнее
                for lim, u_, o in ((0.97 * w - mx, ux, 0), (mx - 0.03 * w, -ux, 0), (0.95 * h - my, uy, 0), (my - 0.05 * h, -uy, 0)):
                    if u_ > 0:
                        L = min(L, max(0.05 * w, lim * ln / u_))
                keys.shoot(rect, mx + ux / ln * L, my + uy / ln * L)
                ammo[:] = [have - 1.0, now]
                last["fire"] = now
                if not box and fakes.shot(pilot.world(center(d)), enemy_hp(d), now, w, fakes.digits(img, d[2:6])):
                    fakes.save(img, d[2:6])
                    log("Стреляю, а он стоит и здоровье не убывает - это не враг, а часть карты. Больше туда не бью")
                return True

            if probe is not None and now > probe[0]:      # чем кончился пробный выстрел
                e_ = min(enemies_ok, key=lambda d: math.hypot(pilot.world(center(d))[0] - probe[3], pilot.world(center(d))[1] - probe[4]), default=None)
                v_ = enemy_hp(e_) if e_ is not None and math.hypot(pilot.world(center(e_))[0] - probe[3], pilot.world(center(e_))[1] - probe[4]) / w < 0.12 else None
                if v_ is not None:
                    om.shot_result(probe[1], probe[2] - v_ > 0.04)
                probe = None
            shot_ = {"why": "", "probe": probe, "n": 0}

            def ally_d(d):
                return math.hypot(center(d)[0] - ally_goal[0], center(d)[1] - ally_goal[1]) / w
            # --- мозг: раз в 3 с выбираем тактику по ситуации и опыту ---
            if match and now - think_t > brain.DECIDE and hp is not None:
                think_t = now
                ne_ = min(enemies_ok, key=dist_) if enemies_ok else None
                old_ = [v for t_, v in hp_hist if 1.5 < now - t_ < 4.0]
                sit = {"hp": hp, "enemy_d": dist_(ne_) if ne_ else None, "enemy_hp": enemy_hp(ne_) if ne_ else None,
                       "enemies": len(enemies_ok), "gas": gas_min if gas_min < 9 else None,
                       "box_d": min(map(dist_, boxes_ok)) if boxes_ok else None, "ally": ally_goal is not None,
                       "time": now - match["start"], "hurt": max(0.0, float(np.median(old_)) - hp) if old_ else 0.0,
                       "bush": om.in_bush(feet), "bushes": om.nearest_bush(feet, in_gas) is not None or om.in_bush(feet)}
                advice = brain.jload(os.path.join(ROOT, "advice.json"), {})
                fresh = now - advice.get("t", 0) < 10
                if mind:
                    a_ = mind.act(sit, now, advice.get("mode") if fresh else None)
                    if a_ != cfg["mode"]:
                        cfg.use(a_)
                        log(f"ТАКТИКА: {brain.NAMES[a_]} ({ {'brain': 'по опыту', 'teacher': 'совет командира', 'explore': 'проба', 'base': 'обычная'}[mind.why] })")
                try:                             # что видим - командиру
                    things = [("B", *center(d)) for d in boxes] + [("A", *center(d)) for d in allies] + \
                             [("E", *center(d)) for d in enemies] + [("M", *feet)]
                    brain.jsave(os.path.join(ROOT, "scene.json"),
                                {"t": now, "match": int(match["start"]), "map": om.ascii(gmask, things), "see": {
                                    k_: round(v_, 2) if isinstance(v_, float) else v_ for k_, v_ in sit.items()},
                                 "tactic": cfg["mode"]})
                except OSError:
                    pass
            R = cfg["attack_range"]
            enemies_t = enemies_ok

            # --- прячемся: в куст и ждём; дерёмся только с тем, кто подошёл вплотную ---
            hiding = False
            if cfg["mode"] == "hide" and not retreating:
                close_ = [d for d in enemies_ok if dist_(d) < 0.14]
                if close_:
                    hide_fight = now + 1.0           # начали отбиваться - не бросаем через кадр
                elif now < hide_fight:
                    close_ = [d for d in enemies_ok if dist_(d) < 0.20]
                in_b = om.in_bush(feet)
                if bush_goal:
                    bush_goal[0] += cdx; bush_goal[1] += cdy
                    in_b = in_b or math.hypot(bush_goal[0] - feet[0], bush_goal[1] - feet[1]) / w < 0.025
                if not in_b and (bush_goal is None or now > bush_goal[2] or in_gas(bush_goal[0], bush_goal[1])):
                    nb = om.nearest_bush(feet, in_gas)
                    bush_goal = [nb[0], nb[1], now + 5.0] if nb else None
                if not close_ and (in_b or bush_goal):
                    hiding = True
                enemies_t = close_ or enemies_ok
            else:
                bush_goal = None
            if ally_goal is not None:
                # в команде: деремся рядом с собой или рядом с союзником, за далёкими не убегаем
                enemies_t = [d for d in enemies_ok if dist_(d) < 0.30 or ally_d(d) < 0.25]
            # --- начатый ящик доламываем. Важнее него только: враг подошёл на опасное расстояние, раненый рядом,
            # нас бьют. Просто увидели кого-то вдалеке - это не повод бросать дело ---
            if enemies_t and goal.p is not None and not hiding:
                was_hp = [v for t_, v in hp_hist if 0.6 < now - t_ <= 1.4]
                hit_me = hp is not None and len(was_hp) >= 3 and float(np.median(was_hp)) - hp > 0.08
                danger = lambda d: (tiles_between((mx, my), center(d), w) < cfg["keep_dist"] + 1.0 if cfg["keep_dist"] > 0
                                    else dist_(d) < max(0.13, min(0.2, R * 1.2)))
                weak = lambda d: enemy_hp(d) is not None and enemy_hp(d) <= foes.LOW and dist_(d) < R * 1.3
                if duel or fight_back or any(danger(d) or weak(d) or (hit_me and dist_(d) < 0.38) for d in enemies_t):
                    engaged = now + 1.5                    # ввязались - не бросаем через кадр
            box_first = goal.p is not None and now >= engaged and ally_goal is None and not hiding
            if hiding:
                if in_b:
                    state, idle_ok = "прячусь", True
                    # раз в 5 с шаг влево, потом вправо: за полную неподвижность игра выкидывает
                    move = ((1.0, 0.0) if int(now / 5) % 2 else (-1.0, 0.0)) if now % 5 < 0.35 else (0.0, 0.0)
                else:
                    state, move = "бегу в кусты", (bush_goal[0] - feet[0], bush_goal[1] - feet[1])
                    target = way = (bush_goal[0], bush_goal[1])
            elif enemies_t and not box_first and (now < engaged or cfg["mode"] != "farm" or not boxes_ok or (cfg["keep_dist"] > 0 and min(   # дальнику не до ящиков, когда враг рядом
                    tiles_between((mx, my), center(d), w) for d in enemies_t) < cfg["keep_dist"] + 1.0)):
                if ally_goal is not None:
                    # приоритет: тот, кто бьёт союзника (рядом с ним), потом раненый, потом ближний
                    tgt = foes.choose(enemies_t, now, w, R, dist_, cfg["low_hp_weight"], lambda d: 1.0 if ally_d(d) < 0.15 else 0.0)
                else:
                    near_ = [d for d in enemies_t if dist_(d) < R * 2.2]
                    # рядом несколько - берём того, кого проще добить, и не меняем его на бегу
                    tgt = foes.choose(near_ or enemies_t, now, w, R, dist_, cfg["low_hp_weight"])
                ehp = enemy_hp(tgt)
                tx, ty = center(tgt)
                dx, dy = tx - mx, ty - my
                tgt_dist = math.hypot(dx, dy) / w
                target = (tx, ty)
                lock = [*pilot.world((tx, ty)), now]
                if cfg["aim"]:                             # прицельный выстрел: любой блок на пути - уже стена
                    open_ = line_enemy.feed(line_to(tgt)[0] == "clear", pilot.world((tx, ty)), now, w)
                    wall_since = None if open_ else (wall_since or now)
                    sight = open_ or now - wall_since < 0.25
                else:
                    sight = tgt_dist < 0.045 or (cfg["through_walls"] and tgt_dist < R) or om.los(feet, (tx, ty + fdy))
                keep = cfg["keep_dist"]
                if keep > 0:                               # дальник: сколько блоков до БЛИЖНЕГО врага (бьём-то, может, другого)
                    near_n = min(tiles_between((mx, my), center(d), w) for d in enemies_ok)
                    finish = (ehp is not None and ehp <= (0.5 if finish else 0.4) and (hp is None or hp >= 0.4)
                              and sum(dist_(d) < 0.4 for d in enemies_ok) == 1)
                    if finish:                             # он один и почти готов - не отпускаем лечиться, подходим ближе
                        keep = min(keep, 3.5)
                    kiting = near_n < keep + (1.0 if kiting else 0.0)
                    too_far = tiles_between((mx, my), (tx, ty), w) > (keep + 1.5 if finish else cfg["shot_range"] - (1.4 if not chasing else 2.0))
                    chasing = too_far and not kiting
                else:
                    kiting, chasing = False, tgt_dist > R * cfg["chase_factor"]
                if kiting:
                    # отходим от всех врагов сразу и стреляем на ходу: шарам Гаса ходьба не мешает
                    hurry, state = True, "fight-отхожу"
                    way = pilot.flee(feet, [(center(d)[0], center(d)[1] + fdy) for d in enemies_ok], now, ally_goal)
                    move = (way[0] - feet[0], way[1] - feet[1]) if way else (-dx, -dy)
                    if match:
                        match["fight_time"] += dt
                elif chasing:
                    state, move = ("chase" if ally_goal is None or ally_d(tgt) >= 0.15 else "chase-защита"), (dx, dy)
                    way, clinch = (tx, ty + fdy), False
                else:
                    hurry = True
                    if cfg["fight_style"] == "stick":      # танк: давим вплотную
                        state, move = "fight", (dx, dy)
                        clinch = tgt_dist < (min(0.08, R * 0.6) if clinch else 0.045)
                        if clinch:                         # уже вплотную: не крутимся вокруг, а идём вместе с ним
                            move = movers.velocity(pilot.world((tx, ty)), w) or (0.0, 0.0)
                    else:                                  # стрелок: кружим на дистанции, сторону держим
                        if now > orbit[1]:
                            orbit = [-orbit[0] if random.random() < 0.6 else orbit[0], now + random.uniform(1.8, 3.2)]
                        o_ = round(math.atan2(dx * orbit[0], -dy * orbit[0]) / (math.pi / 4)) % 8
                        if pilot.ahead(feet, o_) > 0.9 and now > orbit[1] - 1.2:      # упёрлись - в другую сторону
                            orbit = [-orbit[0], now + 2.0]
                        state, move = "fight", (-dy * orbit[0], dx * orbit[0])
                    if keep <= 0 and tgt_dist < R * cfg["retreat_factor"]:
                        move = (-dx + move[0] * 0.5, -dy + move[1] * 0.5)
                    if match:
                        match["fight_time"] += dt
                if state == "fight" and not sight:
                    state, move, way = "fight-обход", (dx, dy), (tx, ty + fdy)      # цель за стеной: идём к ней в обход
                tgt_ok = tgt in enemies_conf
                if active and tgt_ok and not retreating:
                    los_ok = sight
                    if not los_ok:
                        state += " за-стеной"
                    # с прицелом: линия чистая с выдержкой, либо давно закрыта (тогда fire_at решит, стоит ли пробовать)
                    if tgt_dist < R and (los_ok if not cfg["aim"] else open_ or (wall_since and now - wall_since > 0.8)) \
                            and now - last["fire"] > cfg["fire_every"]:
                        fire_at(tgt)
                        state += shot_["why"]
                    # супер по здоровью цели
                    in_reach = cfg["super_min"] <= tgt_dist <= cfg["super_max"]
                    if cfg["super_type"] == "jump":
                        if ehp is None:
                            use_super = in_reach
                        else:          # прыгаем добить раненого или в драку с не слишком здоровым
                            use_super = in_reach and (ehp <= cfg["super_finish_hp"] or fight_back or
                                                      (ehp <= cfg["super_engage_hp"] and (hp is None or hp >= 0.5)))
                    elif cfg["super_type"] == "pull":      # стянуть к себе: стены не мешают, целиться не надо
                        near_n = sum(dist_(d) <= cfg["super_max"] for d in enemies_ok)
                        use_super = tgt_dist <= cfg["super_max"] and (near_n >= 2 or tgt_dist >= cfg["super_min"]) \
                            and (ehp is None or ehp >= cfg["blast_min_hp"] or tgt_dist > R)
                    elif cfg["super_type"] == "charge":
                        # рывок летит на всю длину: вблизи он унесёт нас мимо врага, поэтому рвёмся к далёкому
                        # или добиваем того, до кого не достаёт дробовик
                        T_ = tiles_between((mx, my), (tx, ty), w)
                        use_super = T_ <= cfg["charge_tiles"] and tgt_dist > R and charge_ok(tx - mx, ty - my) and (
                            (ehp is not None and ehp <= foes.LOW) or
                            (T_ >= cfg["charge_tiles"] * 0.5 and (ehp is None or ehp <= 0.85) and (hp is None or hp >= 0.5)))
                    elif cfg["super_type"] == "shield":    # щит жмём ниже - он нужен и тогда, когда отступаем
                        use_super = False
                    else:              # мощный выстрел: не тратим на того, кого добьёт обычная атака
                        use_super = (tgt_dist <= cfg["super_max"] and (ehp is None or ehp >= cfg["blast_min_hp"])
                                     and sight)
                    if use_super and btn.sup is not False and now - last["super"] > cfg["super_every"]:
                        if now - last["hyper"] > cfg["hyper_every"] and btn.hyp is not False:
                            keys.tap("q"); last["hyper"] = now        # гиперзаряд - вместе с супером
                        ax_, ay_ = tx, ty + (0.35 * (tgt[5] - tgt[3]) if cfg["super_type"] == "jump" else 0.0)      # прыгаем на землю под ногами
                        tiles = cfg["super_lead"] if cfg["super_lead"] >= 0 else (2.0 if cfg["brawler"] == "el_primo" else 0.0)
                        vel = movers.velocity(pilot.world((tx, ty)), w) if cfg["super_type"] == "jump" and tiles > 0 else None
                        if vel:                                # пока летим, враг убежит: прыгаем туда, где он будет
                            for q_ in (tiles, tiles / 2):
                                lx, ly = lead((tx, ty + 0.35 * (tgt[5] - tgt[3])), vel, q_, w)
                                if 0.02 * w < lx < 0.98 * w and hud * h < ly < 0.97 * h and not in_gas(lx, ly):
                                    ax_, ay_ = lx, ly
                                    break
                        if cfg["super_type"] != "pull":
                            aim_at(rect, ax_, ay_)
                        keys.tap("e"); last["super"] = now
                        if tiles > 0 and cfg["super_type"] == "jump":
                            log(f"СУПЕР: враг {'бежит ' + format(math.hypot(*vel), '.1f') + ' блока/с, прыгаю дальше по его ходу' if vel else 'стоит (или ещё не ясно, куда идёт) - прыгаю прямо на него'}")
                    if tgt_dist < cfg["gadget_range"] and btn.gad is not False and now - last["gadget"] > cfg["gadget_every"]:
                        keys.tap("f"); last["gadget"] = now
                state += f" d={tgt_dist:.2f}" + (f" ehp={ehp:.2f}" if ehp is not None else "")
            elif (lock and now - lock[2] < 1.5 and not enemies_ok and not box_first and cfg["mode"] not in ("farm", "hide")
                  and not in_gas(*pilot.screen(lock[:2]))):
                # врага потеряли на миг (мигнул, забежал в куст) - идём туда, где он был, а не бросаемся в другую сторону
                target = pilot.screen(lock[:2])
                move = (target[0] - mx, target[1] - my)
                way = (target[0], target[1] + fdy)
                state = f"chase (где-был) d={math.hypot(*move) / w:.2f}"
                if math.hypot(*move) / w < 0.04:
                    lock = None
            elif box_first and not any(goal.near(pilot.world(center(d)), w) for d in boxes_ok) \
                    and not (box_track and now - box_track[2] < 0.4 and not boxes_ok):
                # свой ящик не видно (мигнул, ушёл за край, пока дрались) - возвращаемся к нему, а не хватаем другой
                target = pilot.screen(goal.p)
                tgt_dist = math.hypot(target[0] - mx, target[1] - my) / w
                state, idle_ok = f"box (помню) d={tgt_dist:.2f}", True
                if tgt_dist < 0.045:
                    goal.drop()
                elif not (box_near and now - goal.seen < 0.9):
                    move, way = (target[0] - mx, target[1] - my), (target[0], target[1] + fdy)
                    if goal.stuck(tgt_dist, now):
                        ignore.append([*target, now + 8.0])
                        goal.drop()
            elif box_track and not boxes_ok and now - box_track[2] < 0.4:
                state = "box (мигнул)"                        # ящик пропал на кадр-другой - продолжаем
                if not box_near:
                    target, move = (box_track[0], box_track[1]), (box_track[0] - mx, box_track[1] - my)
                    way = (box_track[0], box_track[1] + fdy)
                idle_ok = True
            elif boxes_ok and (ally_goal is None or min(math.hypot(center(d)[0] - mx, center(d)[1] - my)
                                                         for d in boxes_ok) / w < cfg["ally_box_range"]):
                was_ = lambda d: box_track and math.hypot(center(d)[0] - box_track[0], center(d)[1] - box_track[1]) / w < 0.04
                tgt = min(boxes_ok, key=lambda d: dist_(d) - (0.08 if was_(d) else 0.0))
                mine = next((d for d in boxes_ok if goal.near(pilot.world(center(d)), w)), None)
                if mine is not None and (goal.started(now) or dist_(tgt) > dist_(mine) * 0.5):
                    tgt = mine                             # начали этот - его и доламываем
                elif mine is not None:
                    goal.drop()                            # к своему ещё не подошли, а этот вдвое ближе
                if not was_(tgt):
                    box_near = False
                if guard.cur and guard.cur["goal"] is not None and now - guard.cur["t"] < 1.0:
                    # обходим ящик - не переключаемся на соседний, пока не попробовали с другой стороны
                    same = [d for d in boxes_ok if math.hypot(center(d)[0] - guard.cur["x"], center(d)[1] - guard.cur["y"]) / w < 0.05]
                    tgt = same[0] if same else tgt
                tx, ty = center(tgt)
                dx, dy = tx - mx, ty - my
                tgt_dist = math.hypot(dx, dy) / w
                target = (tx, ty)
                state = f"box d={tgt_dist:.2f}"
                box_near = tgt_dist < R * (0.7 if box_near else 0.5)      # подошли - стоим и бьём, не топчемся
                move = (0.0, 0.0) if box_near else (dx, dy)
                way = (tx, ty + fdy)
                box_track = [tx, ty, now]
                goal.set(pilot.world((tx, ty)), now)
                if goal.stuck(tgt_dist, now) and tgt_dist > R * 0.7:
                    log("К ящику не подойти - выбираю другой")
                    ignore.append([tx, ty, now + 8.0])
                    goal.drop()
                it = guard.pick(tx, ty, w, now)
                ring_r = max(0.055, min(0.08, R * 0.5))
                step = guard.flank_step(it, (mx, my), w, ring_r, now)
                if step is not None:
                    state = f"box-обход {it['tries']}/{guard.MAX_TRIES} d={tgt_dist:.2f}"
                    move, target, way = (step[0] - mx, step[1] - my), None, (step[0], step[1] + fdy)
                elif active and not retreating:
                    firing = tgt in boxes_conf and tgt_dist < R
                    if firing and cfg["aim"] and (tiles_between((mx, my), (tx, ty), w) > cfg["shot_range"] or not line_box.feed(line_to(tgt, True)[0] == "clear", pilot.world((tx, ty)), now, w)):
                        firing, box_near, move = False, False, (dx, dy)      # стена на пути: не бьём её, а обходим
                        state += " за-стеной"
                    if firing and not cfg["aim"] and not cfg["through_walls"] and tgt_dist >= 0.05 and not om.los(feet, (tx, ty + fdy)):
                        box_wall = box_wall or now
                        if now - box_wall < 4.0:               # дольше - видно, глаза ошиблись: пробуем бить
                            firing, box_near, move = False, False, (dx, dy)
                            state += " за-стеной"
                    else:
                        box_wall = None
                    if firing and now - last["fire"] > cfg["fire_every"]:
                        if fire_at(tgt, box=True):
                            goal.hits, goal.hit_t = goal.hits + 1, now
                    bar = my_hp_bar(img, tgt[2:6], "red")
                    # глаза тоже говорят «стена» - ждём вдвое меньше
                    see = tgt_dist < 0.05 or cfg["through_walls"] or om.los(feet, (tx, ty + fdy))
                    if guard.feed(it, bar[0] / w if bar else None, firing, dt, cfg["box_patience"] * (1.0 if see else 0.5)):
                        def bad_point(x, y):
                            return not (0.03 * w < x < 0.97 * w and hud * h < y < 0.95 * h) or in_gas(x, y)

                        def cost_point(x, y, bx, by):
                            if om.walk is None:
                                return 0.0
                            return (1.5 if om._is_wall(x * om.s, (y + fdy) * om.s) else 0.0) \
                                + (0.8 if not om.los((x, y + fdy), (bx, by + fdy)) else 0.0)
                        if om.blame(feet, (tx, ty + fdy), 2):
                            log("Запомнил, как выглядят стены на этой карте")
                        if guard.flank(it, (mx, my), w, ring_r, now, bad_point, cost_point):
                            log(f"Бью ящик, а здоровье не падает - там стена. Меняю сторону ({it['tries']}/{guard.MAX_TRIES})")
                        else:
                            log("Ящик не пробить ни с одной стороны - бросаю его на 20 с")
                            it["tries"], it["bad"], it["goal"] = 0, [], None
                            ignore.append([tx, ty, now + 20.0])
                            goal.drop()
            elif ally_goal is not None:
                ax_, ay_ = ally_goal
                ad = math.hypot(ax_ - mx, ay_ - my) / w
                seen = bool(allies_conf)
                following = ad > cfg["ally_far"] * (0.6 if following else 1.0)      # догнали - стоим, не дёргаемся на границе
                if following or (not seen and ad > 0.03):
                    state, move = f"follow d={ad:.2f}" + ("" if seen else " (где-был)"), (ax_ - mx, ay_ - my)
                    target, way = (ax_, ay_), (ax_, ay_ + fdy)
                else:
                    state, move = f"с-союзником d={ad:.2f}", (0.0, 0.0)
                    idle_ok = True
                    if seen and ad < cfg["ally_near"]:   # слишком близко - чуть отходим, не толкаемся
                        move = (mx - ax_, my - ay_)
            else:
                # никого не видно: идём к выбранной точке карты и не меняем её, пока не дойдём
                go = advice.get("go") if mind and mind.ep and mind.ep["arm"] == "learn" and now - advice.get("t", 0) < 9 else None
                way = pilot.patrol(feet, now, hint=(go[0] * w, go[1] * h) if go else None)
                state, move = f"wander {pilot.goal_kind}", (way[0] - feet[0], way[1] - feet[1])

            # --- ящик пропал рядом с нами = сломан -> идём за кубком ---
            if box_track and not state.startswith("box") and now - box_track[2] > 0.4:
                still = any(math.hypot(center(d)[0] - box_track[0], center(d)[1] - box_track[1]) / w < 0.045 for d in boxes)
                if now - box_track[2] < 3 and not still and math.hypot(box_track[0] - mx, box_track[1] - my) / w < 0.2:
                    pickup = [box_track[0], box_track[1], now + cfg["pickup_time"]]
                    pilot.forget_box(box_track)
                    if goal.near(pilot.world(box_track[:2]), w):
                        goal.drop()
                box_track = None
            if pickup:
                pd = math.hypot(pickup[0] - mx, pickup[1] - my) / w
                close_enemy = tgt_dist is not None and state.startswith(("fight", "chase")) and tgt_dist < R * 1.5
                if now > pickup[2] or pd < 0.025 or in_gas(pickup[0], pickup[1]):
                    pickup = None
                elif not close_enemy:
                    state, move = f"pickup d={pd:.2f}", (pickup[0] - mx, pickup[1] - my)
                    target, way = (pickup[0], pickup[1]), (pickup[0], pickup[1] + fdy)

            # --- кубик усиления: идём к нему, пока он лежит. Враг вплотную важнее (если только кубик не под ногами) ---
            cube = cubes.pick(pilot.world(feet), [pilot.world(center(d)) for d in enemies_ok], now, w,
                              lambda x, y: in_gas(*pilot.screen((x, y)))) if cfg["cube_range"] > 0 and battle_ok else None
            if cube:
                cx_, cy_ = pilot.screen((cube["x"], cube["y"]))
                cd_ = math.hypot(cx_ - feet[0], cy_ - feet[1]) / w
                busy = tgt_dist is not None and state.startswith(("fight", "chase")) and tgt_dist < min(R * 1.2, 0.2)
                if cfg["keep_dist"] > 0 and enemies_ok:
                    # дальник: за кубиком - только если это не ведёт к врагу. Иначе раз в секунду менялось «отхожу» на
                    # «кубик», и бот дёргался между ними, заодно подходя вплотную
                    e_me = min(tiles_between((mx, my), center(d), w) for d in enemies_ok)
                    e_cube = min(tiles_between((cx_, cy_), (center(d)[0], center(d)[1] + fdy), w) for d in enemies_ok)
                    safe = e_me > cfg["keep_dist"] + 3.0 and e_cube > cfg["keep_dist"] or e_cube > max(cfg["keep_dist"], e_me + 1.0)
                    cube_ok_t = now + 1.0 if safe and e_me > 2.5 else cube_ok_t if e_me > 3.5 else 0.0
                    busy = now >= cube_ok_t
                if goal.started(now) and state.startswith("box") and tgt_dist is not None and tgt_dist < R:
                    busy = True                            # ящик почти сломан: сначала он, кубик рядом подождёт
                if cd_ < (0.07 if busy else 0.3 if hiding else cfg["cube_range"]) and cubes.approach(cd_, now):
                    state, pickup, box_near, idle_ok = f"кубик d={cd_:.2f}", None, False, False
                    move, target, way = (cx_ - feet[0], cy_ - feet[1]), (cx_, cy_), (cx_, cy_)

            # --- бьют, а врага не видно (модель не узнала или он в кусте): не стоим у ящика, уходим и закрываемся щитом ---
            if cfg["keep_dist"] > 0 and battle_ok and active:
                b_was = [v for t_, v in hp_hist if 0.45 < now - t_ <= 1.3]
                fresh_ = [v for t_, v in hp_hist if now - t_ <= 0.45]
                hurt_now = hp is not None and len(b_was) >= 3 and len(fresh_) >= 3 and gas_min > 0.03 \
                    and float(np.median(b_was)) - max(fresh_) > 0.1 and match and now - match["start"] > 3.5 \
                    and not (hp_num is not None and hp_max and hp_num / hp_max > float(np.median(b_was)) - 0.06)      # цифры говорят, что цел
                if hurt_now and not any(dist_(d) < 0.38 for d in enemies_ok):
                    near_b = min((d for d in boxes_ok if dist_(d) < 0.09), key=dist_, default=None)       # «ящик» под носом - может, это и есть враг
                    src = pilot.world(center(near_b)) if near_b else None
                    if src is None and last_enemy and now - last_enemy[2] < 5:
                        src = pilot.world((last_enemy[0], last_enemy[1]))
                    if now > alarm[0]:
                        log("Бьют, а врага не вижу - ухожу")
                    ahead_ = DIRS[pilot.dir] if pilot.dir is not None else (0.0, 1.0)      # чаще всего нарываемся на того, к кому шли
                    alarm = [now + 1.8, src or pilot.world((mx + ahead_[0] * 0.06 * w, my + ahead_[1] * 0.06 * w))]
                if now < alarm[0] and not any(dist_(d) < 0.38 for d in enemies_ok) and not retreating:
                    way = pilot.flee(feet, [(p_[0], p_[1] + fdy) for p_ in (pilot.screen(alarm[1]),)], now, ally_goal)
                    if way:
                        move, target, hurry, box_near, idle_ok = (way[0] - feet[0], way[1] - feet[1]), None, True, False, False
                        state = "УХОЖУ (бьют из ниоткуда)"
            if duel:
                state = "DUEL " + state
            elif fight_back:
                state = "ОТБИВАЮСЬ " + state
            # --- мало здоровья / резкий урон: не атакуем, уходим от врагов ---
            if retreating:
                if match and hp is not None:
                    match["hp_min"] = min(match["hp_min"], hp)
                old_hp = [v for t_, v in hp_hist if 0.8 < now - t_ <= 1.4]
                hurt = hp is not None and old_hp and float(np.median(old_hp)) - hp > 0.06
                near_e = [center(d) for d in enemies]
                if not near_e and last_enemy and now - last_enemy[2] < (6 if hurt else 3.0 if critical else 1.0):
                    near_e = [(last_enemy[0], last_enemy[1])]        # врага не видно, но он только что был тут
                if near_e:
                    way = pilot.flee(feet, [(x_, y_ + fdy) for x_, y_ in near_e], now, ally_goal)
                    if way is None:
                        move = (feet[0] - near_e[0][0], feet[1] - near_e[0][1])
                    else:
                        move = (way[0] - feet[0], way[1] - feet[1])
                    hurry = True
                elif hurt:                                # бьют из куста неизвестно откуда: не стоим, уходим
                    way = pilot.patrol(feet, now)
                    move = (way[0] - feet[0], way[1] - feet[1])
                elif "pickup" not in state and "кубик" not in state:      # за кубиком сходить можно: он и здоровья добавит
                    move, way = (0.0, 0.0), None         # врагов не видно и не бьют - стоим и восстанавливаемся
                    if critical and not om.in_bush(feet):    # лечиться спокойнее в кустах
                        nb = om.nearest_bush(feet, in_gas)
                        if nb and math.hypot(nb[0] - feet[0], nb[1] - feet[1]) / w < 0.25:
                            way, move = nb, (nb[0] - feet[0], nb[1] - feet[1])
                state = f"RETREAT hp={hp:.2f}" if hp is not None else "RETREAT"
                if cfg["aim"] and not critical and active and enemies_conf and now - last["fire"] > cfg["fire_every"]:
                    fire_at(min(enemies_conf, key=dist_))      # отступаем, но огрызаемся
                if cfg["super_type"] == "slow" and btn.sup is not False and active and enemies_conf and now - last["super"] > cfg["super_every"]:
                    ce = min(enemies_conf, key=dist_)          # догоняют - замедляем и уходим
                    if dist_(ce) < 0.24 and line_to(ce)[0] == "clear":
                        aim_at(rect, *center(ce))
                        keys.tap("e"); last["super"] = now
                if critical:
                    state = f"СПАСАЮСЬ hp={hp_num if hp_num is not None else '?'}"
                    ce = min(enemies_conf, key=dist_) if enemies_conf else None
                    if active and ce is not None:
                        cd = dist_(ce)
                        # враг достаёт нас - значит, лечения всё равно нет: отходим и стреляем (ходьбе это не мешает)
                        if cd < R and now - last["fire"] > cfg["fire_every"] and (cfg["aim"] or cfg["through_walls"] or cd < 0.045 or om.los(feet, (center(ce)[0], center(ce)[1] + fdy))):
                            fire_at(ce)
                        if cfg["super_type"] in ("jump", "charge") and btn.sup is not False and cd < 0.2 and way is not None and now - last["super"] > cfg["super_every"]:
                            d_ = math.hypot(way[0] - feet[0], way[1] - feet[1])
                            if d_ / w > 0.12 and (cfg["super_type"] == "jump" or charge_ok(way[0] - feet[0], way[1] - feet[1], 0)):      # супер, если накопился, - чтобы отпрыгнуть
                                aim_at(rect, *way)
                                keys.tap("e"); last["super"] = now
                target = None
            elif match and hp is not None:
                match["hp_min"] = min(match["hp_min"], hp)

            # --- газ важнее всего ---
            if gas_min < cfg["gas_danger"]:
                escaping = True
            elif gas_min > cfg["gas_danger"] + cfg["gas_exit_margin"]:
                escaping = False                   # отошли с запасом - можно снова к целям
            # --- щит (Гас): на себя, когда бьют или враг подошёл вплотную (щит ещё и отталкивает), иначе раненому союзнику
            if cfg["super_type"] == "shield" and btn.sup is not False and active and battle_ok and now - last["super"] > cfg["super_every"]:
                e_d = min((dist_(d) for d in enemies_conf), default=9.0)
                was = [v for t_, v in hp_hist if 0.5 < now - t_ <= 1.3]
                hit = hp is not None and was and float(np.median(was)) - hp > 0.07
                who = None
                if e_d < 0.14 or (now < alarm[0] and not escaping) or (e_d < 0.42 and (critical or hit or (hp is not None and hp < cfg["shield_hp"]))):
                    who = "себе"
                elif (hp is None or hp >= 0.6) and now - last.get("ally_shield", 0) > cfg["ally_shield_every"]:
                    for d in allies_conf:                 # изредка: союзника рядом бьют, а у нас всё спокойно
                        bar = my_hp_bar(img, d[2:6], "blue") if dist_(d) < 0.33 else None
                        if bar and bar[0] / w < 0.45 * 0.048 and any(
                                math.hypot(center(e)[0] - center(d)[0], center(e)[1] - center(d)[1]) / w < 0.3 for e in enemies_conf):
                            who = d
                            break
                if who is not None:
                    if now - last["hyper"] > cfg["hyper_every"] and btn.hyp is not False:
                        keys.tap("q"); last["hyper"] = now
                    if who == "себе":
                        keys.super_self()                # просто нажатие на кнопку супера, без направления
                    else:
                        aim_at(rect, *center(who))
                        keys.tap("e")
                        last["ally_shield"] = now
                    last["super"] = now
                    state += " +щит себе" if who == "себе" else " +щит союзнику"
            probe, probes = shot_["probe"], probes + shot_["n"]
            route_ang = None
            if escaping:
                state, hurry = f"ESCAPE GAS g={gas_min:.2f}", True
                route_ang = pilot.out_of_gas(feet, now, cfg["gas_danger"] + cfg["gas_exit_margin"] + 0.02)
                if route_ang is None:
                    route_ang = math.atan2(gas_away[1], gas_away[0])
                move, target, way = (math.cos(route_ang), math.sin(route_ang)), None, None
                if match:
                    match["gas_time"] += dt

            # --- упёрлись? нажимаем полсекунды, а карта почти не двигается ---
            motion.append((now, cdx, cdy, feet[0], feet[1], bool(keys.held) and active and bool(mes), cam_ok))
            motion = [p for p in motion if now - p[0] < min(cfg["stuck_window"], 0.55)]
            if (len(motion) > 4 and all(p[5] for p in motion) and sum(p[6] for p in motion) >= 0.8 * len(motion)
                    and now - motion[0][0] > 0.42):
                gone, q_ = 0.0, motion[0]                # пройденный путь кусками по 3 кадра (дрожание рамки не считаем)
                for k_ in range(3, len(motion) + 2, 3):
                    p_ = motion[min(k_, len(motion) - 1)]
                    i_ = motion.index(q_)
                    gone += math.hypot(p_[3] - q_[3] - sum(z[1] for z in motion[i_ + 1:motion.index(p_) + 1]),
                                       p_[4] - q_[4] - sum(z[2] for z in motion[i_ + 1:motion.index(p_) + 1]))
                    q_ = p_
                if gone / w < 0.016 and pilot.dir is not None:
                    a_ = pilot.dir * math.pi / 4                # упёрлись: что перед нами?
                    om.blame((feet[0] + math.cos(a_) * 0.02 * w, feet[1] + math.sin(a_) * 0.02 * w),
                             (feet[0] + math.cos(a_) * 0.06 * w, feet[1] + math.sin(a_) * 0.06 * w), 1)
                    pilot.hit_wall(feet, now)
                    motion.clear()
                    if match:
                        match["stuck"] += 1
            # --- не можем дойти до цели (стена, вода) - на время бросаем её, а не топчемся ---
            pos_ = pilot.world(feet)
            goal_d = math.hypot(target[0] - mx, target[1] - my) / w if target else None
            far_enough = goal_d is not None and goal_d > (R * 0.8 if state.startswith(("chase", "fight")) else 0.06)
            if not escaping and not retreating and far_enough and move != (0.0, 0.0) \
                    and state.startswith(("chase", "box", "pickup", "кубик", "fight-обход", "follow")):
                if prog and math.hypot(target[0] - prog[0], target[1] - prog[1]) / w < 0.08:
                    prog[0], prog[1] = target
                    prog[4].append((now, pos_[0], pos_[1]))
                    prog[4] = [q for q in prog[4] if now - q[0] < cfg["give_up_time"]]
                    # топчемся на пятачке (а не обходим стену - при обходе мы перемещаемся, хоть и не к цели)
                    spread = max(math.hypot(q[1] - pos_[0], q[2] - pos_[1]) for q in prog[4]) / w
                    if goal_d < prog[2] - 0.02:
                        prog[2], prog[3] = goal_d, now
                    elif (now - prog[3] > cfg["give_up_time"] and spread < 0.07) or now - prog[3] > 10.0:
                        ignore.append([target[0], target[1], now + 8.0])
                        log(f"Не могу подойти к цели ({state.split()[0]}) - топчусь на месте, пока ищу другую")
                        if state.startswith("pickup"):
                            pickup = None
                        if state.startswith("кубик"):
                            cubes.skip_current(now)
                        prog = None
                        pilot.drop_goal(now, target)
                else:
                    prog = [target[0], target[1], goal_d, now, [(now, pos_[0], pos_[1])]]
            else:
                prog = None

            # --- маршрут: к точке идём по карте в обход стен и газа, в драке - прямо
            if route_ang is None and move != (0.0, 0.0):
                route_ang = pilot.route(feet, way, now, kind=state.split()[0]) if way else math.atan2(move[1], move[0])

            # --- ничего не делаем дольше 2.5 с (не отступаем, не ждём восстановления) - шевелимся ---
            if active and not retreating and (route_ang is not None or now - last["fire"] < 1.0):
                last_act = now
            if idle_ok:
                last_act = now
            if active and not retreating and now - last_act > 2.5 and route_ang is None:
                if box_track and now - box_track[2] < 2 and math.hypot(box_track[0] - mx, box_track[1] - my) / w < R:
                    if now - last["fire"] > cfg["fire_every"] and (cfg["through_walls"] or om.los(feet, (box_track[0], box_track[1] + fdy))):
                        keys.tap("space"); last["fire"] = now    # стоим у ящика - бьём его
                    route_ang = math.atan2(box_track[1] - my, box_track[0] - mx)
                else:
                    route_ang = pilot.route(feet, pilot.patrol(feet, now), now, kind="wander")
                state += " шевелюсь"

            held = pilot.press(route_ang if active else None, feet, now, hurry)
        else:
            held = set()
        keys.set_move(held if active else set())

        # --- статус ---
        frames += 1
        if now - t_fps >= 1:
            fps, frames, t_fps = frames / (now - t_fps), 0, now
        if now - last["status"] > 1.0:
            last["status"] = now
            st = {"t": time.strftime("%H:%M:%S"), "active": active, "in_battle": in_battle, "mode": cfg["mode"],
                  "state": state, "me_visible": bool(mes), "enemies": len(enemies), "enemies_reachable": len(enemies_ok),
                  "boxes": len(boxes), "cubes": len(cubes.items), "cubes_taken": cubes.taken, "hp": round(hp, 2) if hp is not None else None,
                  "retreating": retreating, "duel": duel, "fight_back": fight_back, "walls_known": om.walk is not None, "gas_nearest": round(gas_min, 3) if gas_min < 9 else None, "fps": round(fps, 1), "speed": prof.text}
            try:
                with open(STATUS_PATH + ".tmp", "w", encoding="utf-8") as f:
                    json.dump(st, f, ensure_ascii=False)
                os.replace(STATUS_PATH + ".tmp", STATUS_PATH)
            except OSError:
                pass
            gas_txt = f"{gas_min:.2f}" if gas_min < 9 else "-"
            hp_txt = f"{hp:.2f}" if hp is not None else "-"
            log(f"{'АКТИВЕН' if active else 'ждёт  '} {state:30s} hp={hp_txt} враги={len(enemies)} ящики={len(boxes)} "
                f"газ={gas_txt} keys={''.join(sorted(keys.held)) or '-'} fps={fps:.0f}")

        prof.lap("решение")
        prof.frame()
        # --- картинка (рисуем на уменьшенной копии и не каждый кадр - так быстрее) ---
        if now - last.get("vis", 0) < 1.0 / max(cfg["preview_fps"], 1):
            continue
        last["vis"] = now
        pw = cfg["preview_w"]
        k = pw / w
        vis = cv2.resize(img, (pw, int(h * k)), interpolation=cv2.INTER_AREA)
        om.overlay(vis)
        if len(gx):
            gm = cv2.resize(gmask, (vis.shape[1], vis.shape[0]), interpolation=cv2.INTER_NEAREST) > 0
            vis[gm] = (vis[gm] // 2 + np.array([127, 0, 127], np.uint8))
        P = lambda x, y: (int(x * k), int(y * k))
        for cls, s_, x1, y1, x2, y2 in dets:
            col = {"me": (80, 220, 80), "ally": (255, 200, 60), "enemy": (60, 60, 255), "box": (0, 200, 255)}.get(cls, (255, 0, 255))
            cv2.rectangle(vis, P(x1, y1), P(x2, y2), col, 2)
        cv2.circle(vis, P(mx, my), int(R * w * k), (200, 200, 200), 1)
        if target:
            cv2.line(vis, P(mx, my), P(*target), (0, 255, 255), 2)
        if ally_track and cfg["follow_ally"]:
            cv2.circle(vis, P(ally_track[0], ally_track[1]), int(cfg["ally_far"] * w * k), (255, 200, 60), 1)
        if move != (0.0, 0.0):
            mv = norm(move)
            cv2.arrowedLine(vis, P(mx, my), P(mx + mv[0] * 150, my + mv[1] * 150), (255, 255, 0), 2)
        label = "PAUSED" if paused else ("ACTIVE" if active else "WAIT (click BlueStacks)")
        cv2.putText(vis, f"{label} [{cfg['mode']}] {state} fps {fps:.0f}", (8, vis.shape[0] - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
        if state.startswith("ESCAPE") and now - last.get("gas_shot", 0) > 10 and cfg["debug_shots"] != "off":
            last["gas_shot"] = now              # кадр для проверки: правда ли там газ
            os.makedirs(os.path.join(ROOT, "debug"), exist_ok=True)
            cv2.imwrite(os.path.join(ROOT, "debug", time.strftime("gas_%H%M%S.jpg")), vis)
        cv2.imshow("bot", vis)
        cv2.waitKey(1)
        prof.lap("окно")

    keys.release_all()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        err = traceback.format_exc()
        print(err)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(err)
    finally:
        try:
            for k in SC.values():
                _send(k, True)
        except Exception:
            pass
