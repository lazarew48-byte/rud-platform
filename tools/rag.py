# -*- coding: utf-8 -*-
"""RAG по файлам: индексация папки документов и поиск ответов с цитатами.

Индекс: core/rag_index.json — чанки (~800 знаков) с векторами vecmem.
Форматы: .md, .txt, .log, .py, .csv, .rst, .html; .pdf — если установлен pypdf.

CLI:
  python tools/rag.py index <папка> [--rebuild]     # построить/обновить индекс
  python tools/rag.py search "запрос" [--top 5]     # только фрагменты с цитатами
  python tools/rag.py ask "вопрос" [--ollama URL --model M]
                                                    # ответ модели + цитаты,
                                                    # без Ollama - фрагменты
"""

import argparse, base64, json, math, os, sys, time, urllib.request, zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE = os.path.join(ROOT, "core")
if not os.path.isdir(CORE):
    CORE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, CORE)
try:
    import vecmem
except SystemExit:
    vecmem = None
if vecmem is None:
    sys.exit("[!] рядом должен лежать core/vecmem.py (см. УПРАВЛЕНИЕ.md)")

INDEX = os.path.join(CORE, "rag_index.json")
DEFAULT_EXTS = [".md", ".txt", ".log", ".py", ".csv", ".rst", ".html", ".pdf"]


def read_text(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError:
            return None
        try:
            reader = PdfReader(path)
            return "\n".join((page.extract_text() or "") for page in reader.pages)
        except Exception:
            return None
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            return f.read()
    except OSError:
        return None


def chunks(text, size=800):
    """Разбиение по пустым строкам с уложением в чанки до size знаков."""
    out, cur = [], ""
    for para in text.split("\n\n"):
        para = para.strip()
        if not para:
            continue
        if len(para) > size:
            if cur:
                out.append(cur)
                cur = ""
            for i in range(0, len(para), size):
                out.append(para[i:i + size])
            continue
        if len(cur) + len(para) <= size:
            cur = (cur + "\n\n" + para).strip()
        else:
            if cur:
                out.append(cur)
            cur = para
    if cur:
        out.append(cur)
    return out


def load_index():
    if os.path.exists(INDEX):
        try:
            with open(INDEX, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"ver": 1, "dim": vecmem.DEFAULT_DIM, "k": vecmem.DEFAULT_K,
            "vecs": {}, "docs": {}, "files": {}}


def save_index(idx):
    tmp = INDEX + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(idx, f, ensure_ascii=False)
    os.replace(tmp, INDEX)


def build(folder, exts=None, rebuild=False):
    exts = exts or DEFAULT_EXTS
    if not os.path.isdir(folder):
        print("[!] папка не найдена: %s" % folder)
        return 1
    t0 = time.time()
    idx = load_index()
    dim, k = vecmem.DEFAULT_DIM, vecmem.DEFAULT_K
    if idx.get("dim") != dim or idx.get("wrev") != vecmem.WREV:
        idx = {"ver": 1, "dim": dim, "k": k, "wrev": vecmem.WREV,
               "vecs": {}, "docs": {}, "files": {}}
    docs = {}
    next_id = (max(int(i) for i in idx["docs"]) + 1) if idx["docs"] else 0
    added_files, added_chunks = 0, 0
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d != "__pycache__"]
        for name in filenames:
            if os.path.splitext(name)[1].lower() not in exts:
                continue
            path = os.path.join(dirpath, name)
            rel = os.path.relpath(path, ROOT)
            try:
                mtime = os.path.getmtime(path)
            except OSError:
                continue
            if not rebuild and str(rel) in idx["files"] and idx["files"][str(rel)] == mtime:
                continue
            text = read_text(path)
            if not text:
                continue
            if not rebuild and str(rel) in idx["files"]:
                for cid in [cid for cid, d in idx["docs"].items() if d["path"] == str(rel)]:
                    idx["docs"].pop(cid, None)
                    idx["vecs"].pop(cid, None)
            parts = chunks(text)
            for i, part in enumerate(parts):
                line = text.count("\n", 0, max(0, text.find(part) if part in text else 0)) + 1
                docs[str(next_id)] = {"path": rel, "line": line, "text": part}
                next_id += 1
                added_chunks += 1
            idx["files"][str(rel)] = mtime
            added_files += 1
    if docs:
        all_ids = list(idx["docs"].keys()) + list(docs.keys())
        idx["docs"].update(docs)
        dim = idx["dim"]
        vecs = [vecmem.embed(idx["docs"][cid]["text"], dim, 100000) for cid in all_ids]
        df = vecmem.docfreq(vecs, dim)
        idf = vecmem.idf_from(df, max(1, len(all_ids)))
        for cid in all_ids:
            v = vecmem.embed(idx["docs"][cid]["text"], dim, k, idf=idf)
            if v:
                idx["vecs"][cid] = vecmem.pack_vec(v)
        dfmap = {str(i): c for i, c in df.items()}
        idx["df"] = dfmap
        idx["n_docs"] = len(all_ids)
    idx["updated"] = time.strftime("%Y-%m-%d %H:%M")
    save_index(idx)
    print("=== RAG-ИНДЕКС ===")
    print("файлов проиндексировано сейчас: %d | новых чанков: %d | всего чанков: %d" % (
        added_files, added_chunks, len(idx["docs"])))
    print("папка: %s | индекс: %s | время: %.1f с" % (folder, INDEX, time.time() - t0))
    return 0


