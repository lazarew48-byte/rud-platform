# -*- coding: utf-8 -*-
"""Распознавание речи RUD PLATFORM: локальный Vosk (микрофон или wav-файл).

При первом запуске скачивает модель vosk-model-small-ru-0.22 (~45 МБ) в
core/vosk_model/ — интернет нужен один раз, дальше всё офлайн.
Библиотеки: pip install vosk sounddevice (sounddevice — только для микрофона).

CLI:
  python tools/stt.py check                    # статус: библиотеки и модель
  python tools/stt.py listen [--secs 6]        # с микрофона
  python tools/stt.py wav ФАЙЛ.wav             # из файла (проверка/тест)

При успехе печатает строку, начинающуюся с RECOGNIZED: (её читает пульт);
при неудаче — что нужно доустановить.
"""

import argparse, json, os, subprocess, sys, time, urllib.request, wave, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE = os.path.join(ROOT, "core")
if not os.path.isdir(CORE):
    CORE = os.path.dirname(os.path.abspath(__file__))
MODEL_URL = "https://alphacephei.com/vosk/models/vosk-model-small-ru-0.22.zip"
MODEL_DIR = os.path.join(CORE, "vosk_model")
ZIP_PATH = os.path.join(CORE, "vosk_model.zip")


def libs():
    st = {}
    for name in ("vosk", "sounddevice"):
        try:
            __import__(name)
            st[name] = True
        except Exception:
            st[name] = False
    return st


def model_ok(path=MODEL_DIR):
    """Признак распакованной модели: папка conf или am внутри."""
    return os.path.isdir(os.path.join(path, "conf")) or os.path.isdir(os.path.join(path, "am"))


def ensure_model(path=MODEL_DIR, verbose=True):
    if model_ok(path):
        return path
    if verbose:
        print("[*] скачиваю модель vosk (~45 МБ), это один раз...")
    os.makedirs(CORE, exist_ok=True)
    try:
        urllib.request.urlretrieve(MODEL_URL, ZIP_PATH)
        with zipfile.ZipFile(ZIP_PATH) as z:
            names = z.namelist()
            inner = names[0].split("/")[0] if names else ""
            z.extractall(CORE)
        if inner and inner != os.path.basename(path):
            os.replace(os.path.join(CORE, inner), path)
        try:
            os.remove(ZIP_PATH)
        except OSError:
            pass
        if verbose:
            print("[+] модель распакована: %s" % path)
    except Exception as e:
        print("[!] модель не скачалась: %s" % e)
        print("    скачай вручную с https://alphacephei.com/vosk/models и распакуй в %s" % path)
        return None
    return path


def record_text(secs=6, model=MODEL_DIR, verbose=True):
    """Микрофон → текст. Пустая строка, если речь не распознана."""
    st = libs()
    if not st["vosk"] or not st["sounddevice"]:
        print("[!] для распознавания с микрофона нужны: pip install vosk sounddevice")
        return ""
    path = ensure_model(model, verbose=verbose)
    if not path:
        return ""
    import queue
    import sounddevice as sd
    from vosk import KaldiRecognizer, Model
    q = queue.Queue()

    def cb(indata, frames, time_info, status):
        q.put(bytes(indata))

    text = ""
    try:
        with sd.RawInputStream(samplerate=16000, blocksize=8000, dtype="int16",
                               channels=1, callback=cb):
            rec = KaldiRecognizer(Model(path), 16000)
            if verbose:
                print("[*] слушаю %d секунд — говори..." % secs)
            t0 = time.time()
            while time.time() - t0 < secs:
                try:
                    data = q.get(timeout=1)
                except queue.Empty:
                    continue
                if rec.AcceptWaveform(data):
                    part = json.loads(rec.Result()).get("text", "")
                    if part:
                        text = part
            final = json.loads(rec.FinalResult()).get("text", "")
            if final:
                text = final
    except Exception as e:
        print("[!] ошибка микрофона: %s" % e)
        return ""
    text = text.strip()
    print("RECOGNIZED: %s" % text if text else "(речь не распознана)")
    return text


def wav_text(path, model=MODEL_DIR):
    """Распознавание из wav-файла (16 кГц, моно) — проверка без микрофона."""
    if not libs()["vosk"]:
        print("[!] для распознавания нужно: pip install vosk")
        return ""
    if not os.path.exists(path):
        print("[!] файл не найден: %s" % path)
        return ""
    mpath = ensure_model(model, verbose=True)
    if not mpath:
        return ""
    from vosk import KaldiRecognizer, Model
    rec = KaldiRecognizer(Model(mpath), 16000)
    text = ""
    with wave.open(path, "rb") as wf:
        if wf.getframerate() != 16000 or wf.getnchannels() != 1:
            print("[!] нужен wav 16 кГц моно (в файле: %d Гц, %d кан.)" % (
                wf.getframerate(), wf.getnchannels()))
            return ""
        while True:
            data = wf.readframes(4000)
            if not data:
                break
            if rec.AcceptWaveform(data):
                part = json.loads(rec.Result()).get("text", "")
                if part:
                    text = part
    final = json.loads(rec.FinalResult()).get("text", "")
    if final:
        text = final
    print("RECOGNIZED: %s" % text if text else "(речь не распознана)")
    return text


def cmd_check():
    st = libs()
    print("=== РАСПОЗНАВАНИЕ РЕЧИ: СТАТУС ===")
    print("vosk: %s | sounddevice: %s" % (
        "есть" if st["vosk"] else "нет (pip install vosk)",
        "есть" if st["sounddevice"] else "нет (pip install sounddevice, только для микрофона)"))
    print("модель: %s" % ("на месте (%s)" % MODEL_DIR if model_ok() else
                          "нет (скачается автоматически при первом запуске, ~45 МБ)"))
    return 0


def main():
    ap = argparse.ArgumentParser(description="Распознавание речи RUD PLATFORM")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("check")
    p = sub.add_parser("listen", help="запись с микрофона")
    p.add_argument("--secs", type=int, default=6)
    p.add_argument("--model", default=MODEL_DIR)
    p = sub.add_parser("wav", help="распознавание из файла")
    p.add_argument("file")
    p.add_argument("--model", default=MODEL_DIR)
    args = ap.parse_args()
    if args.cmd == "check":
        sys.exit(cmd_check())
    elif args.cmd == "listen":
        record_text(args.secs, args.model)
        sys.exit(0)
    elif args.cmd == "wav":
        wav_text(args.file, args.model)
        sys.exit(0)
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
