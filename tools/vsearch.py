# -*- coding: utf-8 -*-
"""Семантический поиск по памяти Анимы (vecmem, только stdlib).

python tools/vsearch.py "вопрос" [--top 6] [--memory путь] [--build-only]
Автоматически строит/обновляет индекс, если память новее индекса.
"""
import argparse, json, os, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "core"))

import vecmem


class _A:
    """Шим: vecmem рассчитан на модуль памяти Анимы, даём ему совместимую обёртку."""

    @staticmethod
    def load_memory(path):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    @staticmethod
    def short(text, n):
        t = " ".join(str(text or "").split())
        return t if len(t) <= n else t[: n - 1] + "…"


vecmem.A = _A


def _index_path(memory):
    name = getattr(vecmem, "VECFILE", "pet_memory_vec.json")
    return os.path.join(os.path.dirname(memory) or ".", name)


def ensure_index(memory):
    """Строит индекс, если его нет или память новее индекса."""
    vec = _index_path(memory)
    if not os.path.exists(vec):
        vecmem.build(memory, quiet=True)
        return
    if os.path.getmtime(memory) > os.path.getmtime(vec):
        vecmem.build(memory, quiet=True)


def main():
    ap = argparse.ArgumentParser(description="Векторный поиск по памяти Анимы")
    ap.add_argument("query", nargs="?", default="")
    ap.add_argument("--top", type=int, default=6)
    ap.add_argument("--memory", default=os.path.join(ROOT, "core", "pet_memory.json"))
    ap.add_argument("--build-only", action="store_true")
    args = ap.parse_args()

    if not os.path.exists(args.memory):
        print("память не найдена: %s (запусти пульт - она создастся из blank)" % args.memory)
        return 1

    if args.build_only or not args.query:
        vecmem.build(args.memory)
        return 0

    ensure_index(args.memory)
    res, _ = vecmem.search(args.memory, args.query, args.top)
    if res is None:
        print("[!] индекс не построен - запусти с --build-only")
        return 1
    if not res:
        print("(по запросу ничего не нашлось)")
        return 0
    print("=== ВЕКТОРНЫЙ ПОИСК: «%s» ===" % args.query)
    for s, f in res:
        print("   %5.1f%%  #%s [%s] %s" % (s * 100, f.get("id"), f.get("source", ""), _A.short(f.get("text", ""), 110)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
