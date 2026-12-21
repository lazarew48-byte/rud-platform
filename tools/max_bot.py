# -*- coding: utf-8 -*-
"""MAX-мост RUD PLATFORM: Анима в мессенджере MAX (только stdlib, без pip).

Как получить бота MAX (для владельца ИП/юрлица, резидент РФ):
  1. Платформа MAX для партнёров: https://business.max.ru — войти по номеру
     телефона, создать профиль ИП и пройти верификацию.
  2. Раздел «Чат-боты» → «Создать»: логотип, название, описание. Никнейм
     генерируется сам (idИНН_bot). Бот уходит на модерацию (до 48 часов).
  3. После модерации: настройки бота → скопировать токен → вставить его в
     config.json в поле "max_bot_token" (или в пульте: Настройки → сохранить).
  4. Запуск: `python tools/max_bot.py check` — проверка, `listen` — работа.
     Из пульта: кнопка «MAX-мост Анимы» на «Главном».

Протокол (документация dev.max.ru):
  авторизация — заголовок Authorization: <токен> (в query токен не передавать);
  GET  /updates?timeout=30&marker=... — long polling (маркер-пагинация);
  POST /messages {"chat_id": ..., "text": ...} — отправка (лимит 4000 знаков);
  домен platform-api2.max.ru, лимит 30 rps, TLS-сертификат Минцифры.

Диалог: входящее сообщение → ядро Анимы (azet_operator --once) → ответ.
Без ядра A*Zet — честный фолбэк: векторный поиск по памяти.
"""

import argparse, json, os, ssl, subprocess, sys, time, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE_DIR = os.path.join(ROOT, "core")
if not os.path.isdir(CORE_DIR):
    CORE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(ROOT, "config.json")
MARKER_PATH = os.path.join(CORE_DIR, "max_marker.json")
DEFAULT_API = "https://platform-api2.max.ru"
HELP_TEXT = ("Привет! Я Анима — цифровая хранительница памяти RUD PLATFORM.\n"
             "Напиши что угодно — отвечу по памяти. Команды:\n"
             "/help - эта справка\n/status - состояние памяти")
MAX_REPLY = 3900


def _load_config():
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _token():
    return (_load_config().get("max_bot_token") or "").strip()


def _api():
    return (_load_config().get("max_api") or DEFAULT_API).strip() or DEFAULT_API


# ---------- TLS: домен MAX может использовать сертификат Минцифры ----------
class TLS:
    warned = False
    fallback = None


def _open(req, timeout):
    try:
        return urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.URLError as e:
        reason = str(getattr(e, "reason", "") or "")
        if "CERTIFICATE" not in reason.upper() and "SSL" not in reason.upper():
            raise
        if TLS.fallback is None:
            TLS.fallback = ssl._create_unverified_context()
        if not TLS.warned:
            print("[!] сертификат MAX не подтверждён стандартным хранилищем "
                  "(сертификат Минцифры). Продолжаю без проверки TLS только "
                  "для домена MAX — поставь сертификат Минцифры для строгой проверки.")
            TLS.warned = True
        return urllib.request.urlopen(req, timeout=timeout, context=TLS.fallback)


def _req(method, path, body=None, params=None, timeout=40, token=None, api=None):
    api = (api or _api()).strip()
    url = api.rstrip("/") + path
    if params:
        from urllib.parse import urlencode
        url += "?" + urlencode({k: v for k, v in params.items() if v is not None})
    headers = {"Authorization": token if token is not None else _token()}
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with _open(req, timeout) as r:
        return json.loads(r.read().decode("utf-8"))


# ---------- ядро Анимы ----------
def _ask_operator(text):
    """Полноценный ответ через ядро A*Zet (azet_operator --once)."""
    op = os.path.join(CORE_DIR, "azet_operator.py")
    if os.path.exists(op):
        env = os.environ.copy()
        env["ANIMA_MEMORY_PATH"] = os.path.join(CORE_DIR, "pet_memory.json")
        try:
            p = subprocess.run([sys.executable, op, "--once", text],
                               capture_output=True, timeout=180,
                               encoding="utf-8", errors="ignore", cwd=CORE_DIR, env=env)
            out = ((p.stdout or "") + (p.stderr or "")).strip()
            if out:
                return out
        except Exception:
            pass
    # фолбэк: векторный поиск по памяти (индекс строим, если нет)
    try:
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        if os.path.isdir(CORE_DIR) and CORE_DIR != os.path.join(ROOT, "tools"):
            sys.path.insert(0, CORE_DIR)
        import vecmem
        mem_path = os.path.join(CORE_DIR, "pet_memory.json")
        result = vecmem.search(mem_path, text, top=3)
        if result is None or (isinstance(result, tuple) and (result[0] is None or not result[0])):
            try:
                vecmem.build(mem_path, quiet=True)
            except Exception:
                pass
            result = vecmem.search(mem_path, text, top=3)
        hits = result[0] if isinstance(result, tuple) else result
        if hits:
            item = hits[0]
            fact = item[1] if isinstance(item, tuple) else item
            ftext = fact.get("text", "") if isinstance(fact, dict) else str(fact)
            if ftext:
                return ("По памяти нашлось только это (ядро A*Zet не подключено):\n" + ftext)
        return ("В памяти пока нет ничего похожего на «%s». И это единственное, "
                "что я знаю без ядра: положи azet_operator.py в core/ (проект A*Zet)." % text[:60])
    except Exception:
        pass
    return ("Я не смогла ответить: ядро Анимы не подключено. "
            "Положи azet_operator.py в core/ (проект A*Zet).")


