#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A*Zet Scholar — исследователь по тегам: ищет знания в открытом интернете и
кормит ими память Анимы, чтобы потом собрать из памяти «агента-знатока».

Запуск:
  python anima_scholar.py --topic "искусственный интеллект" --tags "основы,структура,понятие,разработка"
  python anima_scholar.py --topic "..." --agent "Знаток ИИ"   # и сразу собрать помощника
  python anima_scholar.py --topic "..." --dry                 # только отчёт, память не трогает

Источники: Википедия (API, без ключей; --lang ru/en) и опционально поиск в интернете
(--web, DuckDuckGo HTML). Только stdlib. Память сохраняется атомарно (Anima_v5 >= 0.1.1).
Факты попадают с источником («wikipedia: Название»), дубликаты отсекаются по hash.
Релевантность: статья берётся, только если её название пересекается с темой или тегом.
Честность: агент отвечает только на то, что есть в памяти — «не знаю» остаётся «не знаю»."""
import argparse, json, os, re, sys, time
import urllib.request, urllib.parse

UA = "AZetScholar/0.1 (local-first research companion; stdlib-only)"

def http_get(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")

def wiki_api(lang, **params):
    url = "https://%s.wikipedia.org/w/api.php" % lang + "?" + urllib.parse.urlencode(
        dict(params, format="json"))
    return json.loads(http_get(url))

def wiki_search(topic, lang, limit=6):
    try:
        data = wiki_api(lang, action="query", list="search", srsearch=topic, srlimit=limit)
        return [r["title"] for r in data["query"]["search"]]
    except Exception as e:
        print("    [поиск не удался: %s]" % e)
        return []

def wiki_extract(title, lang):
    try:
        data = wiki_api(lang, action="query", prop="extracts", explaintext=1,
                        titles=title, redirects=1)
        for _, pg in data["query"]["pages"].items():
            return pg.get("extract") or ""
    except Exception as e:
        print("    [статья не получена: %s]" % e)
        return ""

def ddg_snippets(query, limit=3):
    try:
        url = "https://html.duckduckgo.com/html/?" + urllib.parse.urlencode({"q": query})
        html = http_get(url)
        out = []
        for m in re.finditer(r'class="result__snippet"[^>]*>(.*?)</a>', html, re.S):
            s = re.sub(r"<[^>]+>", "", m.group(1)).strip()
            if len(s) > 60:
                out.append(s)
        return out[:limit]
    except Exception:
        return []

def paragraphs(text, minlen=100, count=8):
    parts = [p.strip() for p in re.split(r"\n+", text) if p.strip()]
    return [p for p in parts if len(p) >= minlen and p.count(" ") > 8][:count]

def stems(text):
    """Ключевые стемы (префиксы 5+) — та же морфология, что в smart_query."""
    words = [w.replace("ё", "е") for w in re.findall(r"[a-zа-яё0-9]{4,}", text.lower())]
    return {w[:5] for w in words}

def main():
    ap = argparse.ArgumentParser(description="A*Zet Scholar: наполнение памяти по тегам")
    ap.add_argument("--topic", required=True, help="главная тема исследования")
    ap.add_argument("--tags", default="", help="доп. теги через запятую")
    ap.add_argument("--memory", default="pet_memory.json", help="файл памяти Анимы")
    ap.add_argument("--max", type=int, default=10, help="максимум статей на всю сессию")
    ap.add_argument("--lang", default="ru", help="язык Википедии (ru/en)")
    ap.add_argument("--web", action="store_true", help="дополнить поиском интернета (DuckDuckGo)")
    ap.add_argument("--agent", default="", help="собрать отсоединённого помощника с этим именем")
    ap.add_argument("--dry", action="store_true", help="только отчёт, память не менять")
    ap.add_argument("--daemon", action="store_true",
                    help="фоновый режим: раунды поиска с паузой, память растёт сама")
    ap.add_argument("--every", type=int, default=1800, help="пауза между раундами, сек")
    ap.add_argument("--rounds", type=int, default=0, help="число раундов (0 = до Ctrl+C)")
    args = ap.parse_args()

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from Anima_v5 import PetAgent

    topic_stems = stems(args.topic)
    tags = [args.topic] + [t.strip() for t in args.tags.split(",") if t.strip()]
    seen_tags = set()
    tags = [t for t in tags if not (t in seen_tags or seen_tags.add(t))]
    print("=" * 62)
    print("A*ZET SCHOLAR — исследователь по тегам")
    print("тема: %s | теги: %s | память: %s%s" % (
        args.topic, ", ".join(tags), args.memory, " | ПРОБНЫЙ ПРОГОН" if args.dry else ""))
    print("=" * 62)

    per_tag = max(2, args.max // len(tags))
    added_total = skipped_total = 0
    extract_cache = {}   # название -> текст статьи (не тянем дважды за сессию)
    ag = None if args.dry else PetAgent(memory_path=args.memory)
    if ag is not None:
        print("память до: %d фактов" % len(ag.facts))

    for tag in tags:
        query = tag if tag == args.topic else "%s %s" % (args.topic, tag)
        titles = wiki_search(query, args.lang, limit=per_tag + 2)
        tag_stems = stems(tag)
        allowed = topic_stems | tag_stems
        relevant = []
        for t in titles:
            if stems(t) & topic_stems:
                relevant.append(t)
            elif stems(t) & tag_stems:
                # совпадение только по тегу — подтверждаем темой в тексте статьи
                ext = extract_cache.get(t)
                if ext is None:
                    ext = extract_cache[t] = wiki_extract(t, args.lang)
                if stems(ext[:2000]) & topic_stems:
                    relevant.append(t)
        skipped_titles = [t for t in titles if t not in relevant]
        print("\n[%s] запрос: «%s» — найдено %d, релевантных %d%s" % (
            tag, query, len(titles), len(relevant),
            (" (отсеяно: %s)" % ", ".join(skipped_titles[:3]) if skipped_titles else "")))
        relevant.sort(key=lambda t: 0 if (stems(t) & tag_stems) else 1)
        for t in relevant[:per_tag]:
            if t in extract_cache:
                print("    ~ %s — уже в памяти этой сессии, пропуск" % t)
                continue
            ext = extract_cache[t] = wiki_extract(t, args.lang)
            paras = paragraphs(ext)
            if not paras:
                print("    . %s — текст не пригодился" % t)
                continue
            body = " ".join(paras)
            text = "Тема: %s — %s. %s" % (args.topic, tag, t + ". " + body)
            if args.dry:
                print("    [dry] %s — %d абзацев (%d символов)" % (t, len(paras), len(body)))
                added_total += len(paras)
            else:
                a, s = ag.feed_text(text, source="wikipedia: %s" % t)
                added_total += a
                skipped_total += s
                print("    + %s — добавлено фактов: %d (повторов: %d)" % (t, a, s))
            time.sleep(0.2)

    if args.web:
        print("\n[--web] поиск в интернете (DuckDuckGo):")
        for tag in tags:
            snips = ddg_snippets(tag if tag == args.topic else "%s %s" % (args.topic, tag))
            print("  [%s] сниппетов: %d" % (tag, len(snips)))
            for sn in snips:
                if not args.dry:
                    a, s = ag.feed_text(sn, source="web-поиск")
                    added_total += a
                    skipped_total += s

    if args.dry:
        print("\nитог (dry): ~%d кандидатов-фактов, память не менялась" % added_total)
        return 0
    if ag is not None:
        ag.state["facts_count"] = len(ag.facts)
        ag.save()
        print("\n" + "=" * 62)
        print("ИТОГ: добавлено фактов: %d, повторов отсечено: %d. Память: %s" % (
            added_total, skipped_total, args.memory))
        print("всего фактов теперь: %d" % len(ag.facts))
        tc = {}
        for f in ag.facts:
            for t in f.get("tags", []):
                tc[t] = tc.get(t, 0) + 1
        print("топ-теги памяти: " + ", ".join("%s (%d)" % (k, v) for k, v in
              sorted(tc.items(), key=lambda x: -x[1])[:12]))
        print("=" * 62)

    if args.daemon:
        seen, queries, round_no, extract_cache = set(), list(tags), 0, {}
        try:
            while args.rounds == 0 or round_no < args.rounds:
                round_no += 1
                print("\n== раунд %d, %s ==" % (round_no, time.strftime("%H:%M:%S")))
                print("запросы: " + ", ".join(queries))
                added = 0
                for q in queries:
                    titles = wiki_search(q, args.lang, limit=4)
                    allowed = topic_stems | stems(q)
                    rel = []
                    for t in titles:
                        if t in seen:
                            continue
                        if stems(t) & topic_stems:
                            rel.append(t)
                        elif stems(t) & allowed:
                            ext = extract_cache.get(t)
                            if ext is None:
                                ext = extract_cache[t] = wiki_extract(t, args.lang)
                            if stems(ext[:2000]) & topic_stems:
                                rel.append(t)
                    for t in rel[:2]:
                        if t in seen:
                            continue
                        ext = extract_cache.get(t)
                        if ext is None:
                            ext = extract_cache[t] = wiki_extract(t, args.lang)
                        paras = paragraphs(ext)
                        if not paras:
                            seen.add(t)
                            continue
                        a, s = ag.feed_text("Тема: %s. %s. %s" % (
                            args.topic, t, " ".join(paras)), source="wikipedia: %s" % t)
                        seen.add(t)
                        added += a
                        print("    + %s (+%d)" % (t, a))
                        time.sleep(0.2)
                for _ in range(2):
                    ag.dream()
                ag.state["facts_count"] = len(ag.facts)
                ag.save()
                print("  фактов: %d (+%d), сохранено атомарно" % (len(ag.facts), added))
                tc = {}
                for f in ag.facts:
                    for t in f.get("tags", []):
                        if len(t) >= 5:
                            tc[t] = tc.get(t, 0) + 1
                fresh = [t for t, _ in sorted(tc.items(), key=lambda x: -x[1])
                         if t not in seen and t not in queries][:3]
                queries = ([args.topic] + fresh)[:4]
                if args.rounds and round_no >= args.rounds:
                    break
                if added == 0:
                    print("  насыщение по этим запросам — жду интервал")
                time.sleep(args.every)
        except KeyboardInterrupt:
            print("\n[!] стоп по Ctrl+C — сохраняю память...")
        ag.state["facts_count"] = len(ag.facts)
        ag.save()
        print("[+] daemon остановлен. Фактов всего: %d, снов в журнале: %d" % (
            len(ag.facts), len(ag.dream_log)))
        return 0

    if args.agent:
        print("\nсборка агента «%s»..." % args.agent)
        gui_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pet_gui.py")
        if not os.path.exists(gui_path):
            print("[!] pet_gui.py не найден рядом — собери помощника через pet_gui → ПОМОЩНИКИ")
        else:
            src_gui = open(gui_path, encoding="utf-8").read()
            head = src_gui[:src_gui.index("def main():")]
            head2 = head.replace("import tkinter as tk", "tk = None").replace(
                "from tkinter import ttk, filedialog, scrolledtext", "ttk = filedialog = scrolledtext = None")
            ns = {"__file__": gui_path, "__name__": "azet_scholar"}
            exec(compile(head2, "pet_gui_head", "exec"), ns)
            PetApp = ns["PetApp"]

            class Fake(PetApp):
                def __init__(self):
                    self.cfg = dict(ns["DEFAULT_CFG"])
                    self.cfg["memory"] = args.memory
                    self.root = type("R", (), {"after": staticmethod(lambda *a, **k: None)})

            fa = Fake()
            focus = ", ".join([args.topic] + tags)
            fa._helper_train(args.agent, focus)
            fa._helper_export(args.agent)
            print("[+] агент собран: helper_%s.py — python helper_%s.py (окно) или --q «вопрос» (консоль)" % (
                args.agent, args.agent))
    return 0

if __name__ == "__main__":
    sys.exit(main())