def _idf(idx):
    df = {int(i): c for i, c in idx.get("df", {}).items()}
    return vecmem.idf_from(df, max(1, idx.get("n_docs", 1)))


def search(query, top=5):
    idx = load_index()
    if not idx["vecs"]:
        return None, []
    idf = _idf(idx)
    qv = vecmem.embed(query, idx["dim"], idx["k"], idf=idf)
    if not qv:
        return [], []
    qmap = dict(qv)
    qnorm = math.sqrt(sum(w * w for w in qmap.values())) or 1.0
    scores = []
    for cid, packed in idx["vecs"].items():
        v = dict(vecmem.unpack_vec(packed))
        dot = sum(w * qmap[i] for i, w in v.items() if i in qmap)
        if dot <= 0:
            continue
        na = math.sqrt(sum(w * w for w in v.values())) or 1.0
        scores.append((dot / (na * qnorm), cid))
    scores.sort(key=lambda x: -x[0])
    out = []
    for s, cid in scores[:top]:
        d = idx["docs"].get(cid, {})
        out.append((s, "%s:%s" % (d.get("path", "?"), d.get("line", "?")), d.get("text", "")))
    return out, idx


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


def ask(query, top=5, ollama_url="", model=""):
    res, idx = search(query, top)
    if res is None:
        print("[!] индекс пуст — сначала: python tools/rag.py index <папка>")
        return
    if not res:
        print("(в документах ничего не найдено)")
        return
    print("=== СПРОШЕНО ПО ДОКУМЕНТАМ: «%s» ===" % query)
    for s, where, text in res:
        print("   %5.1f%%  [%s]" % (s * 100, where))
        print("   %s" % text[:300].replace("\n", " / "))
    answer = ""
    if ollama_url:
        context = "\n\n".join(
            "[%d] %s\n%s" % (i + 1, where, text) for i, (s, where, text) in enumerate(res))
        prompt = (
            "Ты отвечаешь на вопросы пользователя ТОЛЬКО по приведённым фрагментам "
            "его документов. Отвечай на русском. Для каждого утверждения указывай "
            "источник в квадратных скобках, например [1]. Если ответа во фрагментах "
            "нет — честно скажи, что в документах ответа нет.\n\n"
            "ФРАГМЕНТЫ:\n%s\n\nВОПРОС: %s\n\nОТВЕТ:" % (context, query))
        answer = _ollama_generate(ollama_url, model, prompt).strip()
    if answer:
        print("\n=== ОТВЕТ ===\n%s" % answer)
    else:
        print("\n(модель не подключена — показаны найденные фрагменты; "
              "запусти Ollama для живого ответа)")


def main():
    ap = argparse.ArgumentParser(description="RAG по файлам RUD PLATFORM")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("index", help="индексировать папку")
    p.add_argument("folder")
    p.add_argument("--ext", default=",".join(DEFAULT_EXTS))
    p.add_argument("--rebuild", action="store_true")
    p = sub.add_parser("search", help="фрагменты по запросу")
    p.add_argument("query")
    p.add_argument("--top", type=int, default=5)
    p = sub.add_parser("ask", help="ответ модели с цитатами")
    p.add_argument("query")
    p.add_argument("--top", type=int, default=5)
    p.add_argument("--ollama", default="")
    p.add_argument("--model", default="qwen2.5:3b")
    args = ap.parse_args()
    if args.cmd == "index":
        sys.exit(build(args.folder, [e.strip().lower() for e in args.ext.split(",")],
                       args.rebuild))
    elif args.cmd == "search":
        res, _ = search(args.query, args.top)
        if res is None:
            print("[!] индекс пуст — сначала: python tools/rag.py index <папка>")
            return
        if not res:
            print("(ничего не найдено)")
            return
        for s, where, text in res:
            print("   %5.1f%%  [%s]  %s" % (s * 100, where, text[:200].replace("\n", " / ")))
    elif args.cmd == "ask":
        ask(args.query, args.top, args.ollama, args.model)


if __name__ == "__main__":
    main()
