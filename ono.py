#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ОНО — слой автономных агентов для Anima v5 (запускать рядом с anima_atlas.py).

Два агента, живущие памятью Анимы и работающие без человеческого вмешательства:

  1) АГЕНТ ЗОНЫ — владеет информацией конкретного пути (папки), которую Анима
     впитала из этой папки. Отвечает ТОЛЬКО из фактов Анимы по зоне; умеет
     запускать компоненты зоны (скрипты, которые там лежат) — с подтверждения.

  2) СОБИРАТЕЛЬ — выходит в интернет, парсит источники из списка, превращает
     найденное в факты родного формата v5 и скармливает Аниме. Цикл (daemon)
     без человека: собрал → скормил → Анима может проспать это во сне.

Что нужно скормить Аниме, чтобы получить такого агента:
  - факты-инстинкты (режим instincts): правила поведения агентов как обычные
    факты памяти — Анима начинает «знать», что такое Оно, зоны, источники;
  - список источников sources.txt (по одному URL/пути в строке, # — комментарий);
  - зону: папку с компонентами (скрипты/данные), которую индексирует zone.

Команды:
  python ono.py instincts [--memory pet_memory.json] [--yes]
  python ono.py zone    --path <папка> [--feed] [--max-files 30]
  python ono.py ask     --path <папка> "вопрос"      # one-shot ответ агента зоны
  python ono.py agent   --path <папка>               # REPL агента зоны
      в REPL: ?вопрос | run <файл> (с подтверждением) | zone | exit
  python ono.py surf    --sources sources.txt [--feed] [--limit 8] [--yes]
  python ono.py daemon  --sources sources.txt [--interval 15] [--feed] [--dream 1] [--once]
  python ono.py status                               # что Оно знает и сделал

Ollama: если запущена (http://localhost:11434), агент зоны пересказывает факты
связным текстом (модель — env ANIMA_MODEL, по умолчанию qwen2.5:3b). Нет Ollama —
цитатный режим: ответ собирается прямо из фактов Анимы.

Внутренняя сеть: Собиратель понимает URL интернета, локальные пути и адреса
внутренней сети (http://127.0.0.1:порт/...) — так можно скормить Аниме данные
своих сервисов. Daemon не выходит за домены из списка источников.

Безопасность: бэкап памяти перед каждой записью; лимит фактов за цикл;
запуск компонента зоны — только с подтверждением; журнал Оно — ono_links.json.
Лицензия MIT.
"""

import json
import math, os, re, sys, time, subprocess, urllib.request
import argparse
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import anima_atlas as A
try:
    import vecmem as V
except ImportError:
    V = None  # векторная память опциональна (vecmem.py рядом)   # ядро: make_tags, load/save/backup_memory, split_chunks...

ONOLINKS = "ono_links.json"   # журнал Оно (рядом с anima_atlas.py)
ZONEFILE = "ono_zone.json"    # карта зоны
MODEL = os.environ.get("ANIMA_MODEL", "qwen2.5:3b")
UA = {"User-Agent": "Ono/1.0 (Anima companion; MIT)"}
MAX_CHUNK = 220

INSTINCTS = [
    ("Оно — часть системы: оно ищет новое в интернете и скармливает найденное Аниме.",
     ["оно", "агент", "интернет", "кормление", "анима"]),
    ("Собиратель ходит только по источникам из своего списка и не выходит за их домены.",
     ["оно", "собиратель", "источники", "правило"]),
    ("Каждое новое знание Собиратель помечает доменом источника — Анима знает, откуда оно.",
     ["оно", "собиратель", "знание", "источник", "тег"]),
    ("Оно работает по циклу без человека: собрал, скормил, отчитался, ждёт.",
     ["оно", "цикл", "автономия", "правило"]),
    ("Агент зоны владеет знаниями своей папки: отвечает только фактами Анимы по этой папке.",
     ["оно", "агент", "зона", "ответ", "факты"]),
    ("Агент зоны умеет запускать компоненты папки — но только с разрешения человека.",
     ["оно", "агент", "зона", "компонент", "запуск"]),
    ("Если фактов для ответа нет, агент говорит «не знаю» и не выдумывает.",
     ["оно", "агент", "правило", "честность"]),
    ("После кормления Анима может проспать новые знания: сон строится на её собственных связях.",
     ["оно", "анима", "сон", "кормление", "связи"]),
]


def jload(path, default):
    if os.path.exists(path):
        try:
            return json.load(open(path, encoding="utf-8"))
        except Exception:
            pass
    return default


def jsave(path, data):
    json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def olog(kind, text):
    try:
        A.append_json(ONOLINKS, {"time": A.now(), "kind": kind, "text": text})
    except Exception:
        pass
    print("[%s] %s" % (kind, text))


# ------------------- Ollama (внутренняя сеть) -------------------

def ollama_alive():
    try:
        with urllib.request.urlopen("http://localhost:11434/api/tags", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def ollama_say(prompt):
    try:
        req = urllib.request.Request(
            "http://localhost:11434/api/generate",
            data=json.dumps({"model": MODEL, "prompt": prompt, "stream": False}).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=120) as r:
            data = json.loads(r.read().decode("utf-8", "ignore"))
        return (data.get("response") or "").strip()
    except Exception:
        return None


# ------------------- факты: формат v5 -------------------

def new_fact(text, source, tags=None, extra_tag=None):
    tags = tags or A.make_tags(text)
    if extra_tag:
        tags = sorted(set(tags + [extra_tag]))[:15]
    return {"id": 0, "text": text, "tags": tags, "trust": 0.6, "senti": A.analyze_sentiment(text),
            "source": source, "created": A.now(), "hash": A.text_hash(text)}


def feed_facts(memory_path, facts):
    """Кормление в родном формате v5: дедуп по hash, next_id, буст guided_weights тегов."""
    mem = A.load_memory(memory_path)
    known = {f["hash"] for f in mem.get("facts", [])}
    added = []
    for f in facts:
        if f["hash"] in known:
            continue
        f = dict(f)
        f["id"] = mem.get("next_id", 1)
        mem["next_id"] = f["id"] + 1
        mem.setdefault("facts", []).append(f)
        known.add(f["hash"])
        gw = mem.setdefault("guided_weights", {})
        for t in f["tags"]:
            gw[t] = gw.get(t, 0) + 0.1
        added.append(f)
    if added:
        mem["state"]["facts_count"] = len(mem["facts"])
        A.save_memory(memory_path, mem)
    return added


# ------------------- инстинкты -------------------

def cmd_instincts(args):
    mem = A.load_memory(args.memory)
    have = {f["hash"] for f in mem.get("facts", [])}
    facts = []
    for text, tags in INSTINCTS:
        f = new_fact(text, "ОНО/инстинкты", tags=tags, extra_tag="оно")
        if f["hash"] not in have:
            facts.append(f)
    if not facts:
        print("[*] все инстинкты уже в памяти")
        return
    if not args.yes:
        for f in facts:
            print("   +", A.short(f["text"], 100))
        if input("скормить %d инстинктов? [y/N] " % len(facts)).lower() != "y":
            print("[*] отмена")
            return
    bp = A.backup_memory(args.memory)
    added = feed_facts(args.memory, facts)
    olog("instincts", "скормлено инстинктов: %d (бэкап %s)" % (len(added), os.path.basename(bp)))
    print("[+] скормлено: %d" % len(added))


# ------------------- зона -------------------

TEXT_EXT = {".txt", ".md", ".py", ".json", ".csv", ".log", ".html", ".xml", ".yaml", ".ini", ".tsv"}


def zone_scan(path, max_files=30):
    files, skipped = [], 0
    for root, dirs, names in os.walk(path):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("__pycache__", "node_modules")]
        for n in sorted(names):
            ext = os.path.splitext(n)[1].lower()
            if ext not in TEXT_EXT:
                continue
            p = os.path.join(root, n)
            try:
                if os.path.getsize(p) > 2_000_000:
                    skipped += 1
                    continue
                with open(p, encoding="utf-8", errors="ignore") as f:
                    data = f.read()
            except Exception:
                skipped += 1
                continue
            files.append({"path": os.path.relpath(p, path), "text": data})
            if len(files) >= max_files:
                break
        if len(files) >= max_files:
            break
    return files, skipped


def zone_facts(files, limit_per_file=120):
    facts = []
    for fi in files:
        for ch in A.split_chunks(fi["text"], MAX_CHUNK)[:limit_per_file]:
            facts.append(new_fact(ch, fi["path"]))
    return facts


def build_zone(path, memory_path, max_files=30, feed=False):
    mem = A.load_memory(memory_path)
    files, skipped = zone_scan(path, max_files)
    facts = zone_facts(files)
    known = {f["hash"] for f in mem.get("facts", [])}
    zone = {"path": os.path.abspath(path), "built": A.now(),
            "files": [{"path": fi["path"], "chars": len(fi["text"])} for fi in files],
            "components": [fi["path"] for fi in files if fi["path"].endswith(".py")],
            "known": sum(1 for f in facts if f["hash"] in known),
            "new": sum(1 for f in facts if f["hash"] not in known),
            "skipped": skipped}
    if feed and zone["new"]:
        bp = A.backup_memory(memory_path)
        added = feed_facts(memory_path, [f for f in facts if f["hash"] not in known])
        zone["fed"] = len(added)
        olog("zone", "зона %s: скормлено %d новых фактов (бэкап %s)" % (path, len(added), os.path.basename(bp)))
    return zone, files


_zone_hashes = {}  # путь зоны -> set(hash) кусков


def refresh_zone_hashes(zone):
    files, _ = zone_scan(zone["path"], 60)
    hs = set()
    for fi in files:
        for ch in A.split_chunks(fi["text"], MAX_CHUNK):
            hs.add(A.text_hash(ch))
    _zone_hashes[zone["path"]] = hs
    return hs


# ------------------- агент зоны -------------------

def zone_retrieve(mem, zone, question, top=5, memory_path=None):
    qtok = set(A.make_tags(question)) | set(re.findall(r"[a-zа-яё0-9]{4,}", question.lower()))
    zh = _zone_hashes.get(zone["path"], set())
    vscores = {}
    if V is not None and memory_path:
        try:
            res, _ = V.search(memory_path, question, top=200)
            for s, f in res:
                if f.get("hash") in zh:
                    vscores[f["id"]] = s
        except Exception:
            pass
    scored = []
    for f in mem.get("facts", []):
        if f.get("hash") not in zh:
            continue
        ftags = set(f.get("tags", []))
        ftoks = set(re.findall(r"[a-zа-яё0-9]{4,}", f["text"].lower()))
        score = 2.0 * len(qtok & ftags) + 1.0 * len(qtok & ftoks)
        if f["id"] in vscores:
            score += 10.0 * vscores[f["id"]]
        if score > 0:
            scored.append((score, f))
    scored.sort(key=lambda x: -x[0])
    return [f for s, f in scored[:top]]

def zone_answer(mem, zone, question, memory_path=None):
    facts = zone_retrieve(mem, zone, question, memory_path=memory_path)
    if not facts:
        return "не знаю: в памяти Анимы нет фактов по этому вопросу из зоны «%s»" % os.path.basename(zone["path"]), []
    if ollama_alive():
        ctx = "\n".join("• %s" % f["text"] for f in facts)
        prompt = ("Ты — агент зоны проекта. Отвечай ТОЛЬКО на основе фактов ниже, своими словами, кратко. "
                  "Если фактов недостаточно — так и скажи.\n\nФакты:\n%s\n\nВопрос: %s\nОтвет:" % (ctx, question))
        text = ollama_say(prompt)
        if text:
            return text, facts
    lines = ["по фактам зоны «%s»:" % os.path.basename(zone["path"])]
    for f in facts:
        lines.append("  • %s [%s]" % (A.short(f["text"], 160), f.get("source", "")))
    return "\n".join(lines), facts


def ensure_zone(path, memory_path):
    """Загружает карту зоны из ZONEFILE (если путь совпал), иначе строит; всегда обновляет кэш hash."""
    absp = os.path.abspath(path)
    zone = jload(ZONEFILE, None)
    if not zone or zone.get("path") != absp:
        zone = {"path": absp}
        files, _ = zone_scan(absp, 60)
        zone["components"] = [fi["path"] for fi in files if fi["path"].endswith(".py")]
    refresh_zone_hashes(zone)
    return zone


def cmd_zone(args):
    if not os.path.isdir(args.path):
        print("[!] папка не найдена: %s" % args.path)
        return
    zone, files = build_zone(args.path, args.memory, args.max_files, args.feed)
    print("=== ЗОНА: %s ===" % zone["path"])
    print("файлов текстовых: %d (пропущено: %d) | Анима знает: %d | новых: %d%s" % (
        len(files), zone["skipped"], zone["known"], zone["new"],
        " | скормлено: %d" % zone.get("fed", 0)))
    if zone["components"]:
        print("компоненты (запускаемые):")
        for c in zone["components"][:10]:
            print("   run", c)
    jsave(ZONEFILE, zone)
    print("[+] карта зоны: %s" % ZONEFILE)


def cmd_ask(args):
    if not os.path.isdir(args.path):
        print("[!] папка не найдена: %s" % args.path)
        return
    mem = A.load_memory(args.memory)
    zone = ensure_zone(args.path, args.memory)
    ans, facts = zone_answer(mem, zone, args.question, args.memory)
    print(ans)
    if facts:
        print("   (факты: %s)" % ", ".join("#%d" % f["id"] for f in facts))


def cmd_agent(args):
    if not os.path.isdir(args.path):
        print("[!] папка не найдена: %s" % args.path)
        return
    zone = ensure_zone(args.path, args.memory)
    print("=== АГЕНТ ЗОНЫ: %s ===" % zone["path"])
    print("команды: ?вопрос | run <файл> | zone | exit")
    while True:
        try:
            line = input("оно> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if not line:
            continue
        if line == "exit":
            return
        if line == "zone":
            info = {k: v for k, v in zone.items() if k != "files"}
            print(json.dumps(info, ensure_ascii=False, indent=1))
            continue
        if line.startswith("run"):
            parts = line.split(None, 1)
            name = parts[1].strip() if len(parts) > 1 else ""
            comp = [c for c in (zone.get("components") or []) if name in c]
            if not comp:
                print("[!] компонент не найден в зоне")
                continue
            full = os.path.join(zone["path"], comp[0])
            if input("запустить %s? [y/N] " % comp[0]).lower() != "y":
                continue
            try:
                r = subprocess.run([sys.executable, full], cwd=zone["path"],
                                   capture_output=True, text=True, timeout=120)
                print(r.stdout or r.stderr or "(пустой вывод)")
            except Exception as e:
                print("[!] запуск не удался: %s" % e)
            continue
        q = line[1:].strip() if line.startswith("?") else line
        mem = A.load_memory(args.memory)
        ans, facts = zone_answer(mem, zone, q, args.memory)
        print(ans)


# ------------------- Собиратель: surf -------------------

class WebParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title, self.meta, self.parts, self._tag, self._buf = "", "", [], None, []

    def handle_starttag(self, tag, attrs):
        if tag == "meta":
            d = dict(attrs)
            if (d.get("name", "") or d.get("property", "")).lower() in ("description", "og:description"):
                self.meta = (d.get("content", "") or self.meta).strip()
            return
        self._tag = tag if tag in ("title", "h1", "h2", "p") else None

    def handle_endtag(self, tag):
        if tag in ("title", "h1", "h2", "p") and self._tag == tag and self._buf:
            text = " ".join("".join(self._buf).split())
            if text:
                self.parts.append((tag, text))
        self._buf, self._tag = [], None

    def handle_data(self, data):
        if self._tag:
            self._buf.append(data)


def parse_html(html_text):
    p = WebParser()
    try:
        p.feed(html_text)
    except Exception:
        pass
    if not p.title:
        m = re.search(r"<title[^>]*>(.*?)</title>", html_text, re.S | re.I)
        p.title = A.norm_text(m.group(1)) if m else ""
    return p.title, p.meta, p.parts


def fetch(url):
    """(название, текст) или (None, ошибка). Понимает URL интернета и локальные пути."""
    if re.match(r"^https?://", url, re.I):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=15) as r:
                ctype = r.headers.get("Content-Type", "")
                raw = r.read(500_000)
                charset = r.headers.get_content_charset() or "utf-8"
                text = raw.decode(charset, "ignore")
        except Exception as e:
            return None, "fetch: %s" % e
        if "html" in ctype.lower() or "<html" in text[:500].lower():
            title, meta, parts = parse_html(text)
            chunks = []
            if title:
                chunks.append(title)
            if meta:
                chunks.append(meta)
            for tag, ttext in parts:
                if tag in ("h1", "h2", "p") and len(ttext) > 25:
                    chunks.append(ttext)
                if sum(len(c) for c in chunks) > 12000:
                    break
            mdomain = re.match(r"https?://([^/]+)", url)
            domain = mdomain.group(1) if mdomain else url
            head = "«%s» (%s): %s" % (title[:120] or domain, domain, chunks[0] if chunks else "")
            return head, " ".join(chunks)[:6000]
        return url, text[:6000]
    if os.path.exists(url):
        try:
            with open(url, encoding="utf-8", errors="ignore") as f:
                data = f.read(100_000)
            return os.path.basename(url), data[:6000]
        except Exception as e:
            return None, "read: %s" % e
    return None, "не URL и не путь: %s" % url


def surf_facts(sources, limit):
    facts, errors = [], []
    for url in sources[:limit]:
        name, text = fetch(url)
        if not name:
            errors.append(text)
            continue
        mdomain = re.match(r"https?://([^/]+)", url)
        tag = mdomain.group(1) if mdomain else None
        for ch in A.split_chunks(text, MAX_CHUNK)[:20]:
            facts.append(new_fact(ch, tag or url, extra_tag=tag or "локально"))
    return facts, errors


def read_sources(path):
    if not os.path.exists(path):
        return []
    return [l.strip() for l in open(path, encoding="utf-8")
            if l.strip() and not l.strip().startswith("#")]


def cmd_surf(args):
    sources = read_sources(args.sources)
    if not sources:
        print("[!] источников нет — создай sources.txt (по одному URL/пути в строке)")
        return
    taken = sources[:args.limit]
    facts, errors = surf_facts(taken, args.limit)
    print("источников прочитано: %d/%d | фактов собрано: %d" % (len(taken) - len(errors), len(sources), len(facts)))
    for e in errors:
        print("   [!] %s" % e)
    if not facts:
        return
    if args.feed:
        if not args.yes:
            for f in facts[:10]:
                print("   +", A.short(f["text"], 100))
            if input("скормить %d фактов Аниме? [y/N] " % len(facts)).lower() != "y":
                print("[*] отмена")
                return
        added = feed_facts(args.memory, facts)
        olog("surf", "скормлено фактов: %d из %d источников" % (len(added), len(taken)))
        print("[+] скормлено (уникальных): %d" % len(added))
    else:
        for f in facts[:10]:
            print("   ·", A.short(f["text"], 110))


def cmd_daemon(args):
    """Цикл без человека: собрал → скормил → (опционально) сон Анимы на новых знаниях."""
    n = 0
    while True:
        n += 1
        olog("daemon", "цикл %d: старт" % n)
        sources = read_sources(args.sources)
        taken = sources[:args.limit]
        facts, errors = surf_facts(taken, args.limit)
        tags = [t.strip() for t in (getattr(args, "tags", "") or "").split(",") if t.strip()]
        if tags:
            tf, te = topics_facts(tags, sources)
            facts += tf
            errors += te
        added = []
        if args.feed and facts:
            added = feed_facts(args.memory, facts)
            olog("daemon", "скормлено: %d новых фактов (источников %d)" % (len(added), len(taken)))
        if args.dream and added:
            try:
                adir = os.path.dirname(os.path.abspath(args.memory))
                anima_file = None
                for name in sorted(os.listdir(adir)):
                    if re.match(r"Anima.*\.py$", name) and "backup" not in name.lower():
                        anima_file = os.path.join(adir, name)
                        break
                if anima_file:
                    import importlib.util as _iu
                    spec = _iu.spec_from_file_location("_anima_daemon", anima_file)
                    mod = _iu.module_from_spec(spec)
                    spec.loader.exec_module(mod)
                    agent = mod.PetAgent(memory_path=args.memory)
                    agent.state["mode"] = "seer"
                    agent.state["mode_turns"] = max(2, agent.state.get("mode_turns", 0))
                    msgs = agent.dream()
                    if hasattr(agent, "save"):
                        agent.save()  # сон должен остаться в памяти
                    if msgs:
                        olog("daemon", "сон Анимы: %s" % A.short(" ".join(m[1] for m in msgs), 120))
            except Exception as e:
                olog("daemon", "сон не удался: %s" % e)
        for e in errors:
            olog("daemon", "ошибка источника: %s" % e)
        if args.once:
            break
        try:
            time.sleep(args.interval * 60)
        except KeyboardInterrupt:
            print()
            break


def cmd_status(args):
    mem = A.load_memory(args.memory)
    zone = jload(ZONEFILE, None)
    log = jload(ONOLINKS, [])
    print("=== ОНО: статус ===")
    print("память: %s | фактов: %d | снов: %d | мостов: %d" % (
        args.memory, len(mem.get("facts", [])), len(mem.get("dream_log", [])),
        len(mem.get("bridges", {}))))
    instincts = [f for f in mem.get("facts", []) if f.get("source") == "ОНО/инстинкты"]
    print("инстинктов в памяти: %d/%d" % (len(instincts), len(INSTINCTS)))
    if zone:
        print("зона: %s | файлов: %d | Анима знает: %d | компоненты: %d" % (
            zone["path"], len(zone.get("files", [])), zone.get("known", 0),
            len(zone.get("components", []))))
    else:
        print("зона: не построена (python ono.py zone --path <папка>)")
    print("Ollama:", "доступна (пересказ активен)" if ollama_alive() else "недоступна (цитатный режим)")
    if log:
        print("последние действия:")
        for e in log[-5:]:
            print("   %s [%s] %s" % (e["time"], e["kind"], A.short(e["text"], 100)))


# ------------------- поиск по тегам (агент ищет всю инфу) -------------------

import xml.etree.ElementTree as ET
from html import unescape
import urllib.parse

WIKI_API = "https://ru.wikipedia.org/w/api.php"


def _wiki_api(params):
    q = urllib.parse.urlencode(dict(params, format="json", origin="*"))
    req = urllib.request.Request(WIKI_API + "?" + q, headers=UA)
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8", "ignore"))


def wiki_facts(tag, limit=3):
    """Статьи Wikipedia по тегу → факты (source=wikipedia.org, тег темы в tags)."""
    try:
        data = _wiki_api({"action": "opensearch", "search": tag, "limit": limit})
        titles = data[1] if len(data) > 1 and data[1] else []
    except Exception as e:
        return [], ["wikipedia(%s): %s" % (tag, e)]
    facts, errors = [], []
    for title in titles:
        try:
            d = _wiki_api({"action": "query", "prop": "extracts", "exintro": 1, "explaintext": 1,
                           "titles": title, "redirects": 1})
            page = list(d["query"]["pages"].values())[0]
            text = (page.get("extract") or "").strip()
            if not text:
                continue
            head = "%s: %s" % (title, A.norm_text(text)[:600])
            facts.append(new_fact(head, "wikipedia.org", extra_tag=tag))
        except Exception as e:
            errors.append("wikipedia[%s]: %s" % (title, e))
    return facts, errors


def rss_facts(url, tags, limit=10):
    """Пункты RSS-ленты, отфильтрованные по тегам (пустой список тегов = всё подряд)."""
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=15) as r:
            root = ET.fromstring(r.read())
    except Exception as e:
        return [], ["rss %s: %s" % (url, e)]
    mdomain = re.match(r"https?://([^/]+)", url)
    domain = mdomain.group(1) if mdomain else url
    facts = []
    for item in root.findall(".//item")[:40]:
        title = A.norm_text(unescape(item.findtext("title") or ""))
        desc = A.norm_text(unescape(re.sub(r"<[^>]+>", " ", item.findtext("description") or "")))
        low = (title + " " + desc).lower()
        hit = [t for t in tags if t.lower() in low]
        if tags and not hit:
            continue
        text = "%s. %s" % (title, desc)
        if len(text) > 400:
            text = text[:397] + "…"
        facts.append(new_fact(text, domain, extra_tag=hit[0] if hit else domain))
        if len(facts) >= limit:
            break
    return facts, []


def topics_facts(tags, sources, per_tag=3, rss_limit=8):
    """Всё, что агент нашёл по тегам: Wikipedia + RSS-ленты из списка источников."""
    facts, errors = [], []
    for t in tags:
        w, e = wiki_facts(t, limit=per_tag)
        facts += w
        errors += e
    for url in sources:
        if not re.match(r"^https?://", url, re.I):
            continue
        r, e = rss_facts(url, tags, limit=rss_limit)
        facts += r
        errors += e
    return facts, errors


def cmd_topics(args):
    tags = [t.strip() for t in (args.tags or "").split(",") if t.strip()]
    if not tags:
        print("[!] задай теги через запятую: --tags «нейросеть, сон»")
        return
    sources = read_sources(args.sources)
    facts, errors = topics_facts(tags, sources, per_tag=3, rss_limit=args.limit)
    print("=== ПОИСК ПО ТЕГАМ: %s ===" % ", ".join(tags))
    print("источники: Wikipedia + %d URL | найдено фактов: %d | ошибок: %d" % (len(sources), len(facts), len(errors)))
    for e in errors:
        print("   [!] %s" % e)
    if not facts:
        return
    if args.feed:
        if not args.yes:
            for f in facts[:12]:
                print("   +", A.short(f["text"], 100))
            if input("скормить %d фактов Аниме? [y/N] " % len(facts)).lower() != "y":
                print("[*] отмена")
                return
        added = feed_facts(args.memory, facts)
        olog("topics", "по тегам [%s] скормлено: %d фактов (из %d найденных)" % (", ".join(tags), len(added), len(facts)))
        print("[+] скормлено (уникальных): %d" % len(added))
    else:
        for f in facts[:12]:
            print("   · [%s] %s" % (f.get("source", ""), A.short(f["text"], 110)))


def cmd_find(args):
    """Поиск по тегам во ВСЕЙ памяти Анимы — «агент ищет всю инфу»."""
    tags = [t.strip().lower() for t in (args.tags or "").split(",") if t.strip()]
    if not tags:
        print("[!] задай теги: --tags «лампа, сон»")
        return
    mem = A.load_memory(args.memory)
    hits = []
    for f in mem.get("facts", []):
        ft = {t.lower() for t in f.get("tags", [])}
        score = sum(1 for t in tags if t in ft)
        if score:
            hits.append((score, f))
    hits.sort(key=lambda x: (-x[0], -x[1].get("id", 0)))
    print("=== ПАМЯТЬ ПО ТЕГАМ: %s ===" % ", ".join(tags))
    print("найдено фактов: %d (показаны первые %d)" % (len(hits), args.limit))
    for s, f in hits[:args.limit]:
        print("   #%d [%s] %s" % (f["id"], f.get("source", ""), A.short(f["text"], 130)))



# ------------------- пакет знаний агента («Анима 2.0»: владение) -------------------

AGENT_DIR = "agents"          # agents/<имя>/agent.json + pack.md


def agent_path(name):
    return os.path.join(AGENT_DIR, name)


def load_agent_cfg(name):
    p = os.path.join(agent_path(name), "agent.json")
    return jload(p, None)


def save_agent_cfg(name, cfg):
    os.makedirs(agent_path(name), exist_ok=True)
    jsave(os.path.join(agent_path(name), "agent.json"), cfg)


def _file_windows(text, tags, window=600, max_windows=6):
    """Куски файла вокруг вхождений тегов (если файл не влезает целиком)."""
    lows = text.lower()
    spans = []
    for t in tags:
        for m in re.finditer(re.escape(t.lower()), lows):
            spans.append(max(0, m.start() - window // 2))
    spans.sort()
    picked, last = [], -10**9
    for s in spans:
        if s - last >= window:
            picked.append(s)
            last = s
            if len(picked) >= max_windows:
                break
    return [text[max(0, s):max(0, s) + window].replace("\n\n", "\n") for s in picked] or [text[:window]]


def cmd_pack(args):
    """Собирает пакет знаний агента: ПОЛНЫЕ файлы зоны (не куски), выжимки из
    памяти Анимы, мосты, инстинкты. Бюджет — символов контекста, по умолчанию 30000
    (влезает в контекст локальной модели). Приоритет: файлы с фокус-тегами."""
    name = args.agent
    path = args.path
    if not os.path.isdir(path):
        print("[!] папка зоны не найдена: %s" % path)
        return
    tags = [t.strip().lower() for t in (args.tags or "").split(",") if t.strip()]
    budget = args.budget
    mem = A.load_memory(args.memory)
    files, _ = zone_scan(path, args.max_files)
    # приоритет: чем больше вхождений фокус-тегов, тем раньше и больше квота
    scored = []
    for fi in files:
        low = fi["text"].lower()
        score = sum(low.count(t) for t in tags) if tags else 1
        scored.append((score, fi))
    scored.sort(key=lambda x: -x[0])
    body, inventory, used = [], [], 0
    for score, fi in scored:
        rel, text = fi["path"], fi["text"]
        room = budget - used
        if room <= 0:
            inventory.append("  - %s (не влез в бюджет)" % rel)
            continue
        if len(text) <= room:
            body.append("### ФАЙЛ: %s (полностью, %d симв)\n%s" % (rel, len(text), text))
            used += len(text)
            inventory.append("  - %s (полностью, %d симв)" % (rel, len(text)))
        else:
            wins = _file_windows(text, tags)
            chunk = "\n[…]\n".join(wins)
            body.append("### ФАЙЛ: %s (выжимки вокруг вхождений тегов, %d из %d симв)\n%s" % (
                rel, len(chunk), len(text), chunk))
            used += len(chunk)
            inventory.append("  - %s (частично, окна по тегам)" % rel)
    # выжимки из памяти: факты, чей source лежит в зоне
    zhash = set()
    for fi in files:
        for ch in A.split_chunks(fi["text"], MAX_CHUNK):
            zhash.add(A.text_hash(ch))
    memfacts = [f for f in mem.get("facts", []) if f.get("hash") in zhash]
    # мосты, участвующие в фактах зоны + пользовательские связи
    byid = {f["id"]: f for f in mem.get("facts", [])}
    zids = {f["id"] for f in memfacts}
    bridges = {k: v for k, v in mem.get("bridges", {}).items()
               if tuple(int(x) for x in k.split("-"))[0] in zids and tuple(int(x) for x in k.split("-"))[1] in zids}
    links = jload("anima_links.json", {"linked": []})
    user_bridges = [l for l in links.get("linked", []) if l["a"] in zids and l["b"] in zids]
    instincts = [f["text"] for f in mem.get("facts", []) if f.get("source") == "ОНО/инстинкты"]
    md = ["# ПАКЕТ ЗНАНИЙ АГЕНТА «%s»" % name,
          "собран: %s | зона: %s | фокус-теги: %s | бюджет: %d симв (использовано: %d)" % (
              A.now(), os.path.abspath(path), ", ".join(tags) or "—", budget, used),
          "",
          "## ИНСТИНКТЫ (правила поведения)",
          "\n".join("• " + t for t in instincts) or "(инстинкты не скормлены — ono.py instincts)",
          "",
          "## ИНВЕНТАРЬ ЗОНЫ (%d файлов)" % len(files),
          "\n".join(inventory) or "(пусто)",
          "",
          "## МОСТЫ (%d в памяти, %d твоих)" % (len(bridges), len(user_bridges)),
          ]
    md.append("\n".join("• факт #%d ↔ #%d: «%s»" % (int(l["a"]), int(l["b"]), l["word"]) for l in user_bridges) or "(твоих мостов нет — они появятся в Ткаче)")
    md += ["", "## ВЫЖИМКИ ИЗ ПАМЯТИ (%d фактов зоны)" % len(memfacts)]
    md += ["• %s" % A.short(f["text"], 200) for f in memfacts[:40]]
    md += ["", "## ПОЛНЫЕ ЗНАНИЯ ЗОНЫ"]
    md += body
    os.makedirs(agent_path(name), exist_ok=True)
    open(os.path.join(agent_path(name), "pack.md"), "w", encoding="utf-8").write("\n".join(md))
    cfg = {"name": name, "zone": os.path.abspath(path), "tags": tags, "budget": budget,
           "built": A.now(), "used": used, "files": [fi["path"] for fi in files],
           "memfacts": len(memfacts), "user_bridges": len(user_bridges)}
    save_agent_cfg(name, cfg)
    olog("pack", "агент «%s»: пакет %d симв (файлов %d, фактов зоны %d)" % (name, used, len(files), len(memfacts)))
    print("=== АГЕНТ «%s» СОБРАН ===" % name)
    print("пакет: %s (%d симв из бюджета %d)" % (os.path.join(agent_path(name), "pack.md"), used, budget))
    print("файлов: %d | фактов зоны в памяти: %d | твоих мостов: %d" % (len(files), len(memfacts), len(user_bridges)))


def _pack_relevant(cfg, question, budget):
    """Контекст для ответа: векторная близость файлов пакета к вопросу + фокус-теги + мосты."""
    pack_path = os.path.join(agent_path(cfg["name"]), "pack.md")
    if not os.path.exists(pack_path):
        return None, ["пакет не собран — ono.py pack ..."]
    text = open(pack_path, encoding="utf-8").read()
    qtags = set(A.make_tags(question))
    focus = set(cfg.get("tags", [])) | qtags
    for m in re.findall(r"• факт #\d+ ↔ #\d+: «([^»]+)»", text):
        focus.add(m)
    files = re.split(r"### ФАЙЛ: ", text)[1:]
    qvec = None
    if V is not None:
        try:
            qvec = dict(V.embed(question))
        except Exception:
            qvec = None
    scored = []
    for f in files:
        low = f.lower()
        score = sum(low.count(t) for t in focus)
        if qvec is not None:
            try:
                fvec = dict(V.embed(f))
                inter = sum(w * qvec[i] for i, w in fvec.items() if i in qvec)
                na = math.sqrt(sum(w * w for w in fvec.values())) or 1.0
                nb = math.sqrt(sum(w * w for w in qvec.values())) or 1.0
                score = 2.0 * (inter / (na * nb)) + 1.0 * score
            except Exception:
                pass
        scored.append((score, f))
    scored.sort(key=lambda x: -x[0])
    ctx, used = [], 0
    for score, f in scored:
        if not score and ctx:
            continue
        if used + len(f) > budget:
            continue
        ctx.append("### ФАЙЛ: " + f)
        used += len(f)
        if used >= budget:
            break
    return ("\n".join(ctx) or text[:budget]), list(focus)

def cmd_say(args):
    cfg = load_agent_cfg(args.agent)
    if not cfg:
        print("[!] агента нет — сначала: ono.py pack --path ... --agent %s" % args.agent)
        return
    ctx, focus = _pack_relevant(cfg, args.question, cfg.get("budget", 30000))
    if ctx is None:
        print("[!] %s" % ctx[0])
        return
    if ollama_alive():
        prompt = ("Ты — агент «%s». Владеешь знаниями ниже (полные файлы зоны). "
                  "Отвечай ТОЛЬКО на их основе, по-деловому. Не выдумывай. "
                  "Если данных нет — честно скажи.\n\n%s\n\nВопрос: %s\nОтвет:" % (cfg["name"], ctx, args.question))
        ans = ollama_say(prompt)
        if ans:
            print(ans)
            return
    # цитатный режим: окна фактов из контекста по фокус-тегам
    lines = ["агент «%s» (фокус: %s):" % (cfg["name"], ", ".join(focus[:6]) or "—")]
    for para in ctx.split("### ФАЙЛ: ")[1:]:
        for t in focus:
            i = para.lower().find(t.lower())
            if i >= 0:
                lines.append("  • %s" % A.short(para[i:i + 260].replace("\n", " "), 240))
                break
    print("\n".join(lines) or "не знаю: в пакете нет данных по вопросу")


def cmd_bridge(args):
    """Управление агентом через мосты: мост «тегА → тегБ» расширяет фокус агента."""
    cfg = load_agent_cfg(args.agent)
    if not cfg:
        print("[!] агента нет — сначала pack")
        return
    tags = [t.strip().lower() for t in (args.tags or "").split(",") if t.strip()]
    if len(tags) < 2:
        print("[!] мост — это два тега: --tags «лампа, свет»")
        return
    word = args.word or "связь"
    cfg.setdefault("mymap", [])
    cfg["mymap"].append({"tags": tags, "word": word, "time": A.now()})
    save_agent_cfg(args.agent, cfg)
    # и в память Анимы, если факты этих тегов есть
    olog("bridge", "агент «%s»: мост %s → %s («%s»)" % (args.agent, tags[0], tags[1], word))
    print("[+] мост добавлен: %s → %s («%s») — агент теперь тянет тему «%s» из темы «%s»" % (tags[0], tags[1], word, tags[1], tags[0]))



def main():
    ap = argparse.ArgumentParser(description="ОНО — слой автономных агентов Anima")
    ap.add_argument("--memory", default="pet_memory.json")
    sub = ap.add_subparsers(dest="cmd", required=True)
    subs = []

    p = sub.add_parser("instincts", help="скормить факты-инстинкты агентов")
    subs.append(p)
    p.add_argument("--yes", action="store_true")
    p.set_defaults(func=cmd_instincts)

    p = sub.add_parser("zone", help="карта зоны (папки) и её кормление")
    subs.append(p)
    p.add_argument("--path", required=True)
    p.add_argument("--feed", action="store_true")
    p.add_argument("--max-files", type=int, default=30)
    p.set_defaults(func=cmd_zone)

    p = sub.add_parser("ask", help="one-shot вопрос агенту зоны")
    subs.append(p)
    p.add_argument("--path", required=True)
    p.add_argument("question")
    p.set_defaults(func=cmd_ask)

    p = sub.add_parser("agent", help="REPL агента зоны")
    subs.append(p)
    p.add_argument("--path", required=True)
    p.set_defaults(func=cmd_agent)

    p = sub.add_parser("surf", help="собрать знания из источников")
    subs.append(p)
    p.add_argument("--sources", default="sources.txt")
    p.add_argument("--feed", action="store_true")
    p.add_argument("--limit", type=int, default=8)
    p.add_argument("--yes", action="store_true")
    p.set_defaults(func=cmd_surf)

    p = sub.add_parser("daemon", help="автономный цикл: собрал → скормил → сон")
    subs.append(p)
    p.add_argument("--sources", default="sources.txt")
    p.add_argument("--interval", type=int, default=15, help="минут между циклами")
    p.add_argument("--limit", type=int, default=8)
    p.add_argument("--feed", action="store_true")
    p.add_argument("--tags", default="", help="теги поиска: Wikipedia+RSS каждый цикл")
    p.add_argument("--dream", type=int, default=1, help="1 — после кормления запустить сон Анимы")
    p.add_argument("--once", action="store_true", help="один цикл и выйти")
    p.set_defaults(func=cmd_daemon)

    p = sub.add_parser("topics", help="поиск по тегам: Wikipedia + RSS из sources.txt")
    p.add_argument("--tags", required=True, help="теги через запятую")
    p.add_argument("--sources", default="sources.txt")
    p.add_argument("--feed", action="store_true")
    p.add_argument("--limit", type=int, default=8, help="фактов на RSS-ленту")
    p.add_argument("--yes", action="store_true")
    p.set_defaults(func=cmd_topics)
    subs.append(p)

    p = sub.add_parser("find", help="искать по тегам во всей памяти Анимы")
    p.add_argument("--tags", required=True)
    p.add_argument("--limit", type=int, default=20)
    p.set_defaults(func=cmd_find)
    subs.append(p)

    p = sub.add_parser("pack", help="собрать пакет знаний агента из зоны")
    p.add_argument("--path", required=True)
    p.add_argument("--agent", required=True)
    p.add_argument("--tags", default="")
    p.add_argument("--budget", type=int, default=30000, help="символов контекста агента")
    p.add_argument("--max-files", type=int, default=30)
    p.set_defaults(func=cmd_pack)
    subs.append(p)

    p = sub.add_parser("say", help="вопрос агенту (по пакету знаний)")
    p.add_argument("--agent", required=True)
    p.add_argument("question")
    p.set_defaults(func=cmd_say)
    subs.append(p)

    p = sub.add_parser("bridge", help="управление агентом: мост тегА → тегБ")
    p.add_argument("--agent", required=True)
    p.add_argument("--tags", required=True, help="два тега через запятую")
    p.add_argument("--word", default="")
    p.set_defaults(func=cmd_bridge)
    subs.append(p)

    p = sub.add_parser("status", help="что Оно знает и сделал")
    subs.append(p)
    p.set_defaults(func=cmd_status)

    # --memory разрешаем и после подкоманды (SUPPRESS не затирает верхний default)
    for p in subs:
        p.add_argument("--memory", default=argparse.SUPPRESS)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
