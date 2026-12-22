"""Проверяет позиции сайта в Яндексе и Google и хранит историю в CSV."""
import argparse
import csv
import os
import re

from prcy_free import Prcy, PrcyError, cli

NAMES = {"yandexLive": "Яндекс", "google": "Google"}
FIELDS = ["date", "engine", "region", "device", "top", "phrase", "position", "url"]


def read_history(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("domain")
    parser.add_argument("phrases", nargs="+", help="фразы, каждая в кавычках")
    parser.add_argument("--engine", choices=["yandex", "google", "both"], default="both")
    parser.add_argument("--yandex-region", type=int, default=225, help="225 — Россия, 213 — Москва")
    parser.add_argument("--google-region", type=int, default=2643, help="2643 — Россия, 1011969 — Москва")
    parser.add_argument("--device", choices=["desktop", "mobile"], default="desktop")
    parser.add_argument("--top", type=int, choices=[10, 20, 50, 100], default=10, help="топ-20 вдвое дороже топ-10")
    parser.add_argument("--history", help="файл истории, по умолчанию positions-<домен>.csv")
    parser.add_argument("--max", type=float, default=6, help="сколько лимитов можно потратить")
    args = parser.parse_args()
    domain = re.sub(r"^https?://", "", args.domain.strip().lower()).split("/")[0]
    phrases = list(dict.fromkeys(" ".join(phrase.lower().split()) for phrase in args.phrases))
    regions = {"yandexLive": args.yandex_region, "google": args.google_region}
    engines = {"yandex": ["yandexLive"], "google": ["google"], "both": ["yandexLive", "google"]}[args.engine]
    path = args.history or f"positions-{domain}.csv"
    history = read_history(path)
    prcy = Prcy(args.max)
    tests = prcy.run("checkDomainKeywords", {
        "domain": domain, "keywords": phrases, "top": args.top,
        "searchOptions": [
            {"engine": engine, "region": regions[engine], "language": "ru", "device": args.device}
            for engine in engines
        ],
    })
    if "checkDomainKeywordsTool" not in tests:
        raise PrcyError("Позиции не пришли. Повторите запуск позже.")
    checked = tests["checkDomainKeywordsTool"]
    today = checked["updated"][:10]
    rows = []
    for item in checked["results"]["domainKeywordsPositions"]:
        for option, value in item["regions"].items():
            engine, region, device = option.split(":")
            value = value or {}
            rows.append({
                "date": today, "engine": engine, "region": region, "device": device, "top": str(args.top),
                "phrase": item["keyword"], "position": str(value.get("position") or ""), "url": value.get("url") or "",
            })
    same = ("engine", "region", "device", "phrase")
    print(f"{domain}, {today}, топ-{args.top}, {args.device}")
    for row in rows:
        before = [old for old in history if old["date"] < today and all(old[key] == row[key] for key in same)]
        place = row["position"] or f"нет в топ-{args.top}"
        note = "первая проверка"
        if before:
            last = max(before, key=lambda old: old["date"])
            was = last["position"] or f"не было в топ-{last['top']}"
            note = f"{last['date']}: {was}"
            if last["position"] and row["position"]:
                shift = int(last["position"]) - int(row["position"])
                note += f", {'выше на ' + str(shift) if shift > 0 else 'ниже на ' + str(-shift) if shift else 'без изменений'}"
            if last["url"] and row["url"] and last["url"] != row["url"]:
                note += f", раньше была другая страница: {last['url']}"
        print(f"{NAMES.get(row['engine'], row['engine'])}\t{row['phrase']}\t{place}\t{note}\t{row['url']}")
    fresh = {tuple(row[key] for key in same) for row in rows}
    kept = [old for old in history if old["date"] != today or tuple(old[key] for key in same) not in fresh]
    with open(path, "w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, FIELDS)
        writer.writeheader()
        writer.writerows(kept + rows)
    print(f"История: {path}")
    print(prcy.report())


if __name__ == "__main__":
    cli(main)