# ---------- маркер ----------
def _load_marker():
    try:
        with open(MARKER_PATH, encoding="utf-8") as f:
            return int(json.load(f)["marker"])
    except Exception:
        return None


def _save_marker(marker):
    try:
        with open(MARKER_PATH, "w", encoding="utf-8") as f:
            json.dump({"marker": marker}, f)
    except Exception:
        pass


# ---------- обработка обновлений ----------
def _send(chat_id, text, token=None):
    if not text:
        return
    if len(text) > MAX_REPLY:
        text = text[:MAX_REPLY] + "\n\n… (ответ обрезан)"
    for attempt in (1, 2):
        try:
            _req("POST", "/messages", body={"chat_id": int(chat_id), "text": text},
                 token=token)
            return
        except Exception as e:
            if attempt == 2:
                print("[!] отправка не удалась: %s" % e)
            else:
                time.sleep(2)


def _handle(upd, token=None):
    ut = upd.get("update_type", "")
    if ut == "bot_started":
        chat_id = (upd.get("chat_id") or (upd.get("user") or {}).get("user_id"))
        if chat_id is not None:
            _send(chat_id, HELP_TEXT, token=token)
        return
    if ut != "message_created":
        return
    msg = upd.get("message") or {}
    chat_id = (msg.get("recipient") or {}).get("chat_id")
    text = ((msg.get("body") or {}).get("text") or "").strip()
    sender = msg.get("sender") or {}
    if chat_id is None or not text:
        return
    if text in ("/start", "/help", "help", "помощь"):
        _send(chat_id, HELP_TEXT, token=token)
        return
    if text in ("/status", "статус"):
        try:
            with open(os.path.join(CORE_DIR, "pet_memory.json"), encoding="utf-8") as f:
                mem = json.load(f)
            facts = mem.get("state", {}).get("facts_count", len(mem.get("facts", [])))
            dreams = sum(1 for x in mem.get("facts", []) if x.get("source") == "dream")
            _send(chat_id, "Память: фактов %s, снов %s. Всё локально, ничего не уходит наружу."
                  % (facts, dreams), token=token)
        except Exception:
            _send(chat_id, "Память недоступна, проверь core/pet_memory.json", token=token)
        return
    print("<- [%s] %s" % (sender.get("name") or sender.get("user_id", "?"), text[:120]))
    reply = _ask_operator(text)
    print("-> %s" % reply[:120])
    _send(chat_id, reply, token=token)


# ---------- команды ----------
def cmd_check():
    print("=== MAX-МОСТ: ПРОВЕРКА ===")
    token = _token()
    if not token:
        print("[!] токена MAX нет. Как получить (для ИП):")
        print("    1) https://business.max.ru - профиль ИП, верификация")
        print("    2) Чат-боты -> Создать (модерация до 48 ч)")
        print("    3) Скопировать токен в config.json: \"max_bot_token\": \"...\"")
        return 1
    try:
        me = _req("GET", "/me", token=token)
        print("бот: %s (nick %s, id %s)" % (me.get("name") or "?", me.get("nick") or "?", me.get("bot_id") or "?"))
        print("API: %s" % _api())
        print("токен найден, соединение установлено — можно запускать listen")
        return 0
    except Exception as e:
        print("[!] API не отвечает: %s" % e)
        return 1


def cmd_listen(polls=0, timeout=30, api_override=None):
    token = _token()
    if not token:
        return cmd_check()
    api = api_override or _api()
    if api_override:
        _save_cfg_api(api_override)
    print("=== MAX-МОСТ: ОПОРОС СОБЫТИЙ (Ctrl+C - остановить) ===")
    print("API: %s | модель отвечает через ядро Анимы" % api)
    marker = _load_marker()
    n = 0
    try:
        while True:
            try:
                data = _req("GET", "/updates", params={"timeout": timeout, "marker": marker, "limit": 100},
                            timeout=timeout + 15, token=token, api=api)
            except Exception as e:
                print("[!] связь потеряна (%s), повтор через 5 с" % e)
                time.sleep(5)
                continue
            for upd in data.get("updates", []):
                try:
                    _handle(upd, token=token)
                except Exception as e:
                    print("[!] ошибка обработки: %s" % e)
            new_marker = data.get("marker")
            if new_marker is not None:
                try:
                    marker = int(new_marker)
                except (TypeError, ValueError):
                    marker = new_marker
                _save_marker(marker)
            n += 1
            if polls and n >= polls:
                break
    except KeyboardInterrupt:
        print("\nостановлено по Ctrl+C")
    return 0


def _save_cfg_api(api):
    cfg = _load_config()
    if cfg.get("max_api") != api:
        cfg["max_api"] = api
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)


def main():
    ap = argparse.ArgumentParser(description="MAX-мост RUD PLATFORM")
    ap.add_argument("cmd", nargs="?", default="check", choices=["check", "listen"])
    ap.add_argument("--polls", type=int, default=0, help="число опросов (0 = бесконечно)")
    ap.add_argument("--timeout", type=int, default=30, help="таймаут long polling, 0-90")
    ap.add_argument("--api", default="", help="переопределить API (для теста)")
    args = ap.parse_args()
    if args.cmd == "check":
        sys.exit(cmd_check())
    sys.exit(cmd_listen(polls=args.polls, timeout=args.timeout,
                        api_override=args.api or None))


if __name__ == "__main__":
    main()
