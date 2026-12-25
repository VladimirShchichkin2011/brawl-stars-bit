"""Командир-агент (v6.9.2): модель читает сообщение владельца, сама решает, что делать, и вызывает инструменты.

Кто за что отвечает:
  * МОДЕЛЬ понимает просьбу, выбирает инструмент, читает его результат и отвечает своими словами;
  * КОД (инструменты) нажимает кнопки и проверяет результат по экрану. Модель не может объявить «готово» сама:
    если она пишет, что что-то сделала, а инструмент этого не подтвердил, ответ возвращается ей на переделку.
Модель маленькая, поэтому протокол простой: каждый ответ - один JSON {"say": ..., "tool": ..., "args": {...}}.
"""
import json
import re

import goals

MAX_STEPS = 5

SYSTEM = """Ты - командир бота для игры Brawl Stars. Владелец пишет тебе в чат. Быстрый бот сам играет бои, ты им управляешь через инструменты.
Говори по-русски, живо, просто и коротко (1-4 предложения), на «ты». Прайм - каждая 1000 кубков на одном бойце: первый - 1000, второй - 2000 и так далее. Кубки считай полные: прайм и ещё 500 - это 1500.

Отвечай ВСЕГДА одним JSON и ничем больше:
{"say": "что сказать владельцу", "tool": "имя инструмента или null", "args": {}}
Нужно действие - укажи tool, "say" оставь пустым. Получишь результат - тогда ответь владельцу с "tool": null.

Инструменты:
- push: набрать кубки на бойце (сам выберет бойца в игре, запустит бота и доведёт до конца). args: {"brawler": id, "cups": до скольки, ЛЮБОЕ число: 300, 1000, 1500, 4000; не сказали - 1000}. Просят «ещё 200» - вместо cups дай "more": 200. Просят без лимита, без остановки, пока не скажут «стоп» - дай "endless": true и не называй число. Назвали несколько бойцов или класс - вызови по разу для каждого.
- select_brawler: выбрать (поставить, сменить, переключить, «настроить на») бойца в игре, без боёв. ЛЮБОГО бойца игры, не только из списка ниже. args: {"brawler": id или имя по-русски}
- goal: управлять текущей целью. args: {"action": "pause" | "resume" | "cancel"}
- status: подробная статистика: места, победы, кубки за час и за день. args: {}
- look: что сейчас на экране игры. args: {}
- style: только манера игры (агрессивнее, осторожнее, ломать ящики). К выбору бойца отношения не имеет. args: {"mode": "aggressive" | "defensive" | "farm" | "auto"}
- rewards: собрать ВСЕ готовые бесплатные награды: Бравл Пасс, дорога кубков, дорога старр, квесты, ежедневная серия. args: {}
- upgrade: прокачать бойца за монеты и очки силы. args: {"brawler": id или имя, "what": "all" | "level" | "gadget" | "star" | "gear" | "hyper"}. level - уровень силы, gadget - гаджет, star - звёздная (пассивная) сила, gear - снаряжение, hyper - гиперзаряд, all - всё по порядку, на что хватит.
- menu: просто походить по меню игры: открыть и прочитать экран (квесты, Бравл Пасс, почта, новости). args: {"task": "что открыть или сделать"}

Играть и набирать кубки (push) ты умеешь только этими бойцами (id - имя, класс): BRAWLERS. Остальных можешь только выбрать в игре.
Чего пока нет: магазин и покупки за гемы или деньги (их ты не делаешь никогда), сборки, новые бойцы, другие режимы кроме столкновения. Просят - честно скажи, что пока не умеешь, и сделай то, что можешь.

Правила:
1. Не говори, что сделал что-то, пока инструмент не ответил ok: true. Вышла ошибка - скажи, какая.
2. Числа бери только из результатов инструментов и раздела «Сейчас». Не выдумывай.
3. Просто вопрос или разговор - отвечай без инструмента, по разделу «Сейчас». Не знаешь - скажи, что не знаешь.
4. Кубки набирают («пушат») через push, а прокачивают («вкачивают») уровень силы и вещи через upgrade: это разные дела. Просят и то и другое - сначала upgrade, потом push. Прокачивай только когда просят: монеты назад не вернуть.
5. Упрекают в ошибке - признай её коротко и предложи, что сделать сейчас.

Примеры:
Владелец: «поставь эдгара» -> {"say": "", "tool": "select_brawler", "args": {"brawler": "edgar"}}
Владелец: «настрой бойца на шелли, а то там кто-то другой» -> {"say": "", "tool": "select_brawler", "args": {"brawler": "shelly"}}
Владелец: «поменяй бойца на Леона» -> {"say": "", "tool": "select_brawler", "args": {"brawler": "Леон"}}
Владелец: «играй злее» -> {"say": "", "tool": "style", "args": {"mode": "aggressive"}}
Владелец: «как успехи?» -> {"say": "", "tool": "status", "args": {}}
Владелец: «запушишь мне прайм на шелли?» -> {"say": "", "tool": "push", "args": {"brawler": "shelly", "cups": 1000}}
Владелец: «вкачай Фрэнка до 11 силы» -> {"say": "", "tool": "upgrade", "args": {"brawler": "Фрэнк", "what": "level"}}
Владелец: «купи леону гаджет» -> {"say": "", "tool": "upgrade", "args": {"brawler": "Леон", "what": "gadget"}}
Владелец: «забери все награды» -> {"say": "", "tool": "rewards", "args": {}}
Владелец: «запушь фрэнка на 1500» -> {"say": "", "tool": "push", "args": {"brawler": "frank", "cups": 1500}}
Владелец: «пушь булла без остановки» -> {"say": "", "tool": "push", "args": {"brawler": "bull", "endless": true}}
Владелец: «набей ещё 200 на булле» -> {"say": "", "tool": "push", "args": {"brawler": "bull", "more": 200}}
Владелец: «стоп» -> {"say": "", "tool": "goal", "args": {"action": "cancel"}}
Владелец: «сделай паузу» -> {"say": "", "tool": "goal", "args": {"action": "pause"}}

Сейчас:
STATE"""

