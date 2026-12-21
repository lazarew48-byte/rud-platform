# -*- coding: utf-8 -*-
"""Каскадная память RUD PLATFORM: горячее / среднее / холодное.

Уровни строятся над общим файлом памяти core/pet_memory.json:
  • горячий — последние факты (по id), всегда под рукой;
  • средний — сводки групп старых фактов (Ollama сжимает текстом, без неё —
    механическое сжатие);
  • холодный — факты помечены archived=true (не удаляются!), в сводки не
    попадают повторно, в поиске по факту остаются доступны.

Ничего не теряется: бэкап памяти пишется в pet_memory_cascade_backup.json
перед каждым compact.

CLI:
  python tools/cascade.py compact [--keep 30] [--ollama URL --model M]
  python tools/cascade.py recall "вопрос" [--top 6]
  python tools/cascade.py report
"""

import argparse, json, os, sys, time, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE = os.path.join(ROOT, "core")
if not os.path.isdir(CORE):
    CORE = os.path.dirname(os.path.abspath(__file__))
MEMORY = os.path.join(CORE, "pet_memory.json")
sys.path.insert(0, CORE)
try:
    import vecmem
    _VEC = True
except (ImportError, SystemExit):
    vecmem, _VEC = None, False


def load_mem():
    try:
        with open(MEMORY, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"state": {}}


def save_mem(mem):
    tmp = MEMORY + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(mem, f, ensure_ascii=False, indent=1)
    os.replace(tmp, MEMORY)


def _num_id(fid):
    try:
        return (0, int(fid))
    except (TypeError, ValueError):
        return (1, str(fid))


def _plural(n, one, few, many):
    n = abs(int(n)) % 100
    if 11 <= n <= 19:
        return many
    n %= 10
    if n == 1:
        return one
    if 2 <= n <= 4:
        return few
    return many


