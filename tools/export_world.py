# -*- coding: utf-8 -*-
"""Экспорт мира PlayTheBook одним JSON-файлом.

python tools/export_world.py ИМЯ_МИРА [--worlds путь] [--out файл]
Собирает world.json, факты, хронику и состояние NPC в один переносимый файл.
Импорт аналогично: распаковать файл в папку мира.
"""
import argparse, json, os, time

FILES = ("world.json", "facts.json", "chronicle.json", "npcs_state.json", "README.md")


def main():
    ap = argparse.ArgumentParser(description="Экспорт мира PlayTheBook одним файлом")
    ap.add_argument("world", help="имя папки мира или путь к ней")
    ap.add_argument("--worlds", default="worlds")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    path = args.world if os.path.isdir(args.world) else os.path.join(args.worlds, args.world)
    if not os.path.isdir(path):
        print("ОТКАЗ: папка мира не найдена: %s" % path)
        return 1
    name = os.path.basename(os.path.normpath(path))
    bundle = {
        "format": "playthebook_world",
        "version": 1,
        "exported": time.strftime("%Y-%m-%d %H:%M"),
        "name": name,
        "files": {},
    }
    for fn in FILES:
        p = os.path.join(path, fn)
        if os.path.exists(p):
            try:
                with open(p, encoding="utf-8") as f:
                    bundle["files"][fn] = f.read()
            except Exception:
                bundle["files"][fn] = ""
    if "world.json" not in bundle["files"]:
        print("ОТКАЗ: в мире нет world.json - это не мир PlayTheBook")
        return 1
    out = args.out or os.path.join(args.worlds, name + "_export.json")
    try:
        with open(out, "w", encoding="utf-8") as f:
            json.dump(bundle, f, ensure_ascii=False, indent=1)
    except OSError as e:
        print("ОТКАЗ: не записать файл (%s)" % e)
        return 1
    print("OK: %s (%.1f КиБ, файлов в пакете: %d)" % (out, os.path.getsize(out) / 1024.0, len(bundle["files"])))
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
