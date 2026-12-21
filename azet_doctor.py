#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A*Zet Doctor — доктор памяти питомца.

Диагностика снимка pet_memory.json без изменения структуры: дубликаты, сироты,
покрытие мостами, корректность next_id, факты без тегов. В режиме --fix мягко
чинит (с бэкапом): убирает точные дубликаты и пересчитывает next_id.

Запуск:  python azet_doctor.py pet_memory.json
Починка: python azet_doctor.py pet_memory.json --fix
Только stdlib. Ничего не отправляет наружу."""
import os, re, json, sys, time, shutil
from collections import Counter

def load(mem_path):
    try:
        with open(mem_path, encoding="utf-8") as fh:
            return json.load(fh), None
    except FileNotFoundError:
        return None, "файл не найден"
    except Exception as e:
        return None, "битый JSON: %s" % e

def hline(c="=", n=62):
    return c * n

def scan(data):
    facts = data.get("facts", [])
    quar = data.get("quarantine", [])
    bridges = data.get("bridges", {})
    log = data.get("dream_log", [])
    s = {"facts": len(facts), "quarantine": len(quar),
         "bridges": len(bridges), "dreams": len(log)}
    seen = {}
    for f in facts:
        h = f.get("hash") or ""
        if h:
            seen.setdefault(h, []).append(f.get("id"))
    s["dup_groups"] = sum(1 for v in seen.values() if len(v) > 1)
    s["dup_facts"] = sum(len(v) - 1 for v in seen.values() if len(v) > 1)
    bridged = set()
    for k in bridges:
        bridged.update(int(x) for x in re.findall(r"\d+", str(k)))
    s["bridged_facts"] = len(bridged)
    s["coverage_pct"] = 100.0 * len(bridged) / max(1, len(facts))
    s["orphans"] = len(facts) - len(bridged)
    max_id = max([f.get("id", 0) for f in facts + quar], default=0)
    s["next_id_ok"] = data.get("next_id", 1) >= max_id + 1
    s["tagless"] = sum(1 for f in facts if not f.get("tags"))
    tc = Counter()
    for f in facts:
        for t in f.get("tags", []):
            tc[t] += 1
    s["top_tags"] = tc.most_common(10)
    return s

def main():
    argv = sys.argv[1:]
    fixmode = "--fix" in argv
    args = [a for a in argv if a != "--fix"]
    path = args[0] if args else "pet_memory.json"
    data, err = load(path)
    print(hline())
    print("A*ZET DOCTOR — доктор памяти:", path)
    print(hline())
    if err:
        print("[!] ФАЙЛ НЕ ЧИТАЕТСЯ:", err)
        bak = path + ".bak"
        if os.path.exists(bak):
            print("[*] рядом есть бэкап %s — восстановите копией или запустите --fix" % bak)
        else:
            print("[*] бэкапа нет; посмотрите файлы вида *.fixbackup-* в той же папке")
        return 2
    s = scan(data)
    print("фактов: %d | в карантине: %d | мостов: %d | снов в журнале: %d" % (
        s["facts"], s["quarantine"], s["bridges"], s["dreams"]))
    print("мосты покрывают: %d фактов (%.1f%%) | сирот: %d" % (
        s["bridged_facts"], s["coverage_pct"], s["orphans"]))
    print("точных дубликатов: %d (групп: %d) | фактов без тегов: %d" % (
        s["dup_facts"], s["dup_groups"], s["tagless"]))
    print("next_id корректен:", "да" if s["next_id_ok"] else "НЕТ — нужен --fix")
    print("топ-теги: " + ", ".join("%s (%d)" % (k, v) for k, v in s["top_tags"]))
    advice = []
    if s["dup_facts"]:
        advice.append("есть точные дубликаты — запустите с --fix (уберёт с бэкапом)")
    if not s["next_id_ok"]:
        advice.append("next_id отстаёт от фактов — запустите с --fix")
    if s["tagless"]:
        advice.append("есть факты без тегов: они не попадают в сны — добавьте теги")
    if s["orphans"] > 0.9 * s["facts"]:
        advice.append("мостов мало: кормите точечно важными темами и укладывайте "
                      "спать — сеть связей растёт от снов")
    for a in advice:
        print("совет: " + a)
    if not advice:
        print("память здорова.")
    print(hline())
    if fixmode:
        stamp = time.strftime("%Y%m%d-%H%M%S")
        backup = "%s.fixbackup-%s" % (path, stamp)
        shutil.copyfile(path, backup)
        facts = sorted(data.get("facts", []), key=lambda x: x.get("id", 0))
        seen, keep, removed = set(), [], 0
        for f in facts:
            h = f.get("hash")
            if h and h in seen:
                removed += 1
                continue
            if h:
                seen.add(h)
            keep.append(f)
        data["facts"] = keep
        max_id = max([f.get("id", 0) for f in keep + data.get("quarantine", [])], default=0)
        data["next_id"] = max(max_id + 1, data.get("next_id", 1))
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
        print("[+] починка: убрано дубликатов %d, next_id=%d, бэкап: %s" % (
            removed, data["next_id"], backup))
    return 0

if __name__ == "__main__":
    sys.exit(main())