NARRATE = """Ты - командир бота для Brawl Stars и пишешь владельцу в чат о том, что ты сделал. Всё в факте делал ты сам, говори «я». Перескажи факт своими словами, как живой человек: по-русски, 1-3 коротких предложения, к владельцу на «ты».
Сохрани все числа и имена и причину, если она есть. Ничего не добавляй от себя: ни новых чисел, ни обещаний. Если в факте сказано, что написать, чтобы продолжить, - передай это дословно.
Факт: FACT
Ответь одним JSON: {"say": "..."}"""

# слова о сделанном: такие фразы можно говорить, только если инструмент подтвердил
DONE = re.compile(r"\b(выбрал[аи]?|выбран[аоы]?|запустил[аи]?|запущен[аоы]?|начал[аи]?|начинаю|поставил[аи]?|поставлен[аоы]?|сделал[аи]?|"
                  r"сделано|готово|переключил[аи]?|включил[аи]?|остановил[аи]?|взят[аоы]?|забрал[аи]?|собрал[аи]?|прокачал[аи]?|вкачал[аи]?|улучшил[аи]?|купил[аи]?|отменил[аи]?|пушу|запускаю|выбираю|ставлю)\b", re.I)
STYLE = re.compile(r"играй|агресс|осторож|злее|смелее|аккуратн|ящик|стиль|манер|режим|дави|прячь", re.I)
TOOLS = ("push", "select_brawler", "goal", "status", "look", "style", "menu", "rewards", "upgrade")
ACTIONS = ("push", "select_brawler", "goal", "style", "menu", "rewards", "upgrade")
UPGRADE = re.compile(r"прокач|вкач|\bкача|улучш|ап(ни|грейд)|купи|повыс|подними|возьми", re.I)
WHAT = {"gadget": r"г[ао]д?джет|газет", "star": r"зв[её]здн\w* сил|пассив|\bзс\b", "gear": r"снаряжен|\bгир|шестер", "hyper": r"гипер",
        "level": r"уровен|уровн|\d+\s*(-?\w{1,2})?\s*сил|сил[ыу]\s*до|до\s*\d{1,2}\b(?!\d)|\bлвл"}


