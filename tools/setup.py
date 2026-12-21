# -*- coding: utf-8 -*-
"""Установка и проверка RUD PLATFORM одним запуском.

python tools/setup.py           - установка зависимостей мира + проверка всего
python tools/setup.py --check   - только проверка, ничего не ставить
"""
import os, subprocess, sys, shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import rud_platform_core as core


def main():
    check_only = "--check" in sys.argv
    lines = []
    lines.append("RUD PLATFORM: установка/проверка")
    lines.append("Python: " + sys.version.split()[0])

    # 1) общая память
    core.ensure_memory()
    mem = core.memory_info()
    if "error" in mem:
        lines.append("Память: ОШИБКА %s" % mem["error"])
    else:
        lines.append("Память: core/pet_memory.json (%s фактов, %s КиБ)" %
                     (mem["facts"], mem["size_kb"]))

    # 2) .env для мира
    env_path = os.path.join(core.WORLD_DIR, ".env")
    example = os.path.join(core.WORLD_DIR, ".env.example")
    if not os.path.exists(env_path):
        try:
            shutil.copyfile(example, env_path)
            lines.append(".env: создан из .env.example - заполните ключи при желании")
        except OSError as e:
            lines.append(".env: не удалось создать (%s)" % e)
    else:
        lines.append(".env: на месте")

    # 3) зависимости мира
    req = os.path.join(core.WORLD_DIR, "requirements.txt")
    if check_only:
        missing = core.check_imports()
        if missing:
            lines.append("Зависимости мира: не хватает %s (запустите без --check, "
                         "чтобы установить автоматически)" % ", ".join(missing))
        else:
            lines.append("Зависимости мира: на месте")
    else:
        r = subprocess.run([sys.executable, "-m", "pip", "install", "-r", req,
                            "--quiet"], cwd=ROOT, capture_output=True,
                           encoding="utf-8", errors="ignore", timeout=600)
        missing = core.check_imports()
        if missing:
            lines.append("Зависимости мира: всё ещё не хватает %s; pip: %s" %
                         (", ".join(missing), (r.stderr or r.stdout or "")[-200:]))
        else:
            lines.append("Зависимости мира: установлены и проверены")

    # 4) Ollama
    ok, n, err = core.ollama_ok(core.load_config().get("ollama_url", ""))
    lines.append("Ollama: %s" % ("работает, моделей %s" % n if ok else "не доступна (%s) - это не блокирует мок-режим" % err))

    # 5) ключи (опционально)
    if core.tg_token_present():
        lines.append("Telegram: токен найден - ТГ-мост готов к запуску")
    else:
        lines.append("Telegram: токена нет (опционально; как получить - УПРАВЛЕНИЕ.md)")
    if core.yandex_keys_present():
        lines.append("YandexART: ключи найдены - иллюстрации готовы")
    else:
        lines.append("YandexART: ключей нет (опционально; иллюстрации будут честно объяснять, чего не хватает)")

    # 6) модули
    for key in ("anima", "world", "tg", "worlds", "godot", "brain", "chat"):
        built = core.module_cmd(key, core.load_config())
        if not built:
            lines.append("%s: нет команды" % key)
            continue
        _, cwd, _, _, checkfile = built
        lines.append("%-7s: %s" % (key, "OK" if os.path.exists(os.path.join(cwd, checkfile)) else "ФАЙЛ НЕ НАЙДЕН"))

    print("\n".join(lines))
    if not check_only:
        print("Готово. Запуск: start.bat")


if __name__ == "__main__":
    main()
