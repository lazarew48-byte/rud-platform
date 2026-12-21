# -*- coding: utf-8 -*-
"""Голосовой диалог RUD PLATFORM: микрофон → оператор Анимы → ответ голосом.

Один цикл по умолчанию: послушал (6 сек) → передал фразу оператору → ответ
напечатан и озвучен. Непрерывный режим: --loop (выход — Ctrl+C или фраза
«выход»/«стоп»).

Требования: pip install vosk sounddevice; модель vosk (~45 МБ) скачивается
автоматически при первом запуске (см. python tools/stt.py check).

CLI:
  python tools/dialog.py [--secs 6] [--loop]
"""

import argparse, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE = os.path.join(ROOT, "core")
if not os.path.isdir(CORE):
    CORE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stt

EXIT_WORDS = ("выход", "стоп", "хватит", "quit", "exit", "stop")


def speak(text):
    try:
        p = subprocess.run(
            [sys.executable, os.path.join(ROOT, "tools", "voice.py"), "--say", text],
            capture_output=True, timeout=180, encoding="utf-8", errors="ignore")
        return ((p.stdout or "") + (p.stderr or "")).strip()
    except Exception:
        return ""


def run_operator(phrase):
    try:
        p = subprocess.run(
            [sys.executable, "azet_operator.py", "--once", phrase],
            cwd=CORE, capture_output=True, timeout=180,
            encoding="utf-8", errors="ignore")
        return ((p.stdout or "") + (p.stderr or "")).strip() or "(пустой ответ)"
    except subprocess.TimeoutExpired:
        return "(оператор думает дольше 3 минут — остановлено)"
    except Exception as e:
        return "(ошибка оператора: %s)" % e


def cycle(secs=6, speak_on=True):
    print("[*] слушаю %d секунд — говори (закончить: «выход»)." % secs)
    text = stt.record_text(secs, verbose=False)
    if not text:
        print("(ничего не услышал — повтори)")
        return False
    print("ты: %s" % text)
    if text.strip().lower() in EXIT_WORDS:
        print("диалог завершён.")
        return True
    reply = run_operator(text)
    print("анима: %s" % reply)
    if speak_on:
        r = speak(reply)
        if r and "недоступна" not in r:
            print("[%s]" % r)
        else:
            print("[озвучка недоступна — ответ в тексте выше]")
    return False


def main():
    ap = argparse.ArgumentParser(description="Голосовой диалог RUD PLATFORM")
    ap.add_argument("--secs", type=int, default=6)
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--no-speak", action="store_true")
    args = ap.parse_args()
    st = stt.libs()
    if not st["vosk"] or not st["sounddevice"]:
        print("[!] голосовому диалогу нужны: pip install vosk sounddevice")
        print("    модель vosk (~45 МБ) скачается автоматически при первом запуске.")
        print("    проверить готовность: python tools/stt.py check")
        return
    if args.loop:
        while True:
            try:
                if cycle(args.secs, speak_on=not args.no_speak):
                    break
            except KeyboardInterrupt:
                print("\nдиалог завершён.")
                break
    else:
        cycle(args.secs, speak_on=not args.no_speak)


if __name__ == "__main__":
    main()
