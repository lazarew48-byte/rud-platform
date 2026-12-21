# -*- coding: utf-8 -*-
"""Иллюстрация сцены через YandexART (модуль иллюстратора «Дом Букв»).

python tools/illustrate.py "описание сцены"
Без аргументов спросит сцену в консоли. Кэш: core/illustrations/.
Вывод: путь к PNG или причина отказа.
"""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "world", "dom_bukv"))
if not os.environ.get("ANIMA_MEMORY_PATH"):
    os.environ["ANIMA_MEMORY_PATH"] = os.path.join(ROOT, "core", "pet_memory.json")


def main():
    try:
        import requests  # noqa
    except ImportError:
        print("не хватает requests: pip install requests")
        return 2
    try:
        import dom_bukv_illustrator as ill
    except ImportError as e:
        print("иллюстратор не найден: %s" % e)
        return 2
    scene = " ".join(sys.argv[1:]).strip()
    if not scene:
        try:
            scene = input("Опишите сцену: ").strip()
        except (EOFError, KeyboardInterrupt):
            return 1
    if not scene:
        print("пустая сцена")
        return 1
    path, err = ill.сгенерировать_иллюстрацию(scene)
    if err:
        print("ОТКАЗ: %s" % err)
        if "YANDEX" not in err and ("401" in err or "403" in err or "ключ" in err.lower()):
            pass
        return 1
    print("OK: %s" % path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
