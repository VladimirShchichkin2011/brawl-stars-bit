"""Статистика побед по results.jsonl (место в каждом матче читается с экрана итогов).
В одиночном столкновении: 1 место - победа, 1-4 - плюс к кубкам."""
import collections
import json
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
path = os.path.join(ROOT, "results.jsonl")
if not os.path.exists(path):
    print("Пока нет данных: results.jsonl появится после первого матча с ботом v5.")
    raise SystemExit
rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
by = collections.defaultdict(list)
for r in rows:
    by[r.get("brawler") or "?"].append(r["place"])
by["ВСЕ"] = [r["place"] for r in rows]
print(f"{'боец':12s} {'матчей':>7s} {'ср.место':>9s} {'1-е место':>10s} {'топ-4':>7s}   последние 10")
for b, pl in by.items():
    n = len(pl)
    print(f"{b:12s} {n:7d} {sum(pl) / n:9.1f} {sum(p == 1 for p in pl) / n:10.0%} {sum(p <= 4 for p in pl) / n:7.0%}   {pl[-10:]}")
