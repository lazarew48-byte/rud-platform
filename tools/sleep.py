# -*- coding: utf-8 -*-
"""Дневной цикл «Сон» RUD PLATFORM: Анима ложится спать и перерабатывает день.

Шаги цикла:
  1. Компакт памяти (tools/cascade.py): старые факты сворачиваются в сводки.
  2. Из живых фактов и сводок модель Ollama пишет короткий сон Анимы
     (3-4 предложения) — то, как день осел в памяти.
  3. Сон дописывается в память как факт (source=dream) и попадает в
     векторный индекс — его можно найти через «Recall».
Без Ollama сон получается механическим (сводки дня), но цикл не ломается.

CLI:
  python tools/sleep.py [--keep 30] [--ollama URL] [--model NAME]
"""

import argparse, json, os, subprocess, sys, urllib.request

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


def _do_compact(keep, url, model):
    try:
        p = subprocess.run(
            [sys.executable, os.path.join(ROOT, "tools", "cascade.py"),
             "compact", "--keep", str(keep), "--ollama", url, "--model", model],
            capture_output=True, timeout=300, encoding="utf-8", errors="ignore")
        return (p.stdout or "") + (p.stderr or "")
    except Exception as e:
        return "(компакт не прошёл: %s)" % e


def _material(mem):
    live = [f for f in mem.get("facts", []) if not f.get("archived")]
    live = sorted(live, key=lambda f: f.get("id", 0))[-10:]
    summaries = mem.get("summaries", [])[-3:]
    lines = ["- " + " ".join(f.get("text", "").split()) for f in live]
    lines += ["- (сводка) " + " ".join(s.get("text", "").split()) for s in summaries]
    return "\n".join(lines) or "- (пустой день)"


def _dream_text(material, url, model):
    out = _gen(url, model,
               "Ты Анима — цифровая хранительница памяти. Напиши короткий сон "
               "(3-4 предложения, до 500 знаков) о том, как тебе снился сегодня "
               "прошедший день. Используй материал ниже. Только сам сон, без пояснений.\n\n"
               "Материал дня:\n%s\n\nСон:" % material).strip()
    if 40 <= len(out) <= 900 and "\n\n" not in out:
        return out
    return ""


def _mech_dream(mem):
    summaries = mem.get("summaries", [])[-3:]
    if summaries:
        return "Мне снился день: " + " · ".join(
            " ".join(s.get("text", "").split())[:160] for s in summaries)
    live = [f for f in mem.get("facts", []) if not f.get("archived")]
    if live:
        return "Мне снился день: " + " · ".join(
            " ".join(f.get("text", "").split())[:120] for f in live[-3:])
    return ""


def cmd_run(keep=30, url=DEFAULT_URL, model=DEFAULT_MODEL):
    print("=== СОН АНИМЫ (%s) ===" % model)
    out = _do_compact(keep, url, model)
    brief = [l.strip() for l in out.splitlines() if l.strip().startswith(("горячий", "новых", "архивировать"))]
    print("шаг 1 (компакт): " + (" | ".join(brief) if brief else out.strip()[:120]))
    mem = _load_mem()
    material = _material(mem)
    dream = ""
    if _ollama_ok(url):
        dream = _dream_text(material, url, model)
    mech = False
    if not dream:
        dream = _mech_dream(mem)
        mech = True
    if not dream:
        print("[!] и модель, и механика не дали материала — сон не сложился")
        return 1
    next_id = _next_id(mem)
    mem["facts"].append({"id": next_id, "source": "dream", "text": dream})
    mem["state"]["facts_count"] = len(mem["facts"])
    with open(MEMORY, "w", encoding="utf-8") as f:
        json.dump(mem, f, ensure_ascii=False, indent=1)
    try:
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        if os.path.isdir(os.path.join(ROOT, "core")):
            sys.path.insert(0, os.path.join(ROOT, "core"))
        import vecmem
        vecmem.build(MEMORY, quiet=True)
        vnote = "индекс обновлён"
    except SystemExit:
        vnote = "(векторный слой не подключён)"
    except Exception as e:
        vnote = "(индекс не пересобран: %s)" % e
    print("шаг 2 (%s): сон #%d записан" % ("модель" if not mech else "механика", next_id))
    print("\n%s\n" % dream)
    print("шаг 3: %s — сон найдётся через «Recall»" % vnote)
    return 0


def main():
    ap = argparse.ArgumentParser(description="Дневной цикл «Сон» RUD PLATFORM")
    ap.add_argument("--keep", type=int, default=30)
    ap.add_argument("--ollama", default=DEFAULT_URL)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    args = ap.parse_args()
    sys.exit(cmd_run(args.keep, args.ollama, args.model))


if __name__ == "__main__":
    main()
