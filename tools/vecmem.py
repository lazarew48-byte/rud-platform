#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VECMEM — векторная память Анимы 2.0 (только stdlib, работает офлайн).

Каждый факт памяти превращается в разреженный вектор (top-K компонент) и
сохраняется рядом с живой памятью в pet_memory_vec.json (формат JSON).
Поиск — по косинусной близости: «сны» находят «сон», «снился»; кодовые
запросы находят код (комбинированный токенизатор: текст + код).

Гибридный вектор строится из слоёв:
  • слова (рус/англ), стоп-слова вычтены; идентификаторы кода разбиваются
    на смысловые части: dream_log → dream + log, DreamLog → dream + log;
  • структурные слова кода (def, return, self...) — вес 0.15;
  • символьные 2- и 3-граммы — устойчивость к морфологии («сны», «снился»);
  • IDF — частые компоненты обесцениваются (df хранится в индексе).

Веса нормируются L2, квантуются в 0..255; хранение [idx, вес] × K,
zlib + base64 → строка JSON (~200 байт/факт).

Команды:
  python vecmem.py build  --memory pet_memory.json          # построить/дополнить
  python vecmem.py search "вопрос" [--top 10] [--memory X]  # поиск по смыслу
  python vecmem.py stats   --memory pet_memory.json         # состояние индекса

