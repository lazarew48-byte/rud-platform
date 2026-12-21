# -*- coding: utf-8 -*-
"""Офлайн-озвучка текста для RUD PLATFORM.

Порядок попыток: pyttsx3 (если установлен) -> Windows SAPI через PowerShell
(есть в системе по умолчанию, зависит от наличия русского голосового пакета).
Возвращает строку-отчёт; не бросает исключений.
"""
import argparse, os, subprocess


def pyttsx3_speak(text):
    try:
        import pyttsx3
    except ImportError:
        return None
    try:
        engine = pyttsx3.init()
        engine.say(text)
        engine.runAndWait()
        return "озвучено через pyttsx3"
    except Exception:
        return None


def sapi_windows(text):
    if os.name != "nt":
        return None
    script = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$s.Rate = 0; "
        "$in = [Console]::In.ReadToEnd(); "
        "$s.Speak($in)"
    )
    try:
        p = subprocess.run(
            ["powershell", "-NoProfile", "-Command", script],
            input=text, capture_output=True, timeout=120,
            encoding="utf-8", errors="ignore",
        )
        return "озвучено через Windows SAPI" if p.returncode == 0 else None
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser(description="Офлайн-озвучка текста")
    ap.add_argument("--say", required=True)
    args = ap.parse_args()
    for fn in (pyttsx3_speak, sapi_windows):
        result = fn(args.say)
        if result:
            print(result)
            return
    print("озвучка недоступна: установите pip install pyttsx3 "
          "или русский голосовой пакет Windows")


if __name__ == "__main__":
    main()
