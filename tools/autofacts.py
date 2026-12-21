# -*- coding: utf-8 -*-
"""Автофакты RUD PLATFORM: память растёт от жизни, а не от ручного ввода.

Читает файл с репликами (лог чата/ТГ, заметки), моделью Ollama выделяет до
нескольких важных фактов и дописывает их в pet_memory.json (source=chat).
Дубли не добавляет: совпадение с уже живущими фактами (по подстроке) и
повторы внутри одного прогона отбрасываются.

Без Ollama печатает инструкцию и ничего не меняет.

CLI:
  python tools/autofacts.py --file ПУТЬ [--max 3] [--ollama URL] [--model NAME]
  python tools/autofacts.py --text "реплика..."     # разовая реплика
"""

import argparse, json, os, re, sys, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE = os.path.join(ROOT, "core")
if not os.path.isdir(CORE):
    CORE = os.path.dirname(os.path.abspath(__file__))
MEMORY = os.path.join(CORE, "pet_memory.json")
DEFAULT_URL = "http://127.0.0.1:11434"
DEFAULT_MODEL = "qwen2.5:3b"


def _ollama_ok(url):
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/api/tags", timeout=3) as r:
            json.loads(r.read().decode("utf-8"))
        return True
    except Exception:
        return False


def _gen(url, model, prompt, timeout=120):
    try:
        req = urllib.request.Request(
            url.rstrip("/") + "/api/generate",
            data=json.dumps({"model": model, "prompt": prompt, "stream": False}).encode("utf-8"),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8")).get("response", "")
    except Exception:
        return ""


def _norm(s):
    s = (s or "").lower().replace("ё", "е")
    return re.sub(r"[^a-zа-я0-9 ]+", " ", s).strip()


def _load_mem(path=MEMORY):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"state": {}, "facts": []}


def _next_id(mem):
    nums = []
    for f in mem.get("facts", []):
        try:
            nums.append(int(f["id"]))
        except (TypeError, ValueError):
            pass
    return (max(nums) + 1) if nums else 1


def extract_facts(text, url, model, max_n=3):
    """Реплики -> список фактов (короткие строки)."""
    tail = "\n".join(text.splitlines()[-40:])[-4000:]
    out = _gen(url, model,
               "Ниже реплики диалога с пользователем. Извлеки до %d важных фактов "
               "о пользователе и событиях. Каждый факт — отдельная строка, коротко "
               "(до 120 знаков), без пояснений, без списков с номерами:\n\n%s\n\nФакты:"
               % (max_n, tail)).strip()
    facts = []
    for line in out.splitlines():
        line = line.strip().lstrip("-•*0123456789. ")
        if 15 <= len(line) <= 250 and "факт" not in line.lower()[:10]:
            facts.append(line)
    return facts[:max_n]


def dedupe(candidates, mem):
    """Убираем дубли с уже живущими фактами и внутри партии."""
    existing = [_norm(f.get("text", "")) for f in mem.get("facts", [])]
    batch, added = set(), []
    for c in candidates:
        nc = _norm(c)
        if not nc or nc in batch:
            continue
        if any(nc in e or e in nc for e in existing if e):
            continue
        batch.add(nc)
        added.append(c)
    return added


def cmd_run(file_path, text, url, model, max_n=3):
    print("=== АВТОФАКТЫ (%s) ===" % model)
    if not _ollama_ok(url):
        print("[!] нужен Ollama: запусти модель (ollama serve) и повтори")
        return 1
    if file_path:
        if not os.path.exists(file_path):
            print("[!] файл не найден: %s" % file_path)
            return 1
        try:
            with open(file_path, encoding="utf-8", errors="ignore") as f:
                text = (text or "") + "\n" + f.read()
        except OSError as e:
            print("[!] не смог прочитать файл: %s" % e)
            return 1
    if not (text or "").strip():
        print("[!] нечего анализировать: укажи --file или --text")
        return 1
    candidates = extract_facts(text, url, model, max_n)
    mem = _load_mem()
    added = dedupe(candidates, mem)
    if not added:
        print("новых фактов: 0 (всё уже в памяти или модель ничего не выделила)")
        return 0
    next_id = _next_id(mem)
    for i, c in enumerate(added):
        mem["facts"].append({"id": next_id + i, "source": "chat", "text": c})
    mem["state"]["facts_count"] = len(mem["facts"])
    with open(MEMORY, "w", encoding="utf-8") as f:
        json.dump(mem, f, ensure_ascii=False, indent=1)
    print("добавлено фактов: %d" % len(added))
    for i, c in enumerate(added):
        print("  #%d [chat] %s" % (next_id + i, c))
    return 0


def main():
    ap = argparse.ArgumentParser(description="Автофакты RUD PLATFORM")
    ap.add_argument("--file", default="", help="файл с репликами")
    ap.add_argument("--text", default="", help="разовая реплика")
    ap.add_argument("--max", type=int, default=3)
    ap.add_argument("--ollama", default=DEFAULT_URL)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    args = ap.parse_args()
    sys.exit(cmd_run(args.file, args.text, args.ollama, args.model, args.max))


if __name__ == "__main__":
    main()