Лицензия MIT.
"""

import argparse
import base64
import hashlib
import json
import math
import os
import re
import struct
import sys
import time
import zlib

try:
    import anima_atlas as A
except ImportError:
    _core = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "core")
    if os.path.isdir(_core):
        sys.path.insert(0, _core)
    try:
        import anima_atlas as A
    except ImportError:
        sys.exit("[!] рядом должен лежать anima_atlas.py (ядро)")

DEFAULT_DIM = 512
DEFAULT_K = 32
VECFILE = "pet_memory_vec.json"
WREV = 5  # ревизия алгоритма весов: смена WREV вызывает полную пересборку индекса

RUSTOPS = {"и", "в", "на", "с", "что", "это", "не", "как", "а", "по", "для", "из", "у", "же",
           "то", "бы", "их", "так", "мне", "он", "она", "мы", "вы", "я", "его", "все", "но",
           "или", "к", "за", "до", "при", "ты", "они", "нас", "него", "еще", "ещё", "быть",
           "был", "была", "были", "есть", "мой", "моя", "свою", "свой"}
ENSTOP = {"the", "a", "an", "of", "and", "or", "to", "in", "on", "for", "is", "are", "it",
          "this", "that", "with", "as", "by", "at", "be", "was", "were"}
STRUCT = {"def", "return", "import", "self", "if", "else", "elif", "for", "while", "try",
          "except", "class", "print", "true", "false", "none", "int", "str", "len", "open",
          "range", "from", "in", "and", "or", "not", "with", "pass", "break", "continue",
          "lambda", "global", "yield", "assert", "raise", "finally", "del"}


def vec_tokens(text):
    """Комбинированный токенизатор: текст + код (snake_case, camelCase, числа)."""
    text = text.lower().replace("ё", "е")
    raw = re.findall(r"[а-яa-z0-9_]+", text)
    words = []
    for chunk in raw:
        for part in chunk.split("_"):
            if part.isdigit():
                words.append(part)
                continue
            for piece in re.findall(r"[a-z]+|[а-я]+|[0-9]+", part):
                words.append(piece)
    out = []
    for w in words:
        if len(w) < 2:
            continue
        if w in RUSTOPS or w in ENSTOP:
            continue
        if w in STRUCT:
            out.append((w, 0.12))
        elif w.isdigit():
            out.append((w, 0.5))
        elif _looks_like_hash(w):
            # hex/base64 мусор (sha512, integrity): без n-грамм, пониженный вес
            out.append((w, 0.35))
        else:
            out.append((w, 1.0))
        if not _looks_like_hash(w) and not w.isdigit():
            if len(w) >= 4:
                for i in range(len(w) - 2):
                    out.append((w[i:i + 3], 0.25))
            if len(w) >= 3:
                out.append((w[:2], 0.12))
    return out


def _looks_like_hash(w):
    """Hex/base64-подобный токен: буквы+цифры вперемешку, длиной 8+."""
    if len(w) < 8:
        return False
    has_d, has_a = False, False
    for ch in w:
        if ch.isdigit():
            has_d = True
        elif ch.isalpha():
            has_a = True
        else:
            return False
    return has_d and has_a


def _md5(s):
    return hashlib.md5(s.encode("utf-8"))


def embed(text, dim=DEFAULT_DIM, k=DEFAULT_K, idf=None):
    """Текст → разреженный вектор [(idx, вес)], L2-нормированный, топ-K.
    idf: {idx: нормированная редкость 0..1} — обесценивает частое."""
    bag = {}
    for tok, w in vec_tokens(text):
        idx = int.from_bytes(_md5(tok).digest()[:4], "little") % dim
        bag[idx] = bag.get(idx, 0.0) + w
    if not bag:
        return []
    if idf:
        bag = {i: (v * idf.get(i, 1.0)) for i, v in bag.items()}
        bag = {i: v for i, v in bag.items() if v > 0}
        if not bag:
            return []
    norm = math.sqrt(sum(v * v for v in bag.values())) or 1.0
    top = sorted(bag.items(), key=lambda x: -x[1])[:k]
    return [(i, v / norm) for i, v in top]


def docfreq(vecs, dim):
    """Частота встречаемости компонент: {idx: count}. На входе список векторов [(idx, w)]."""
    df = {}
    for vec in vecs:
        for i, w in vec:
            df[i] = df.get(i, 0) + 1
    return df


def idf_from(df, n_docs):
    """Нормированный IDF: 0..1 (1 — редчайший)."""
    return {i: (math.log(1.0 + n_docs / c) / math.log(1.0 + n_docs)) for i, c in df.items()}


def pack_vec(vec):
    """[(idx, w)] → base64(zlib(bytes)). idx — 3 байта, вес квантован в 1 байт."""
    raw = b"".join(struct.pack("<IB", i & 0xFFFFFF, max(0, min(255, int(w * 255)))) for i, w in vec)
    return base64.b64encode(zlib.compress(raw, 9)).decode("ascii")


def unpack_vec(s):
    raw = zlib.decompress(base64.b64decode(s))
    out = []
    for i in range(0, len(raw), 5):
        idx, w = struct.unpack_from("<IB", raw, i)
        out.append((idx, w / 255.0))
    return out


def load_index(path):
    if os.path.exists(path):
        try:
            return json.load(open(path, encoding="utf-8"))
        except Exception:
            pass
    return {"ver": 1, "dim": DEFAULT_DIM, "k": DEFAULT_K, "vecs": {}}


def save_index(path, idx):
    j = json.dumps(idx, ensure_ascii=False)
    tmp = path + ".tmp"
    open(tmp, "w", encoding="utf-8").write(j)
    os.replace(tmp, path)


def build(memory_path, dim=DEFAULT_DIM, k=DEFAULT_K, quiet=False):
    """Инкрементально: векторизует недостающие факты, сохраняет pet_memory_vec.json."""
    t0 = time.time()
    mem = A.load_memory(memory_path)
    vecpath = os.path.join(os.path.dirname(memory_path) or ".", VECFILE)
    index = load_index(vecpath)
    if index.get("dim") != dim or index.get("wrev") != WREV or len(index.get("df", {})) > dim * 2:
        index = {"ver": 1, "dim": dim, "k": k, "wrev": WREV, "vecs": {}}  # сброс: смена алгоритма или битый df
    facts = mem.get("facts", [])
    n = max(1, len(facts))
    dfraw = docfreq([embed(f["text"], dim, 100000) for f in facts], dim)
    idf = idf_from(dfraw, n)
    have, added = index["vecs"], 0
    for f in facts:
        fid = str(f["id"])
        if fid in have:
            continue
        have[fid] = pack_vec(embed(f["text"], dim, k, idf=idf))
        added += 1
    dfmap = {}
    for i, c in dfraw.items():
        dfmap[str(i)] = c
    index["df"] = dfmap
    index["n_docs"] = n
    index["updated"] = time.strftime("%Y-%m-%d %H:%M")
    save_index(vecpath, index)
    if not quiet:
        print("=== ВЕКТОРНЫЙ ИНДЕКС ===")
        print("фактов в памяти: %d | векторов в индексе: %d | новых: %d" % (len(facts), len(have), added))
        print("dim=%d, k=%d | размер индекса: %.1f КиБ | время: %.1f с" % (
            dim, k, os.path.getsize(vecpath) / 1024, time.time() - t0))
        print("файл: %s" % vecpath)
    return index


def valid_ids(memory_path):
    mem = A.load_memory(memory_path)
    return {str(f["id"]): f for f in mem.get("facts", [])}


def search(memory_path, query, top=10, dim=DEFAULT_DIM, k=DEFAULT_K):
    """Семантический поиск. Возвращает [(score, fact)] или None (нет индекса)."""
    vecpath = os.path.join(os.path.dirname(memory_path) or ".", VECFILE)
    if not os.path.exists(vecpath):
        return None, []
    index = load_index(vecpath)
    dim = index.get("dim", dim)
    df = {int(i): c for i, c in index.get("df", {}).items()}
    idf = idf_from(df, max(1, index.get("n_docs", 1)))
    qv = embed(query, dim, k, idf=idf)
    if not qv:
        return [], []
    qmap = dict(qv)
    qnorm = math.sqrt(sum(w * w for w in qmap.values())) or 1.0
    facts = valid_ids(memory_path)
    scores = []
    for fid, packed in index["vecs"].items():
        f = facts.get(fid)
        if not f:
            continue
        v = dict(unpack_vec(packed))
        dot = sum(w * qmap[i] for i, w in v.items() if i in qmap)
        if dot <= 0:
            continue
        na = math.sqrt(sum(w * w for w in v.values())) or 1.0
        scores.append((dot / (na * qnorm), f))
    scores.sort(key=lambda x: -x[0])
    return scores[:top], []


def cmd_build(args):
    build(args.memory, args.dim, args.k)


def cmd_search(args):
    res, _ = search(args.memory, args.query, args.top)
    if res is None:
        print("[!] индекс не построен — сначала: python vecmem.py build --memory %s" % args.memory)
        return
    if not res:
        print("(пусто)")
        return
    print("=== ВЕКТОРНЫЙ ПОИСК: «%s» ===" % args.query)
    for s, f in res:
        print("   %5.1f%%  #%d [%s] %s" % (s * 100, f["id"], f.get("source", ""), A.short(f["text"], 110)))


def cmd_stats(args):
    vecpath = os.path.join(os.path.dirname(args.memory) or ".", VECFILE)
    if not os.path.exists(vecpath):
        print("[!] индекс не построен")
        return
    idx = load_index(vecpath)
    mem = A.load_memory(args.memory)
    print("=== ВЕКТОРНАЯ ПАМЯТЬ ===")
    print("индекс: %s | dim=%d k=%d | векторов: %d | фактов в памяти: %d" % (
        vecpath, idx["dim"], idx["k"], len(idx["vecs"]), len(mem.get("facts", []))))
    print("обновлён: %s | размер: %.1f КиБ" % (idx.get("updated", "—"), os.path.getsize(vecpath) / 1024))


def main():
    ap = argparse.ArgumentParser(description="VECMEM — векторная память Анимы 2.0")
    sub = ap.add_subparsers(dest="cmd")

    p = sub.add_parser("build", help="построить/дополнить индекс")
    p.add_argument("--dim", type=int, default=DEFAULT_DIM)
    p.add_argument("--k", type=int, default=DEFAULT_K)
    p.add_argument("--memory", default="pet_memory.json", help=argparse.SUPPRESS)
    p.set_defaults(func=cmd_build)

    p = sub.add_parser("search", help="поиск по смыслу")
    p.add_argument("query")
    p.add_argument("--top", type=int, default=10)
    p.add_argument("--memory", default="pet_memory.json", help=argparse.SUPPRESS)
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("stats", help="состояние индекса")
    p.add_argument("--memory", default="pet_memory.json", help=argparse.SUPPRESS)
    p.set_defaults(func=cmd_stats)

    args = ap.parse_args()
    if getattr(args, "func", None):
        args.func(args)
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
