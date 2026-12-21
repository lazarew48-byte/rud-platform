# -*- coding: utf-8 -*-
"""Самопроверка RUD PLATFORM: агент действительно знает или делает вид.

Три проверки:
  1. ПАМЯТЬ (retrieval) — из каждого факта памяти составляется запрос из его
     значимых слов; факт должен попадать в топ-3 векторного поиска.
     Показывает % попаданий и список провалов.
  2. ДОКУМЕНТЫ (retrieval) — то же самое для RAG-индекса core/rag_index.json.
  3. ЗНАНИЯ (только с Ollama) — модель составляет вопрос по факту, отвечает
     на него с контекстом памяти; ответ должен содержать ключевые слова
     факта. Берём до 5 фактов, чтобы не разорять бюджет.

Это проверка поиска и знаний, а не красноречия: провал — сигнал пересобрать
индекс или почистить память, а не приговор модели.

CLI:
  python tools/evals.py run [--memory PATH] [--top 3]
  python tools/evals.py memory | docs | knowledge [--memory PATH]
"""

import argparse, json, os, sys, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE = os.path.join(ROOT, "core")
if not os.path.isdir(CORE):
    CORE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, CORE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
try:
    import vecmem
    _VEC = True
except (ImportError, SystemExit):
    vecmem, _VEC = None, False
try:
    import rag
    _RAG = True
except (ImportError, SystemExit):
    rag, _RAG = None, False

MEMORY = os.path.join(CORE, "pet_memory.json")
RAG_INDEX = os.path.join(CORE, "rag_index.json")


def load_mem(path=MEMORY):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"state": {}}


def _num_id(fid):
    try:
        return (0, int(fid))
    except (TypeError, ValueError):
        return (1, str(fid))


def key_query(text, limit=6):
    """Запрос из самого текста: самые длинные значимые токены."""
    if not _VEC:
        return ""
    toks = sorted({t for t, w in vecmem.vec_tokens(text) if w >= 1.0},
                  key=lambda w: -len(w))[:limit]
    return " ".join(toks)


def cmd_memory(top=3, memory=MEMORY):
    if not _VEC:
        print("[!] векторный слой не подключён (нужен core/vecmem.py)")
        return 1
    mem = load_mem(memory)
    live = [f for f in mem.get("facts", []) if not f.get("archived")]
    if len(live) < 5:
        print("(фактов слишком мало для проверки: %d — минимум 5)" % len(live))
        return 0
    vecmem.build(memory, quiet=True)
    ok, fails = 0, []
    for f in live:
        q = key_query(f.get("text", ""))
        if not q:
            continue
        res, _ = vecmem.search(memory, q, top)
        ids = [str(r[1].get("id")) for r in res]
        if str(f["id"]) in ids:
            ok += 1
        else:
            fails.append((f["id"], f.get("source", ""), f.get("text", "")[:70], ids))
    print("=== ПРОВЕРКА: ПАМЯТЬ (retrieval) ===")
    if live:
        print("попадание в топ-%d: %d из %d = %.0f%%" % (top, ok, len(live), ok * 100.0 / len(live)))
    if fails:
        print("провалы:")
        for fid, src, snip, ids in fails[:5]:
            print("  #%s [%s] %s | в топе: %s" % (fid, src, snip, ",".join(ids[:top]) or "—"))
    return 0