def _ollama_generate(url, model, prompt, timeout=180):
    try:
        req = urllib.request.Request(
            url.rstrip("/") + "/api/generate",
            data=json.dumps({"model": model, "prompt": prompt, "stream": False}).encode("utf-8"),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8")).get("response", "")
    except Exception:
        return ""


def _ollama_ok(url):
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/api/tags", timeout=3) as r:
            json.loads(r.read().decode("utf-8"))
        return True
    except Exception:
        return False


def _mech_summary(facts):
    """Механическое сжатие без модели: короткие срезы фактов через « · »."""
    seen, parts = set(), []
    for f in facts:
        snip = " ".join(f.get("text", "").split())[:60]
        key = snip.lower()
        if snip and key not in seen:
            seen.add(key)
            parts.append(snip)
        if len(parts) >= 6:
            break
    return "(%d фактов) %s" % (len(facts), " · ".join(parts)) if parts else ""


def cmd_compact(keep, ollama_url="", model=""):
    mem = load_mem()
    facts = mem.get("facts", [])
    if not facts:
        print("[!] память пуста — компактить нечего")
        return
    live = [f for f in facts if not f.get("archived")]
    hot = set(str(f["id"]) for f in sorted(live, key=lambda f: _num_id(f["id"]))[-keep:])
    old = [f for f in live if str(f["id"]) not in hot]
    if not old:
        print("=== КОМПАКТ ПАМЯТИ ===\nархивировать нечего: живых фактов %d, лимит горячего %d" % (
            len(live), keep))
        return
    groups = {}
    for f in old:
        groups.setdefault(f.get("source") or "manual", []).append(f)
    use_model = bool(ollama_url) and _ollama_ok(ollama_url)
    summaries = mem.setdefault("summaries", [])
    n_new = 0
    for source, group in sorted(groups.items()):
        text = ""
        if use_model:
            joined = "\n".join("- " + f.get("text", "") for f in group[:40])
            text = _ollama_generate(
                ollama_url, model,
                "Сожми эти заметки в одно-два предложения на русском, "
                "сохранив конкретику (имена, числа, итоги). Только сжатие, без комментариев:\n\n"
                + joined).strip()
        if not text:
            text = _mech_summary(group)
        if not text:
            continue
        summaries.append({"text": text, "source": source,
                          "created": time.strftime("%Y-%m-%d %H:%M"),
                          "covers": [f["id"] for f in group]})
        for f in group:
            f["archived"] = True
        n_new += 1
    # бэкап до записи
    try:
        import shutil
        shutil.copyfile(MEMORY, os.path.join(CORE, "pet_memory_cascade_backup.json"))
    except OSError:
        pass
    mem["cascade"] = mem.get("cascade", {})
    mem["cascade"]["last_compact"] = time.strftime("%Y-%m-%d %H:%M")
    save_mem(mem)
    print("=== КОМПАКТ ПАМЯТИ ===")
    print("горячий уровень: %d %s | архивировано: %d | новых сводок: %d (всего %d)" % (
        len(live) - len(old), _plural(len(live) - len(old), "факт", "факта", "фактов"),
        len(old), n_new, len(summaries)))
    print("модель: %s | бэкап: core/pet_memory_cascade_backup.json" %
          ("Ollama " + model if use_model else "механика (Ollama недоступна)"))
    if summaries:
        print("\nПоследние сводки:")
        for s in summaries[-5:]:
            print("  [%s] %s" % (s["source"], s["text"][:120]))


def cmd_recall(query, top=6):
    mem = load_mem()
    live = [f for f in mem.get("facts", []) if not f.get("archived")]
    hot = sorted(live, key=lambda f: _num_id(f["id"]))[-10:][::-1]
    print("=== КАСКАДНАЯ ПАМЯТЬ: «%s» ===" % query)
    print("\n— ГОРЯЧЕЕ (последние факты) —")
    if hot:
        for f in hot:
            snip = " ".join(f.get("text", "").split())
            print("  #%s [%s] %s" % (f["id"], f.get("source", ""), snip[:110]))
    else:
        print("  (пусто)")
    print("\n— РЕЛЕВАНТНОЕ (по смыслу) —")
    if _VEC and mem.get("facts"):
        try:
            vecmem.build(MEMORY, quiet=True)
            res, _ = vecmem.search(MEMORY, query, top)
            if res:
                for s, f in res:
                    print("  %5.1f%%  #%s [%s] %s" % (
                        s * 100, f["id"], f.get("source", ""),
                        " ".join(f.get("text", "").split())[:110]))
            else:
                print("  (пусто)")
        except Exception as e:
            print("  (векторный слой недоступен: %s)" % e)
    else:
        print("  (векторный слой не подключён)")
    print("\n— СРЕДНЕЕ (сводки) —")
    for s in mem.get("summaries", []):
        print("  [%s] %s" % (s.get("source", ""), " ".join(s.get("text", "").split())[:120]))


def cmd_report():
    mem = load_mem()
    facts = mem.get("facts", [])
    live = [f for f in facts if not f.get("archived")]
    cas = mem.get("cascade", {})
    print("=== КАСКАДНАЯ ПАМЯТЬ: СОСТОЯНИЕ ===")
    print("всего фактов: %d | горячих (живых): %d | архивных: %d | сводок: %d" % (
        len(facts), len(live), len(facts) - len(live), len(mem.get("summaries", []))))
    print("последний компакт: %s" % cas.get("last_compact", "не проводился"))
    print("бэкап после компакта: core/pet_memory_cascade_backup.json")
    if _VEC:
        print("векторный слой: подключён (recall ищет по смыслу)")
    else:
        print("векторный слой: не подключён (нужен core/vecmem.py)")


def main():
    ap = argparse.ArgumentParser(description="Каскадная память RUD PLATFORM")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("compact", help="сжать старые факты в сводки")
    p.add_argument("--keep", type=int, default=30)
    p.add_argument("--ollama", default="")
    p.add_argument("--model", default="qwen2.5:3b")
    p = sub.add_parser("recall", help="контекст из трёх уровней")
    p.add_argument("query")
    p.add_argument("--top", type=int, default=6)
    sub.add_parser("report", help="состояние каскада")
    args = ap.parse_args()
    if args.cmd == "compact":
        cmd_compact(args.keep, args.ollama, args.model)
    elif args.cmd == "recall":
        cmd_recall(args.query, args.top)
    elif args.cmd == "report":
        cmd_report()
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