def parse(text):
    """Первый разумный JSON из ответа модели. Нет JSON - считаем ответ просто словами."""
    text = text.split("</think>")[-1].strip()
    text = re.sub(r"^```(json)?|```$", "", text.strip(), flags=re.M).strip()
    for i in [m.start() for m in re.finditer(r"\{", text)]:
        try:
            d, _ = json.JSONDecoder().raw_decode(text[i:])
        except ValueError:
            continue
        if isinstance(d, dict) and ("say" in d or "tool" in d):
            tool = d.get("tool")
            tool = tool.strip() if isinstance(tool, str) else None
            return {"say": str(d.get("say") or "").strip(), "tool": tool if tool and tool.lower() not in ("null", "none", "") else None,
                    "args": d.get("args") if isinstance(d.get("args"), dict) else {}}
    return {"say": "" if "{" in text[:3] else text, "tool": None, "args": {}, "plain": True}


def numbers(t):
    return set(re.findall(r"\d+", t))


class Agent:
    """llm(messages) -> текст; tools: {имя: функция(args) -> dict}; brawlers: {id: имя}; mentioned(текст) -> [id бойцов].
    brawlers - кем бот умеет играть, everyone - все бойцы игры."""
    def __init__(self, llm, tools, brawlers, classes, mentioned, state, log=lambda r: None, everyone=None):
        self.names = {**(everyone or {}), **brawlers}
        self.llm, self.tools, self.brawlers, self.classes = llm, tools, brawlers, classes
        self.mentioned, self.state, self.log = mentioned, state, log

    def system(self):
        who = ", ".join(f"{b} - {n}, {self.classes.get(b, '?')}" for b, n in self.brawlers.items())
        return SYSTEM.replace("BRAWLERS", who).replace("STATE", self.state())

    def guard(self, tool, args, said, message):
        """Причина не выполнять вызов или None. said - что владелец писал в последних сообщениях."""
        if tool not in TOOLS:
            return f"нет инструмента «{tool}», есть только: {', '.join(TOOLS)}"
        if tool == "upgrade":                          # тратим монеты: просьба должна быть от владельца, и вещь - та, что он назвал
            if not UPGRADE.search(message) and not (len(message) < 40 and UPGRADE.search(said)):
                return "владелец не просил прокачивать или покупать. Без просьбы монеты не трать"
            named = [k for k, rx in WHAT.items() if re.search(rx, message, re.I)]
            if len(named) > 1 and "level" in named:
                named = [k for k in named if k != "level" or re.search(r"уров|лвл|сил[ыу] до", message, re.I)]
            w = str(args.get("what") or "all").strip().lower()
            args["what"] = named[0] if len(named) == 1 else w if w in (named or (*WHAT, "all")) else named[0] if named else "all"
            lv = re.search(r"до\s*(\d{1,2})\b", message)
            args["level"] = int(lv.group(1)) if lv and 2 <= int(lv.group(1)) <= 11 else 11
        if tool in ("push", "select_brawler", "upgrade"):
            b = str(args.get("brawler") or "").strip().lower()
            b = next((k for k, n in self.names.items() if b in (k, n.lower())), b)
            if b not in self.names:                    # «булла», «Bulla», «leonа»: понимаем и с ошибками
                near = self.mentioned(b) or self.mentioned(message)
                if len(near) != 1:
                    return f"бойца «{args.get('brawler')}» в игре нет. Переспроси владельца, кого он имел в виду"
                b = near[0]
            now = self.mentioned(message)
            if len(now) == 1 and b != now[0]:          # назвал одного, а модель взяла другого - верим владельцу
                b = now[0]
            if tool == "push" and b not in self.brawlers:
                return (f"играть за бойца {self.names[b]} ты пока не умеешь: для него нет настроек боя. Кубки набирать можешь только на: "
                        f"{', '.join(self.brawlers.values())}. Скажи это и предложи просто выбрать его в игре")
            if b not in self.mentioned(said):
                return f"владелец не называл бойца {self.names[b]}. Вызывай только того, кого он назвал, или спроси, кого он имел в виду"
            args["brawler"] = b
        if tool == "push":                             # число - то, что назвал владелец, а не то, что запомнила модель
            w = goals.wanted(message)
            if w:
                args.pop("cups", None)
                args.pop("more", None)
                args.pop("endless", None)
                args[w[0]] = w[1]
        if tool == "style" and self.mentioned(message) and not STYLE.search(message):
            n = ", ".join(self.names[b] for b in self.mentioned(message))
            return f"владелец говорит о бойце ({n}), а не о манере игры. Выбрать бойца - select_brawler, набрать кубки - push"
        return None

    def left(self, done, message):
        """Кого из названных в этом сообщении ещё не поставили в цель."""
        have = {a.get("brawler") for t, a, r in done if t == "push"}
        return [b for b in self.mentioned(message) if b not in have and b in self.brawlers] if have else []

    def run(self, history, message):
        """-> (ответ владельцу, [(инструмент, аргументы, результат)])"""
        msgs = [{"role": "system", "content": self.system()}]
        msgs += [{"role": h["role"], "content": h["content"]} for h in history[-8:]
                 if h.get("role") in ("user", "assistant") and isinstance(h.get("content"), str)]
        msgs.append({"role": "user", "content": message})
        said = " ".join([h["content"] for h in history[-6:] if h.get("role") == "user" and isinstance(h.get("content"), str)] + [message])
        done, fixes, seen = [], 0, set()
        for _ in range(MAX_STEPS + 3):
            raw = self.llm(msgs)
            a = parse(raw)
            self.log({"event": "agent", "answer": {k: v for k, v in a.items() if v}})
            if a["tool"]:
                key = (a["tool"], json.dumps(a["args"], sort_keys=True, ensure_ascii=False))
                bad = "ты это уже вызывал, результат выше. Теперь ответь владельцу" if key in seen else self.guard(a["tool"], a["args"], said, message)
                failed = next((d for d in done if d[0] in ("push", "select_brawler") and not d[2].get("ok")), None)
                if failed and a["tool"] in ACTIONS and a["tool"] != failed[0]:
                    bad = f"обходных путей нет. Расскажи владельцу об ошибке: {failed[2].get('error')}"
                if len(done) >= MAX_STEPS:
                    bad = "хватит действий, ответь владельцу"
                seen.add(key)
                if bad:
                    fixes += 1
                    res = {"ok": False, "error": bad}
                else:
                    try:
                        res = self.tools[a["tool"]](a["args"])
                    except Exception as e:
                        res = {"ok": False, "error": str(e)[:300]}
                    done.append((a["tool"], a["args"], res))
                    if a["tool"] == "push" and res.get("ok"):
                        rest = self.left(done, message)
                        if rest:
                            res = dict(res, next=f"владелец назвал ещё {', '.join(self.brawlers[b] for b in rest)}: вызови push и для {rest[0]}")
                        if re.search(r"прокач|вкач|улучш", message, re.I) and not any(d[0] == "upgrade" for d in done):
                            res = dict(res, note="прокачку ты не делал, а теперь цель уже выполняется. Скажи владельцу честно: прокачаешь, когда он поставит паузу")
                    self.log({"event": "agent_tool", "tool": a["tool"], "args": a["args"], "result": res})
                msgs += [{"role": "assistant", "content": json.dumps({"say": "", "tool": a["tool"], "args": a["args"]}, ensure_ascii=False)},
                         {"role": "user", "content": f"РЕЗУЛЬТАТ {a['tool']}: {json.dumps(res, ensure_ascii=False)[:1500]}\n"
                                                     "Если нужно ещё действие - вызови инструмент, иначе ответь владельцу (tool: null)."}]
                if fixes > 4:
                    break
                continue
            rest = self.left(done, message)
            if rest and all(r.get("ok") for t, _, r in done if t == "push") and fixes < 3:
                why = f"ты поставил цель не всем, кого назвал владелец. Вызови push для {rest[0]}"
            else:
                why = self.lie(a["say"], done, message) if a["say"] else "ты ничего не сказал владельцу"
            if why is None:
                return a["say"], done
            fixes += 1
            if fixes > 3:
                break
            msgs += [{"role": "assistant", "content": json.dumps({"say": a["say"], "tool": None, "args": {}}, ensure_ascii=False)},
                     {"role": "user", "content": f"ПРОВЕРКА: {why}. Исправь и ответь снова одним JSON."}]
        return self.plain(done), done

    def lie(self, say, done, message):
        """Говорит ли модель о том, чего не было? -> что не так или None."""
        acted = [d for d in done if d[0] in ACTIONS]
        ok = [d for d in acted if d[2].get("ok")]
        m = DONE.search(say)
        negated = m and re.search(r"\b(не|нельзя|пока не|чтобы)\b[^.!?]{0,25}$", say[:m.start()], re.I)
        ask = m and "?" in say[m.start():]
        quote = m and not acted and m.group(0)[:5].lower() in message.lower()         # владелец сам сказал это слово, отвечаем про него
        if m and not negated and not ask and not quote and not ok:
            if acted:
                return f"ты пишешь «{m.group(0)}», но инструмент ответил ошибкой: {acted[-1][2].get('error')}. Скажи владельцу правду об ошибке"
            if self.state_says(m.group(0)):
                return None
            return f"ты пишешь «{m.group(0)}», но ни один инструмент не вызывал. Вызови нужный инструмент или не говори, что это сделано"
        early = re.search(r"\b(выполнен[аоы]?|взят[аоы]?|готово|сделано|заверш[её]н[аоы]?|выбран[аоы]?)\b", say, re.I)
        if early and ok and all(d[0] == "push" for d in ok) and not re.search(r"\b(не|ещё не|когда|как только|пока)\b[^.!?]{0,30}$", say[:early.start()], re.I):
            return f"ты пишешь «{early.group(0)}», но работа только началась: боец ещё не выбран и кубки не набраны. Скажи, что приступаешь"
        up = re.search(r"прокач\w*|улучш\w*", say, re.I)
        if up and any(d[0] == "push" for d in ok) and not any(d[0] == "upgrade" for d in done) and not re.search(r"\bне\b", say, re.I):
            return "ты никого не прокачивал, не говори об этом. Ты будешь набирать кубки"
        bad_up = next((d for d in done if d[0] == "upgrade" and not d[2].get("ok")), None)
        if bad_up and up and not re.search(r"\bне\b|\bнет\b|нечего|уже", say, re.I):
            return f"прокачка не получилась: {bad_up[2].get('error')}. Скажи об этом прямо"
        if acted and not ok and not re.search(r"\bне\b|\bне(т|льзя)\b|ошибк", say, re.I):
            return f"действие не получилось: {acted[0][2].get('error')}. Скажи об этом прямо"
        known = numbers(self.state() + message + "1000" + json.dumps([d[2] for d in done], ensure_ascii=False))
        extra = {n for n in numbers(say) if len(n) >= 3 and n not in known}
        if extra:
            return f"чисел {', '.join(sorted(extra))} нет ни в результатах, ни в разделе «Сейчас». Не выдумывай числа"
        return None

    def state_says(self, word):
        """Бот и правда сейчас играет по цели - тогда «начал», «запустил» про неё говорить можно."""
        return "играю" in self.state() and re.match(r"запус|запущ|нач|пуш", word, re.I) is not None

    def plain(self, done):
        """Модель так и не справилась с ответом - говорим фактами, без неё."""
        if not done:
            return "Не понял тебя, честно. Скажи проще, например: «запушь прайм на Гасе» или «поставь Эдгара»."
        t, a, r = next((d for d in reversed(done) if d[0] in ACTIONS), done[-1])
        if t in ("status", "look"):
            return "Запутался в ответе. Вот что вижу: " + "; ".join(f"{k}: {v}" for k, v in r.items() if k not in ("ok", "texts"))
        return (r.get("text") or "Сделано.") if r.get("ok") else f"Не получилось: {r.get('error')}"


def narrate(llm, fact, others=()):
    """Новость словами модели. Проверяем: те же числа, никакой чужой боец, не объявила прайм сама. Не сошлось - сам факт."""
    try:
        say = parse(llm([{"role": "user", "content": NARRATE.replace("FACT", fact)}]))["say"]
    except Exception:
        return fact
    good = (0 < len(say) < 600 and numbers(say) <= numbers(fact)
            and not any(o.lower() in say.lower() and o.lower() not in fact.lower() for o in others)
            and not (re.search(r"взят|выполнен", say, re.I) and not re.search(r"взят|выполнен", fact, re.I)))
    if any(o.lower() in fact.lower() and o.lower() not in say.lower() for o in others) or re.search(r"\bты\b.{0,12}\b(взял|набрал|нажал|остановил|сыграл|сейчас)", say, re.I):
        good = False                              # потеряла имя бойца или приписала свою работу владельцу
    # главное число (кубки) должно остаться, команды в кавычках - дословно
    main = re.search(r"\d{2,4}(?= кубк)", fact)
    if main and main.group(0) not in say:
        good = False
    if any(c not in say for c in re.findall(r"«(продолжи[^»]*)»", fact)[:1]):
        good = False
    return say if good else fact
