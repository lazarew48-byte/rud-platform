#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ATLAS+WEAVER для Anima v5 — карта памяти, приём архивов, связывание фактов, журнал снов.

Запуск (файл кладётся рядом с Anima*.py и pet_memory.json):
  python anima_atlas.py atlas                  # карта всей памяти + пути оптимизации
  python anima_atlas.py atlas --cold-dead      # + файл atlas_cold_ids.json (id мёртвых фактов)
  python anima_atlas.py atlas --archive-dead --yes   # выгрузить мёртвые в pet_memory_cold.json (с бэкапом!)
  python anima_atlas.py zip map <архив.zip>    # карта архива ДО кормления (ничего не меняет)
  python anima_atlas.py zip feed <архив.zip> [--max-files N]   # скормить архив (бэкап памяти)
  python anima_atlas.py weave [N]              # ТКАЧ: предложить N пар фактов, связать/не связать
  python anima_atlas.py dreams [--last N]      # журнал снов (реконструкция прошлых)
  python anima_atlas.py dreams --link [--last N]  # связка «сон + реальность» (интерактив)
  python anima_atlas.py patch [--anima-file Anima_v5.py]   # патч: журнал снов + приоритет ваших мостов

Файлы:
  pet_memory.json — память Анимы (родной формат, не меняется структура)
  anima_links.json — решения Ткача (связал/отклонил)
  dream_journal.json — журнал снов с ПОЛНЫМИ текстами (после патча Анимы)
  atlas_report.md / atlas_map.json / archive_map.md — отчёты

ВНИМАНИЕ: закройте Аниму (GUI) перед любым режимом, который пишет память
(feed, weave, dreams --link, archive-dead) — иначе открытая Анима перезапишет изменения.