def cmd_docs(top=3):
    if not _RAG:
        print("[!] RAG не подключён (нужен tools/rag.py)")
        return 1
    if not os.path.exists(RAG_INDEX):
        print("(RAG-индекс пуст — сначала: python tools/rag.py index <папка>)")
        return 0
    idx = rag.load_index()
    if not idx["vecs"]:
        print("(RAG-индекс пуст)")
        return 0
    ok, fails, n = 0, [], 0
    for cid, doc in list(idx["docs"].items())[:50]:
        q = key_query(doc.get("text", ""))
        if not q:
            continue
        n += 1
        res, _ = rag.search(q, top)
        wheres = [w for _s, w, _t in res]
        where = "%s:%s" % (doc.get("path", "?"), doc.get("line", "?"))
        if where in wheres:
            ok += 1
        else:
            fails.append((where, doc.get("text", "")[:60], wheres[:top]))
    print("=== ПРОВЕРКА: ДОКУМЕНТЫ (retrieval) ===")
    if n:
        print("попадание в топ-%d: %d из %d = %.0f%%" % (top, ok, n, ok * 100.0 / n))
    if fails:
        print("провалы:")
        for where, snip, wheres in fails[:5]:
            print("  %s «%s» | в топе: %s" % (where, snip, ",".join(wheres) or "—"))
    return 0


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


def cmd_knowledge(ollama_url, model, memory=MEMORY, sample=5):
    if not _VEC:
        print("=== ПРОВЕРКА: ЗНАНИЯ ===")
        print("[!] векторный слой не подключён")
        return 1
    if not ollama_url or not _ollama_ok(ollama_url):
        print("=== ПРОВЕРКА: ЗНАНИЯ ===")
        print("(проверка знаний требует Ollama — пропущена; запусти модель и повтори)")
        return 0
    mem = load_mem(memory)
    live = [f for f in mem.get("facts", []) if not f.get("archived")]
    if not live:
        print("(память пуста)")
        return 0
    live = sorted(live, key=lambda f: _num_id(f["id"]))
    sample_facts = live[-sample:]
    ok, fails = 0, []
    for f in sample_facts:
        base = " ".join(f.get("text", "").split())
        q1 = _gen(ollama_url, model,
                  "Составь один короткий вопрос на русском, ответом на который "
                  "служит следующий факт. Только вопрос, без пояснений:\n\n"
                  "Факт: %s\n\nВопрос:" % base).strip().strip('"')
        if not q1:
            fails.append((f["id"], "модель не составила вопрос"))
            continue
        recall = _gen(ollama_url, model,
                      "Ответь на вопрос на русском, опираясь только на эти факты "
                      "из памяти. Если ответа нет — так и скажи.\n\nФАКТЫ:\n%s\n\n"
                      "ВОПРОС: %s\n\nОТВЕТ:" % ("\n".join("- " + " ".join(x.get("text", "").split())
                                                          for x in live[-20:]), q1))
        low = recall.lower()
        keys = [t for t in key_query(base, 8).split() if len(t) > 3]
        hit = any(k in low for k in keys) if keys else bool(recall.strip())
        if hit:
            ok += 1
        else:
            fails.append((f["id"], "ответ не содержит ключевых слов факта"))
    print("=== ПРОВЕРКА: ЗНАНИЯ (Ollama %s) ===" % model)
    print("верных ответов: %d из %d" % (ok, len(sample_facts)))
    for fid, why in fails:
        print("  провал: факт #%s — %s" % (fid, why))
    return 0


def main():
    ap = argparse.ArgumentParser(description="Самопроверка RUD PLATFORM")
    ap.add_argument("cmd", choices=["run", "memory", "docs", "knowledge"])
    ap.add_argument("--memory", default=MEMORY)
    ap.add_argument("--top", type=int, default=3)
    ap.add_argument("--ollama", default="")
    ap.add_argument("--model", default="qwen2.5:3b")
    args = ap.parse_args()
    if args.cmd == "memory":
        sys.exit(cmd_memory(args.top, args.memory))
    elif args.cmd == "docs":
        sys.exit(cmd_docs(args.top))
    elif args.cmd == "knowledge":
        sys.exit(cmd_knowledge(args.ollama, args.model, args.memory))
    else:
        rc = cmd_memory(args.top, args.memory)
        rc += cmd_docs(args.top)
        rc += cmd_knowledge(args.ollama, args.model, args.memory)
        print("\nЭто проверка поиска и знаний; провалы — повод пересобрать индекс, "
              "а не приговор модели.")
        sys.exit(0 if rc == 0 else 1)


if __name__ == "__main__":
    main()
