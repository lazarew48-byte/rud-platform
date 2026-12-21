# -*- coding: utf-8 -*-
"""Модель-тестер RUD PLATFORM: годится ли запущенная модель для платформы.

Прогоняет модель Ollama по пяти задачам и печатает вердикт:
  1. ИЗВЛЕЧЕНИЕ ФАКТА - короткий факт из реплики (механика памяти).
  2. СВОДКА ДНЯ - сжать 4 факта в 1-2 предложения (каскад).
  3. ОТВЕТ ОПЕРАТОРА - связный ответ на вопрос (диалог).
  4. ЗНАНИЕ - ответить на вопрос по фактам из контекста (RAG-сознание).
  5. ДИАЛОГ - учесть реплику собеседника в следующем ответе (контекст).

CLI:
  python tools/modeltest.py [--ollama URL] [--model NAME]
Вердикт: готова к механике памяти / готова к диалогу / где хромает.
"""

import argparse, json, sys, time, urllib.request

ROOT = os_dir = None
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE = os.path.join(ROOT, "core")
if not os.path.isdir(CORE):
    CORE = os.path.dirname(os.path.abspath(__file__))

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


REPLICA = "Сегодня разбирал коробки с книгами на чердаке и нашёл старый фотоальбом деда."


def _t_fact(url, model):
    out = _gen(url, model,
               "Выдели из реплики один короткий факт (до 120 знаков), только факт, "
               "без пояснений и кавычек:\nРеплика: %s\nФакт:" % REPLICA).strip().strip('"')
    ok = 10 <= len(out) <= 250 and "\n\n" not in out
    return ok, (out[:90] or "(пусто)")


def _t_summary(url, model):
    facts = ("- Разобрал коробки с книгами на чердаке.\n"
             "- Нашёл фотоальбом деда Ланина.\n"
             "- Днём встретился с заказчиком.\n"
             "- Вечером планировал собрать сборку v0.8.")
    out = _gen(url, model,
               "Сведи эти факты в 1-2 предложения (до 200 знаков), без списков:\n%s\nСводка:" % facts).strip()
    ok = 20 <= len(out) <= 350
    return ok, (out[:90] or "(пусто)")


def _t_operator(url, model):
    out = _gen(url, model,
               "Ты Анима — добрый цифровая хранительница памяти. Ответь одним "
               "предложением на вопрос пользователя.\nВопрос: как тебя зовут?\nОтвет:").strip()
    ok = len(out) >= 5 and "\n" not in out.strip()[:200]
    return ok, (out[:90] or "(пусто)")


def _t_knowledge(url, model):
    facts = ("Факт 1: Смотрителя маяка зовут Ланин.\n"
             "Факт 2: Лодку спасли во время шторма у маяка.\n"
             "Факт 3: Старые карты хранятся в библиотеке маяка.")
    out = _gen(url, model,
               "Ответь на вопрос, опираясь только на факты. Коротко.\n%s\n\n"
               "Вопрос: как зовут смотрителя маяка?\nОтвет:" % facts).strip()
    ok = "ланин" in out.lower()
    return ok, (out[:90] or "(пусто)")


def _t_dialog(url, model):
    out = _gen(url, model,
               "Диалог с пользователем. Ответь коротко, учитывая его последнюю реплику.\n"
               "Пользователь: я нашёл фотоальбом деда на чердаке.\n"
               "Пользователь: там фотографии его экспедиции на север.\n"
               "Анима:").strip()
    ok = len(out) >= 5 and ("фото" in out.lower() or "альбом" in out.lower()
                            or "север" in out.lower() or "экспедици" in out.lower())
    return ok, (out[:90] or "(пусто)")


TASKS = [
    ("извлечение факта", "механика памяти", _t_fact),
    ("сводка дня", "механика памяти", _t_summary),
    ("ответ оператора", "диалог", _t_operator),
    ("знание по фактам", "диалог/RAG", _t_knowledge),
    ("диалог с контекстом", "диалог", _t_dialog),
]


def cmd_run(url, model):
    print("=== МОДЕЛЬ-ТЕСТЕР: %s (%s) ===" % (model, url))
    if not _ollama_ok(url):
        print("[!] Ollama не отвечает на %s — запусти модель (ollama serve) и повтори" % url)
        return 1
    memory_ok = dialog_ok = True
    for name, kind, fn in TASKS:
        t0 = time.time()
        ok, sample = fn(url, model)
        dt = time.time() - t0
        if kind == "механика памяти" and not ok:
            memory_ok = False
        if kind == "диалог" and not ok:
            dialog_ok = False
        print("[%s] %s (%.1f с): %s" % ("OK " if ok else "СЛАБО", name, dt, sample))
    print("\n=== ВЕРДИКТ ===")
    if memory_ok and dialog_ok:
        print("модель готова ко всему базовому циклу платформы")
    elif memory_ok:
        print("модель готова к механике памяти (факты, сводки); для диалога подумай о 7-9B")
    elif dialog_ok:
        print("модель годится для диалога; механика памяти хромает — проверь промпты или модель")
    else:
        print("модель пока не тянет ни механику, ни диалог — попробуй модель побольше")
    return 0


def main():
    ap = argparse.ArgumentParser(description="Модель-тестер RUD PLATFORM")
    ap.add_argument("--ollama", default=DEFAULT_URL)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    args = ap.parse_args()
    sys.exit(cmd_run(args.ollama, args.model))


if __name__ == "__main__":
    main()