Лицензия MIT. Только stdlib, Python 3.8+.
"""

import json, os, re, sys, time, random, hashlib, zipfile, shutil, argparse

def now():
    return time.strftime("%Y-%m-%d %H:%M")

def norm_text(t):
    return re.sub(r"\s+", " ", t).strip().lower()

def text_hash(t):
    return hashlib.sha1(norm_text(t).encode("utf-8")).hexdigest()[:16]

def short(s, n=90):
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[:n].rstrip() + "…"

# ---------- импорт родной лексики Анимы (для совпадения тегов) ----------
def load_anima_module(anima_file=None):
    """Находит Anima*.py рядом и импортирует tokenize/make_tags/analyze_sentiment/short."""
    cands = []
    if anima_file:
        cands.append(anima_file)
    for name in sorted(os.listdir(os.path.dirname(os.path.abspath(__file__)) or ".")):
        if re.match(r"Anima.*\.py$", name) and "atlas" not in name.lower() and "backup" not in name.lower():
            cands.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), name))
    for path in cands:
        if path and os.path.exists(path):
            try:
                import importlib.util
                spec = importlib.util.spec_from_file_location("_anima_mod", path)
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                return mod, path
            except Exception as e:
                print(f"[!] не удалось импортировать {path}: {e}")
    return None, None

ANIMA, ANIMA_FILE = load_anima_module()

def _local_tokenize(text):
    STOP = set(("и в во не что он на я с со как а то все она так его но да ты к у же вы за бы по "
                "только её мне было вот от меня ещё нет о из ему теперь когда даже ну вдруг ли если "
                "уже или ни быть был него до вас потом себя ничего ей может они тут где есть надо "
                "ней для мы тебя их чем была сам чтоб без будто человек чего раз тоже себе под будет "
                "ж тогда кто этот говорил того потому этого какой совсем ним здесь этом почти мой тем "
                "чтобы нее кажется сейчас были куда зачем всех можно при об хорошо эту перед иногда "
                "лучше чуть том нельзя такой им более всегда конечно всю между это очень просто также "
                "ещё типа про пусть вроде мол the this that with from have will been were what when "
                "then they them there than your self only just like some into over also does none "
                "null true false function import class while print const value index type object "
                "result params args string number level items item list dict file title name data").split())
    words = re.findall(r"[a-zа-яё0-9]+", text.lower())
    return [w for w in words if (len(w) >= 3 or w.isdigit()) and w not in STOP]

def make_tags(text, extra=None):
    """make_tags в Аниме — метод класса; тут воспроизводим его логику поверх родного tokenize."""
    tok = ANIMA.tokenize if (ANIMA and hasattr(ANIMA, "tokenize")) else _local_tokenize
    tags = set(tok(text))
    if extra:
        tags |= {t.lower() for t in extra if t}
    cleaned = {t for t in tags
               if t not in JUNK_TAGS
               and not re.fullmatch(r"\d{1,2}", t)
               and not re.search(r"\.(txt|md|py|json|csv|tsv|log|html|xml|yaml|ini)$", t)}
    return sorted(cleaned)[:15]

def analyze_sentiment(text):
    if ANIMA:
        return ANIMA.analyze_sentiment(text)
    return 0.0  # fallback: сентимент считается только при найденной Аниме

JUNK_TAGS = {"json", "csv", "txt", "tsv", "md", "py", "zip", "yaml", "yml", "toml", "ini",
             "cfg", "conf", "html", "css", "js", "ts", "log", "xml", "sql", "name", "prefix"}

STRUCT_TAGS = set(("def return import for while if else elif self print class init main sub strip "
                   "lower upper append split input len int str float file data text name id tags facts "
                   "memory pet state source created hash trust senti time user session true false null "
                   "none key value path api url http https package node modules lock resolved version "
                   "license dependencies required dev bool string config settings err error exception "
                   "traceback get set put new old all any and or not method line index dict list items "
                   "item result params args count num number type model nullable primary column integer "
                   "timestamp date updated_at foreign references begin end open load exists try except "
                   "encoding decode encode bytes utf json dump dumps write read cache temp tmp join dir "
                   "base dir root main file title name data value index type object result").split())

TEXT_EXTS = {".txt", ".md", ".log", ".tsv", ".py", ".ini", ".cfg", ".conf", ".html", ".css",
             ".js", ".ts", ".sh", ".yaml", ".yml", ".toml", ".rst", ".xml", ".svg", ".srt",
             ".bat", ".sql", ".tex", ".env", ".csv", ".json"}

# ---------- память ----------
def load_memory(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)

def backup_memory(path):
    bp = os.path.join(os.path.dirname(path), "pet_memory_backup_%s.json" % time.strftime("%Y%m%d_%H%M%S"))
    shutil.copyfile(path, bp)
    return bp

def save_memory(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)

def append_json(path, entry, cap=500):
    data = []
    if os.path.exists(path):
        try:
            data = json.load(open(path, encoding="utf-8"))
        except Exception:
            data = []
    data.append(entry)
    data = data[-cap:]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)

# =====================================================================
# РЕЖИМ 1: ATLAS — карта памяти и пути оптимизации
# =====================================================================
def cmd_atlas(args):
    mem = load_memory(args.memory)
    facts = mem.get("facts", [])
    dlog = mem.get("dream_log", [])
    bridges = mem.get("bridges", {})
    gw = mem.get("guided_weights", {})
    quar = mem.get("quarantine", [])
    n = len(facts)
    byid = {f["id"]: f for f in facts}

    # --- где что находится: по источникам ---
    sources = {}
    for f in facts:
        s = sources.setdefault(f.get("source", "?"), {"n": 0, "ids": [], "senti": 0.0, "tags": {}, "dates": []})
        s["n"] += 1
        s["ids"].append(f["id"])
        s["senti"] += f.get("senti", 0)
        for t in f["tags"]:
            s["tags"][t] = s["tags"].get(t, 0) + 1
        s["dates"].append(f.get("created", "?"))
    for s in sources.values():
        s["senti_mean"] = round(s["senti"] / max(1, s["n"]), 2)
        s["top_tags"] = sorted(s["tags"].items(), key=lambda x: -x[1])[:5]
        del s["tags"]
        s["first"], s["last"] = min(s["dates"]), max(s["dates"])
        del s["dates"]

    # --- темы ---
    tagc = {}
    for f in facts:
        for t in f["tags"]:
            tagc[t] = tagc.get(t, 0) + 1
    topics = sorted(tagc.items(), key=lambda x: -x[1])[:40]

    # --- покрытие снами ---
    ids_dreamed = set()
    for d in dlog:
        ids_dreamed.update(d.get("ids", []))
    dead = [f["id"] for f in facts if f["id"] not in ids_dreamed]
    coverage = 100.0 * len(ids_dreamed & set(byid)) / max(1, n)

    # --- дубликаты ---
    hcount = {}
    for f in facts:
        hcount.setdefault(f["hash"], []).append(f["id"])
    dups = {h: ids for h, ids in hcount.items() if len(ids) > 1}
    dup_n = sum(len(v) - 1 for v in dups.values())

    # --- резонанс: теги, которые Анима любит (guided_weights) ---
    hot_tags = sorted(gw.items(), key=lambda x: -x[1])[:10]

    # --- отчёт ---
    L = []
    L.append("# АТЛАС памяти Анимы (%s)" % now())
    L.append("")
    L.append("**Всего фактов:** %d | источников: %d | снов: %d | мостов: %d | карантин: %d" % (
        n, len(sources), len(dlog), len(bridges), len(quar)))
    L.append("**Покрытие снами:** %.1f%% (%d фактов когда-либо видели сны, %d — «мёртвая память»)" % (
        coverage, len(ids_dreamed & set(byid)), len(dead)))
    L.append("**Дубликаты:** %d лишних копий в %d группах" % (dup_n, len(dups)))
    L.append("")
    L.append("## Где что находится")
    L.append("")
    L.append("| Источник | Фактов | % | Сентимент | Топ-теги | Период |")
    L.append("|---|---|---|---|---|---|")
    for sname, s in sorted(sources.items(), key=lambda x: -x[1]["n"]):
        L.append("| %s | %d | %.1f%% | %+.2f | %s | %s … %s |" % (
            short(sname, 40), s["n"], 100.0 * s["n"] / max(1, n), s["senti_mean"],
            ", ".join(t for t, _ in s["top_tags"]), s["first"][:10], s["last"][:10]))
    L.append("")
    L.append("## Темы (топ-40 тегов по числу фактов)")
    L.append("")
    L.append(", ".join("**%s**(%d)" % (t, c) for t, c in topics))
    L.append("")
    L.append("## Любимые теги Анимы (guided_weights — к чему тянутся сны)")
    L.append("")
    L.append(", ".join("`%s`=%.1f" % (t, v) for t, v in hot_tags) or "пока нет")
    L.append("")
    L.append("## Здоровье памяти")
    L.append("")
    L.append("- Мёртвая память: %d фактов (%.1f%%) никогда не всплывали в снах — сны питаются 1.6%%. " % (len(dead), 100.0 * len(dead) / max(1, n)))
    L.append("  Причина (по R4 препринта): recall отбирает по эмоциональному весу и тегам; не всё запомненное живо." % ())
    L.append("- Дубликаты: %d лишних копий (групп: %d). Самые крупные: %s" % (
        dup_n, len(dups), "; ".join("ids %s" % ",".join(map(str, v[:4])) for _, v in sorted(dups.items(), key=lambda x: -len(x[1]))[:5])))
    L.append("- Источников: %d; крупнейший несёт %.1f%% всей памяти" % (
        len(sources), 100.0 * max(s["n"] for s in sources.values()) / max(1, n)))
    L.append("")
    L.append("## Пути оптимизации")
    L.append("")
    L.append("1. **Холодное хранилище.** Мёртвые факты не мешают снам (recall отбирает по тегам/сентименту), ")
    L.append("   но замедляют поиск и растят файл памяти. Вариант: `atlas --archive-dead --yes` — выгрузит их ")
    L.append("   в pet_memory_cold.json (с бэкапом памяти). Вернуть можно всегда: факты из cold-файла ")
    L.append("   обратно скормить через `zip feed` (hash не даст задвоить).")
    L.append("2. **Дедупликация.** %d лишних копий — кандидаты на удаление (они остаются в cold-файле)." % dup_n)
    L.append("3. **Кормить адресно.** Сны тянутся к тегам с высоким guided_weights: %s — " % (", ".join("`%s`" % t for t, _ in hot_tags[:5]) or "—"))
    L.append("   скармливайте материал про эти темы, чтобы рост памяти был не мусорным, а направленным.")
    L.append("4. **Связи.** Мостов сейчас %d, почти все автоматические (случайный общий тег). " % len(bridges))
    L.append("   Смысловые связи строит Ткач: `python anima_atlas.py weave 20` — пользовательские мосты ")
    L.append("   получают буст guided_weights, и сны начинают тянуться к именно вашим связям.")

    open("atlas_report.md", "w", encoding="utf-8").write("\n".join(L))
    atlas = {"generated": now(), "total_facts": n, "sources": {k: v for k, v in sources.items()},
             "topics": [[t, c] for t, c in topics], "coverage_pct": round(coverage, 2),
             "dreamed_ids": sorted(ids_dreamed & set(byid)), "dead_ids": dead,
             "duplicates": {h: v for h, v in dups.items()}, "hot_tags": dict(hot_tags)}
    json.dump(atlas, open("atlas_map.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if args.cold_dead:
        json.dump({"dead_ids": dead, "generated": now()}, open("atlas_cold_ids.json", "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        print("[+] atlas_cold_ids.json: %d мёртвых фактов" % len(dead))
    print("[+] atlas_report.md и atlas_map.json записаны")
    print("    фактов %d, покрытие снами %.1f%%, дубликатов %d, источников %d" % (n, coverage, dup_n, len(sources)))

    if args.archive_dead:
        if not args.yes:
            print("[!] --archive-dead требует --yes: операция меняет память. Бэкап создаётся автоматически.")
            return
        bp = backup_memory(args.memory)
        dead_set = set(dead)
        bridge_dead = set()
        for k in list(bridges):
            a, b = k.split("-")
            if int(a) in dead_set or int(b) in dead_set:
                bridge_dead.add(k)
        cold = {"generated": now(), "archived_from": os.path.basename(args.memory),
                "facts": [f for f in facts if f["id"] in dead_set],
                "bridges_removed": {k: bridges[k] for k in bridge_dead}}
        json.dump(cold, open("pet_memory_cold.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        mem["facts"] = [f for f in facts if f["id"] not in dead_set]
        for k in bridge_dead:
            del bridges[k]
        mem["state"]["facts_count"] = len(mem["facts"])
        save_memory(args.memory, mem)
        print("[+] выгружено %d мёртвых фактов в pet_memory_cold.json, снято %d мостов" % (len(dead), len(bridge_dead)))
        print("[+] бэкап памяти: %s" % bp)

# =====================================================================
# РЕЖИМ 2: ZIP — карта архива до кормления (+ feed)
# =====================================================================
def read_file_text(name, data):
    ext = os.path.splitext(name)[1].lower()
    if ext not in TEXT_EXTS:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        try:
            return data.decode("cp1251")
        except Exception:
            return None

def split_chunks(text, chunk_len=220):
    """Родной стиль Анимы: резать по предложениям, дополнять до chunk_len."""
    chunks, cur = [], ""
    for sent in re.split(r"(?<=[.!?;])\s+", text):
        if not sent.strip():
            continue
        if len(cur) + len(sent) <= chunk_len:
            cur += (" " if cur else "") + sent.strip()
        else:
            if cur:
                chunks.append(cur)
            cur = sent.strip()[:chunk_len]
    if cur:
        chunks.append(cur)
    return chunks

def cmd_zip(args):
    mem = load_memory(args.memory)
    known = {f["hash"] for f in mem.get("facts", [])}
    if not os.path.exists(args.archive):
        print("[!] архива нет: %s" % args.archive)
        return
    zf = zipfile.ZipFile(args.archive)
    names = [i for i in zf.namelist() if not i.endswith("/")]
    feed = (args.zipcmd == "feed")
    max_files = args.max_files if args.max_files else 30
    max_ff = 120
    L = ["# Карта архива: %s (%s)" % (os.path.basename(args.archive), now()), ""]
    filemap = []
    added = skipped_dup = skipped_junk = 0
    mem_changed = False
    order = []
    for nm in names[:200]:
        data = zf.read(nm)
        text = read_file_text(nm, data)
        if text is None:
            filemap.append({"file": nm, "status": "бинарный/не-текст", "bytes": len(data)})
            continue
        chunks = split_chunks(text)
        if not chunks:
            filemap.append({"file": nm, "status": "пустой", "bytes": len(data)})
            continue
        tags_c = {}
        senti = 0.0
        new_hashes = 0
        for c in chunks:
            h = text_hash(c)
            if h in known:
                continue
            new_hashes += 1
            for t in make_tags(c):
                tags_c[t] = tags_c.get(t, 0) + 1
            senti += analyze_sentiment(c)
        top_tags = sorted(tags_c.items(), key=lambda x: -x[1])[:8]
        info = {"file": nm, "bytes": len(data), "chunks": len(chunks),
                "new_chunks": new_hashes, "already_known": len(chunks) - new_hashes,
                "top_tags": top_tags, "senti": round(senti / max(1, len(chunks)), 2),
                "preview": short(chunks[0], 120)}
        if len(order) < max_files and new_hashes > 0:
            order.append((nm, chunks))
            info["status"] = "к кормлению"
        elif new_hashes == 0:
            info["status"] = "полностью знакомо"
        else:
            info["status"] = "за лимитом файлов"
        filemap.append(info)

    total_new = sum(f.get("new_chunks", 0) for f in filemap)
    L.append("**Файлов:** %d | кусков всего: %d | новых (Анима не знает): %d" % (len(names), sum(f.get("chunks", 0) for f in filemap), total_new))
    L.append("")
    L.append("| Файл | Кусков | Новых | Уже знакомо | Сентимент | Статус |")
    L.append("|---|---|---|---|---|---|")
    for f in filemap:
        if "chunks" in f:
            L.append("| %s | %d | %d | %d | %+.2f | %s |" % (short(f["file"], 40), f["chunks"], f["new_chunks"],
                      f["already_known"], f["senti"], f["status"]))
        else:
            L.append("| %s | — | — | — | — | %s |" % (short(f["file"], 40), f["status"]))
    allt = {}
    for f in filemap:
        for t, c in f.get("top_tags", []):
            allt[t] = allt.get(t, 0) + c
    L.append("")
    L.append("## Выжимка архива")
    L.append("")
    L.append("Топ-теги: " + ", ".join("**%s**(%d)" % (t, c) for t, c in sorted(allt.items(), key=lambda x: -x[1])[:20]))
    opens = [f["preview"] for f in filemap if f.get("preview")]
    if opens:
        L.append("")
        L.append("Начала файлов:")
        for p in opens[:10]:
            L.append("- %s" % p)

    if feed:
        if not ANIMA:
            print("[!] файл Анимы не найден рядом — кормление требует родных правил тегирования. Положите anima_atlas.py рядом с Anima*.py")
            return
        bp = backup_memory(args.memory)
        mem = load_memory(args.memory)
        next_id = mem.get("next_id", len(mem["facts"]) + 1)
        for nm, chunks in order:
            cnt = 0
            for c in chunks:
                if cnt >= max_ff:
                    break
                h = text_hash(c)
                if h in {f["hash"] for f in mem["facts"]}:
                    skipped_dup += 1
                    continue
                tags = [t for t in make_tags(c) if t not in JUNK_TAGS]
                fact = {"id": next_id, "text": c.strip(), "tags": tags, "trust": 1,
                        "senti": round(analyze_sentiment(c), 2), "source": nm,
                        "created": now(), "hash": h}
                mem["facts"].append(fact)
                mem["next_id"] = next_id + 1
                next_id += 1
                cnt += 1
                added += 1
            skipped_junk += max(0, len(chunks) - cnt)
        mem["state"]["facts_count"] = len(mem["facts"])
        save_memory(args.memory, mem)
        mem_changed = True
        L.append("")
        L.append("## Кормление выполнено")
        L.append("- добавлено фактов: %d; пропущено дубликатов: %d; за лимитом файла: %d" % (added, skipped_dup, skipped_junk))
        L.append("- бэкап памяти: %s" % bp)
        print("[+] скормлено %d фактов (дубликатов пропущено %d), бэкап: %s" % (added, skipped_dup, bp))

    open("archive_map.md", "w", encoding="utf-8").write("\n".join(L))
    json.dump({"archive": os.path.basename(args.archive), "generated": now(), "files": filemap},
              open("archive_map.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("[+] archive_map.md / archive_map.json записаны%s" % ("; кормление: +%d фактов" % added if feed else ""))

# =====================================================================
# РЕЖИМ 3: WEAVE — Ткач (пользователь в контуре)
# =====================================================================
LINKS_FILE = "anima_links.json"

def load_links():
    if os.path.exists(LINKS_FILE):
        try:
            return json.load(open(LINKS_FILE, encoding="utf-8"))
        except Exception:
            pass
    return {"linked": [], "rejected": [], "dream_links": []}

def cmd_weave(args):
    mem = load_memory(args.memory)
    facts = mem.get("facts", [])
    bridges = mem.get("bridges", {})
    links = load_links()
    rejected = {tuple(sorted(x)) for x in links.get("rejected", [])}
    qid = {f["id"] for f in mem.get("quarantine", [])}
    pool = [f for f in facts if f["id"] not in qid]
    if len(pool) < 2:
        print("[!] фактов меньше двух (в памяти %d) — сначала скормите архив: anima_atlas.py zip feed <архив>" % len(pool))
        return

    # кандидаты: пары с >=2 общими СМЫСЛОВЫМИ тегами.
    # Смысловой = встречается не более чем в 2% фактов И не структурный (STRUCT_TAGS),
    # либо любим Анимой (guided_weights > 1 — тогда исключение из порога).
    tfreq = {}
    for f in pool:
        for t in f["tags"]:
            tfreq[t] = tfreq.get(t, 0) + 1
    lim = max(5, int(0.02 * len(pool)))
    gw = mem.get("guided_weights", {})
    # слова имён источников («новая папка», имена файлов) — мусор для смысловых связей
    src_words = set()
    for s in {f.get("source", "") for f in pool}:
        src_words.update(w for w in re.findall(r"[a-zа-яё0-9]{3,}", s.lower()))
    meaningful = {t for t, c in tfreq.items()
                  if t not in STRUCT_TAGS and t not in src_words
                  and (c <= lim or gw.get(t, 0) > 1.0)}
    cands = []
    rnd = random.Random(args.seed if args.seed else len(facts))
    pure_random = getattr(args, "random", False)
    if pure_random:
        print("[*] режим чистого рандома: пары любые, смысл ищешь сам — слово моста вводи своё")
    for _ in range(12000):
        a, b = rnd.sample(pool, 2)
        common = {t for t in set(a["tags"]) & set(b["tags"]) if t in meaningful}
        ok = True if pure_random else len(common) >= 2
        if ok and "%d-%d" % (a["id"], b["id"]) not in bridges \
           and "%d-%d" % (b["id"], a["id"]) not in bridges \
           and tuple(sorted((a["id"], b["id"]))) not in rejected:
            bonus = max(gw.get(t, 0) for t in common) if common else 0
            cands.append((a, b, sorted(common), bonus))
        if len(cands) >= args.count * 6:
            break
    # дедупликация кандидатов: одна и та же пара может выпасть несколько раз за пробы
    seen_pairs = set()
    uniq_c = []
    for c in cands:
        kp = tuple(sorted((c[0]["id"], c[1]["id"])))
        if kp in seen_pairs:
            continue
        seen_pairs.add(kp)
        uniq_c.append(c)
    cands.sort(key=lambda x: (-x[3], -len(x[2])))
    cands = uniq_c[:args.count]
    if not cands:
        print("[*] подходящих пар не нашлось — всё связано или отклонено (в чистом рандоме такое маловероятно)")
        return
    print("=== ТКАЧ: предложить %d пар (факты: %d%s) ===" % (len(cands), len(pool), ", чистый рандом" if pure_random else ""))
    changed = False
    for a, b, common, _bonus in cands:
        print("\n[%s]" % now())
        print("  А #%d: %s" % (a["id"], short(a["text"], 110)))
        print("  Б #%d: %s" % (b["id"], short(b["text"], 110)))
        print("  общие теги: %s" % (", ".join(common[:8]) if common else "(рандом: смысла в тегах может не быть — ищи сам)"))
        ans = input("связать? [y/n/skip/q] > ").strip().lower()
        if ans == "q":
            break
        if ans == "y":
            word = input("слово моста (Enter = «%s»): " % (common[0] if common else "связь")).strip() or (common[0] if common else "связь")
            bridges["%d-%d" % (a["id"], b["id"])] = word
            gw = mem.setdefault("guided_weights", {})
            gw[word] = min(10.0, gw.get(word, 0) + 0.5)
            links.setdefault("linked", []).append({"a": a["id"], "b": b["id"], "word": word, "by": "user", "time": now()})
            changed = True
            print("  ✅ мост «%s» создан, тег получил буст — сны потянутся к этой связи" % word)
        elif ans == "n":
            links.setdefault("rejected", []).append([a["id"], b["id"]])
            changed = True
        # skip — ничего не пишем
        if changed:
            save_memory(args.memory, mem)
            json.dump(links, open(LINKS_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            changed = False
    print("\n[*] итог: мостов в памяти %d, связей Ткача %d" % (len(bridges), len(links.get("linked", []))))

# =====================================================================
# РЕЖИМ 4: DREAMS — журнал снов и связка «сон + реальность»
# =====================================================================
def cmd_dreams(args):
    mem = load_memory(args.memory)
    byid = {f["id"]: f for f in mem.get("facts", [])}
    dlog = mem.get("dream_log", [])
    n = min(args.last, len(dlog)) if args.last else min(20, len(dlog))
    print("=== ЖУРНАЛ СНОВ (последние %d из %d) ===" % (n, len(dlog)))
    for d in dlog[-n:]:
        fa, fb = byid.get(d["ids"][0]), byid.get(d["ids"][1]) if len(d.get("ids", [])) > 1 else None
        print("\n%s | теги: %s | опора %d%% | %s" % (
            d["time"], ", ".join(d.get("tags", [])), d.get("support", 0),
            "принят ✅" if d.get("accepted") else "не оценён"))
        if fa:
            print("  А #%d: %s" % (fa["id"], short(fa["text"], 100)))
        if fb:
            print("  Б #%d: %s" % (fb["id"], short(fb["text"], 100)))

    if not args.link:
        return
    # связка «сон + реальность»
    print("\n=== СВЯЗКА СОН + РЕАЛЬНОСТЬ ===")
    journal = []
    if os.path.exists("dream_journal.json"):
        try:
            journal = json.load(open("dream_journal.json", encoding="utf-8"))
        except Exception:
            journal = []
    qid = {f["id"] for f in mem.get("quarantine", [])}
    for d in dlog[-n:]:
        fa, fb = byid.get(d["ids"][0]), byid.get(d["ids"][1]) if len(d.get("ids", [])) > 1 else None
        if not fa or not fb:
            print("[!] факты сна #%s потерялись — пропуск" % d.get("ids"))
            continue
        print("\nСон %s: теги [%s] — А: «%s» / Б: «%s»" % (d["time"], ", ".join(d.get("tags", [])[:4]), short(fa["text"], 70), short(fb["text"], 70)))
        # кандидат реальности: максимальное перекрытие тегов со сном, не из сна
        dtags = set(d.get("tags", []))
        cands = [(sum(1 for t in f["tags"] if t in dtags), f) for f in mem["facts"]
                 if f["id"] not in d["ids"] and f["id"] not in qid]
        cands = [c for c in cands if c[0] >= 2]
        cands.sort(key=lambda x: -x[0])
        if not cands:
            print("  кандидатов реальности не нашлось")
            continue
        rc = cands[0][1]
        print("  реальный кандидат #%d: %s (общих тегов: %d)" % (rc["id"], short(rc["text"], 100), cands[0][0]))
        ans = input("связать сон с этой реальностью? [y/введите id факта/n/q] > ").strip().lower()
        if ans == "q":
            break
        if ans == "y" or ans.isdigit():
            lid = int(ans) if ans.isdigit() else rc["id"]
            linked = byid.get(lid)
            if not linked:
                print("  [!] факта нет")
                continue
            cw = sorted(dtags & set(linked["tags"]))
            default_word = cw[0] if cw else "связь"
            word = input("слово связи (Enter = «%s»): " % default_word).strip()
            if not word:
                word = default_word
            bridges = mem.setdefault("bridges", {})
            for fid in d["ids"]:
                if fid in byid and fid != lid:
                    bridges["%d-%d" % (fid, lid)] = word
            gw = mem.setdefault("guided_weights", {})
            for t in linked["tags"]:
                gw[t] = min(10.0, gw.get(t, 0) + 0.3)
            gw[word] = min(10.0, gw.get(word, 0) + 0.5)
            entry = {"time": now(), "dream_time": d["time"], "dream_tags": d.get("tags", []),
                     "dream_ids": d["ids"], "linked_fact": lid, "word": word}
            journal.append(entry)
            save_memory(args.memory, mem)
            json.dump(journal, open("dream_journal.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            print("  ✅ сон связан с #%d мостом «%s»; теги реальности получили буст" % (lid, word))
    print("\n[*] связей сон+реальность в журнале: %d" % len(journal))

# =====================================================================
# РЕЖИМ 5: PATCH — вшить в Anima*.py журнал снов и приоритет ваших мостов
# =====================================================================
def cmd_patch(args):
    path = args.anima_file
    if not path or not os.path.exists(path):
        cands = [n for n in sorted(os.listdir(".")) if re.match(r"Anima.*\.py$", n) and "backup" not in n.lower()]
        if not cands:
            print("[!] файл Анимы не найден рядом; укажите --anima-file")
            return
        path = cands[0]
    src = open(path, encoding="utf-8").read()
    if "ATLAS_DREAM_JOURNAL" in src:
        print("[*] журнал снов уже вшит в %s — пропуск" % path)
        return
    anchor1 = "self.dream_log = self.dream_log[-200:]"
    if anchor1 not in src:
        print("[!] не нашёл якорную строку журнала в %s — патч не применён" % path)
        return
    bp = path.rsplit(".", 1)[0] + "_backup_%s.py" % time.strftime("%Y%m%d_%H%M%S")
    shutil.copyfile(path, bp)
    block = anchor1 + """
        # ATLAS_DREAM_JOURNAL: полный текст сна в dream_journal.json
        try:
            _jp = os.path.join(os.path.dirname(os.path.abspath(self.memory_path)), "dream_journal.json")
            _dj = json.load(open(_jp, encoding="utf-8")) if os.path.exists(_jp) else []
            _dj.append({"time": time.strftime("%Y-%m-%d %H:%M"), "text": dream_text,
                        "tags": sorted(common_tags)[:5], "ids": [a["id"], b["id"]], "support": support_pct})
            _dj = _dj[-500:]
            json.dump(_dj, open(_jp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        except Exception:
            pass"""
    src = src.replace(anchor1, block, 1)
    # приоритет пользовательских мостов: шанс подменить пару на пару из anima_links
    anchor2 = "a, b = best_pair"
    if anchor2 in src:
        block2 = anchor2 + """
        # ATLAS_USER_BRIDGE: шанс 0.25 сменить пару на вашу связь из anima_links.json
        try:
            _lp = os.path.join(os.path.dirname(os.path.abspath(self.memory_path)), "anima_links.json")
            if os.path.exists(_lp) and random.random() < 0.25:
                _lk = json.load(open(_lp, encoding="utf-8")).get("linked", [])
                _ok = [l for l in _lk if l.get("a") in {x["id"] for x in pool} and l.get("b") in {x["id"] for x in pool}]
                if _ok:
                    _ch = random.choice(_ok)
                    a = next(x for x in pool if x["id"] == _ch["a"])
                    b = next(x for x in pool if x["id"] == _ch["b"])
        except Exception:
            pass"""
        src = src.replace(anchor2, block2, 1)
        print("[+] вшит и приоритет пользовательских мостов (шанс 0.25 на сон)")
    open(path, "w", encoding="utf-8").write(src)
    import py_compile
    try:
        py_compile.compile(path, doraise=True)
        print("[+] патч применён к %s, синтаксис проверен, бэкап: %s" % (path, bp))
    except Exception as e:
        print("[!] ошибка компиляции после патча, откат...")
        shutil.copyfile(bp, path)
        print(e)
        return

def main():
    p = argparse.ArgumentParser(description="АТЛАС + ТКАЧ для Anima v5")
    p.add_argument("mode", choices=["atlas", "zip", "weave", "dreams", "patch"])
    p.add_argument("extra", nargs="*", help="для zip: [map|feed] <архив>")
    p.add_argument("--memory", default="pet_memory.json")
    p.add_argument("--count", type=int, default=10)
    p.add_argument("--last", type=int, default=20)
    p.add_argument("--max-files", type=int, default=None)
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--cold-dead", action="store_true")
    p.add_argument("--archive-dead", action="store_true")
    p.add_argument("--yes", action="store_true")
    p.add_argument("--link", action="store_true")
    p.add_argument("--anima-file", default=None)
    p.add_argument("--auto", action="store_true", help="для тестов: автоответы")
    p.add_argument("--random", action="store_true", help="чистый рандом: любые случайные пары без теговой подсказки")
    args = p.parse_args()
    if not os.path.exists(args.memory):
        print("[!] нет памяти: %s — укажите --memory" % args.memory)
        return
    if args.mode == "atlas":
        cmd_atlas(args)
    elif args.mode == "zip":
        if len(args.extra) < 2 or args.extra[0] not in ("map", "feed"):
            print("использование: anima_atlas.py zip [map|feed] <архив.zip> [--max-files N]")
            return
        args.zipcmd = args.extra[0]
        args.archive = args.extra[1]
        cmd_zip(args)
    elif args.mode == "weave":
        if args.auto:
            import builtins
            _in = builtins.input
            seq = iter(["y", "", "y", "", "y", ""] * 50)
            builtins.input = lambda *a: next(seq)
            try:
                cmd_weave(args)
            finally:
                builtins.input = _in
        else:
            cmd_weave(args)
    elif args.mode == "dreams":
        cmd_dreams(args)
    elif args.mode == "patch":
        cmd_patch(args)

if __name__ == "__main__":
    main()
