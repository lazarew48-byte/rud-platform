# -*- coding: utf-8 -*-
"""RUD PLATFORM - ядро: общая память, статусы, команды запуска модулей.

Модули без tkinter - тестируется headless. GUI в rud_platform_gui.py.
"""
import json, os, shutil, subprocess, sys, urllib.request, webbrowser

ROOT = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(ROOT, "config.json")
CORE_DIR = os.path.join(ROOT, "core")
WORLD_DIR = os.path.join(ROOT, "world", "dom_bukv")
WORLDS_DIR = os.path.join(ROOT, "world", "playthebook")
GODOT_DIR = os.path.join(ROOT, "godot")
BRAIN_DIR = os.path.join(ROOT, "brain")
CHAT_DIR = os.path.join(ROOT, "chat")
MEMORY = os.path.join(CORE_DIR, "pet_memory.json")
ILLUS_DIR = os.path.join(CORE_DIR, "illustrations")

DEFAULT_CONFIG = {
    "world_port": 8000,
    "chat_port": 8080,
    "ollama_url": "http://127.0.0.1:11434",
    "ollama_model": "qwen2.5:3b",
    "open_browser": True,
}

# (метка, каталог, файл-точка-входа)
MODULES = {
    "anima": ("Пульт Анимы (pet_gui)", CORE_DIR, "pet_gui.py"),
    "world": ("Дом Букв - сервер мира", WORLD_DIR, "main.py"),
    "worlds": ("PlayTheBook - генератор миров", WORLDS_DIR, "playthebook/gui.py"),
    "godot": ("Godot-агент", GODOT_DIR, "run_agent_gui.py"),
    "brain": ("Программа-мозг (консоль)", BRAIN_DIR, "program_brain.py"),
    "chat": ("RudChat - сервер", CHAT_DIR, "rudchat_server3.py"),
    "tg": ("ТГ-мост «Дом Букв»", WORLD_DIR, "dom_bukv_tg_bot.py"),
    "maxbot": ("MAX-мост Анимы", ROOT, "tools/max_bot.py"),
}


def load_config():
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            cfg = json.load(f)
    except Exception:
        cfg = {}
    out = dict(DEFAULT_CONFIG)
    out.update({k: v for k, v in cfg.items() if v is not None})
    return out


def save_config(cfg):
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def ensure_memory():
    """Создаёт общую память из blank-шаблона при первом запуске."""
    if not os.path.exists(MEMORY):
        os.makedirs(CORE_DIR, exist_ok=True)
        blank = os.path.join(CORE_DIR, "pet_memory_blank.json")
        try:
            shutil.copyfile(blank, MEMORY)
        except OSError:
            with open(MEMORY, "w", encoding="utf-8") as f:
                json.dump({"state": {}}, f)


def memory_info():
    """Сводка по общей памяти: факты, сны, XP, режим, размер."""
    ensure_memory()
    try:
        size = os.path.getsize(MEMORY)
        with open(MEMORY, encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        return {"error": str(e)}
    st = data.get("state", {}) if isinstance(data, dict) else {}
    facts = st.get("facts_count")
    if facts is None:
        fl = data.get("facts")
        facts = len(fl) if isinstance(fl, list) else "?"
    dreams = st.get("dreams_count")
    if dreams is None:
        dl = data.get("dreams")
        dreams = len(dl) if isinstance(dl, list) else "?"
    return {
        "facts": facts,
        "dreams": dreams,
        "xp": st.get("xp", "?"),
        "mode": st.get("mode", "?"),
        "size_kb": round(size / 1024.0, 1),
    }


def ollama_ok(url, timeout=2):
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/api/tags", timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
        return (True, len(data.get("models", [])), "")
    except Exception as e:
        return (False, 0, str(e)[:120])


def check_imports():
    """Проверка зависимостей мира (Дом Букв)."""
    missing = []
    for mod in ("fastapi", "uvicorn", "jinja2", "dotenv"):
        try:
            __import__(mod)
        except ImportError:
            missing.append(mod)
    return missing


def env_value(name, path=None):
    """Значение переменной из world/dom_bukv/.env (не экспортируйте наружу)."""
    p = path or os.path.join(WORLD_DIR, ".env")
    try:
        with open(p, encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if line.startswith("#") or "=" not in line:
                    continue
                k, _, v = line.partition("=")
                if k.strip() == name:
                    return v.strip().strip('"').strip("'")
    except OSError:
        return ""
    return ""


def tg_token_present():
    return bool(env_value("TELEGRAM_BOT_TOKEN"))


def max_token_present():
    return bool((load_config().get("max_bot_token") or "").strip())


def yandex_keys_present():
    return bool(env_value("YANDEX_API_KEY")) and bool(env_value("YANDEX_FOLDER_ID"))


def module_cmd(name, cfg):
    """(cmd, cwd, env_extra, console, checkfile) или None.

    checkfile - файл, существование которого доказывает, что модуль на месте.
    """
    py = sys.executable
    if name == "anima":
        return [py, "pet_gui.py"], CORE_DIR, {}, True, "pet_gui.py"
    if name == "world":
        return [py, "main.py"], WORLD_DIR, {"ANIMA_MEMORY_PATH": MEMORY}, True, "main.py"
    if name == "tg":
        return [py, "dom_bukv_tg_bot.py"], WORLD_DIR, {"ANIMA_MEMORY_PATH": MEMORY}, True, "dom_bukv_tg_bot.py"
    if name == "worlds":
        return [py, "-m", "playthebook.gui"], WORLDS_DIR, {}, True, "playthebook/gui.py"
    if name == "godot":
        return [py, "run_agent_gui.py"], GODOT_DIR, {}, True, "run_agent_gui.py"
    if name == "brain":
        return [py, "program_brain.py"], BRAIN_DIR, {}, True, "program_brain.py"
    if name == "chat":
        return [py, "rudchat_server3.py", str(cfg.get("chat_port", 8080))], CHAT_DIR, {}, True, "rudchat_server3.py"
    if name == "doctor":
        return [py, "azet_doctor.py", "pet_memory.json"], CORE_DIR, {}, False, "azet_doctor.py"
    if name == "doctor_fix":
        return [py, "azet_doctor.py", "pet_memory.json", "--fix"], CORE_DIR, {}, False, "azet_doctor.py"
    if name == "operator":
        phrase = cfg.get("_phrase", "").strip()
        if not phrase:
            return None
        return [py, "azet_operator.py", "--once", phrase], CORE_DIR, {}, False, "azet_operator.py"
    if name == "setup":
        args = ["--check"] if cfg.get("_check") else []
        return [py, "tools/setup.py"] + args, ROOT, {}, False, "tools/setup.py"
    if name == "voice":
        text = cfg.get("_say", "").strip()
        if not text:
            return None
        return [py, "tools/voice.py", "--say", text], ROOT, {}, False, "tools/voice.py"
    if name == "draw":
        scene = cfg.get("_scene", "").strip()
        if not scene:
            return None
        return [py, "tools/illustrate.py", scene], ROOT, {"ANIMA_MEMORY_PATH": MEMORY}, False, "tools/illustrate.py"
    if name == "vsearch":
        query = cfg.get("_query", "").strip()
        if not query:
            return None
        return [py, "tools/vsearch.py", query, "--memory", MEMORY, "--top", "6"], ROOT, {}, False, "tools/vsearch.py"
    if name == "vbuild":
        return [py, "tools/vsearch.py", "--build-only", "--memory", MEMORY], ROOT, {}, False, "tools/vsearch.py"
    if name == "export":
        world = cfg.get("_world", "").strip()
        if not world:
            return None
        return [py, "tools/export_world.py", world, "--worlds", os.path.join(WORLDS_DIR, "worlds")], ROOT, {}, False, "tools/export_world.py"
    if name == "ragindex":
        path = cfg.get("_ragpath", "").strip()
        if not path:
            return None
        return [py, "tools/rag.py", "index", path, "--rebuild"], ROOT, {}, False, "tools/rag.py"
    if name == "ragask":
        q = cfg.get("_ragq", "").strip()
        if not q:
            return None
        return [py, "tools/rag.py", "ask", q, "--index", os.path.join(CORE_DIR, "rag_index.json"),
                "--ollama", cfg.get("ollama_url", ""), "--model", cfg.get("ollama_model", "")], ROOT, {}, False, "tools/rag.py"
    if name == "cascade":
        return [py, "tools/cascade.py", "compact", "--keep", str(cfg.get("cascade_keep", 30)),
                "--ollama", cfg.get("ollama_url", ""), "--model", cfg.get("ollama_model", "")], ROOT, {}, False, "tools/cascade.py"
    if name == "recall":
        q = cfg.get("_ragq", "").strip()
        if not q:
            return None
        return [py, "tools/cascade.py", "recall", q, "--top", "6"], ROOT, {}, False, "tools/cascade.py"
    if name == "agentplan":
        desc = cfg.get("_agentdesc", "").strip()
        if not desc:
            return None
        return [py, "tools/agent_tools.py", "plan", desc], ROOT, {}, False, "tools/agent_tools.py"
    if name == "agentlist":
        return [py, "tools/agent_tools.py", "list"], ROOT, {}, False, "tools/agent_tools.py"
    if name == "agentrun":
        tid = cfg.get("_agentid", "").strip()
        if not tid:
            return None
        return [py, "tools/agent_tools.py", "run", tid], ROOT, {}, False, "tools/agent_tools.py"
    if name == "agentyes":
        tid = cfg.get("_agentid", "").strip()
        if not tid:
            return None
        return [py, "tools/agent_tools.py", "run", tid, "--yes"], ROOT, {}, False, "tools/agent_tools.py"
    if name == "stt":
        return [py, "tools/stt.py", "listen", "--secs", str(cfg.get("stt_secs", 6))], ROOT, {}, False, "tools/stt.py"
    if name == "dialog":
        return [py, "tools/dialog.py", "--secs", str(cfg.get("stt_secs", 6))], ROOT, {"ANIMA_MEMORY_PATH": MEMORY}, False, "tools/dialog.py"
    if name == "evals":
        return [py, "tools/evals.py", "run", "--memory", MEMORY, "--top", "3",
                "--ollama", cfg.get("ollama_url", ""), "--model", cfg.get("ollama_model", "")], ROOT, {"ANIMA_MEMORY_PATH": MEMORY}, False, "tools/evals.py"
    if name == "modeltest":
        return [py, "tools/modeltest.py", "--ollama", cfg.get("ollama_url", ""),
                "--model", cfg.get("ollama_model", "")], ROOT, {}, False, "tools/modeltest.py"
    if name == "autofacts":
        src = (cfg.get("_facts_file", "").strip() or cfg.get("_facts_text", "").strip())
        if not src:
            return None
        argv = [py, "tools/autofacts.py"]
        if cfg.get("_facts_file", "").strip():
            argv += ["--file", cfg["_facts_file"].strip()]
        else:
            argv += ["--text", cfg["_facts_text"].strip()]
        argv += ["--max", str(cfg.get("facts_max", 3)),
                 "--ollama", cfg.get("ollama_url", ""), "--model", cfg.get("ollama_model", "")]
        return argv, ROOT, {}, False, "tools/autofacts.py"
    if name == "sleep":
        return [py, "tools/sleep.py", "--keep", str(cfg.get("cascade_keep", 30)),
                "--ollama", cfg.get("ollama_url", ""), "--model", cfg.get("ollama_model", "")], ROOT, {}, False, "tools/sleep.py"
    if name == "maxbot":
        return [py, "tools/max_bot.py", "listen"], ROOT, {}, True, "tools/max_bot.py"
    return None


def launch(name, cfg):
    """Запускает модуль отдельным окном консоли. Возвращает строку отчёта."""
    if name == "tg" and not tg_token_present():
        return "нет TELEGRAM_BOT_TOKEN в world/dom_bukv/.env (как получить - в УПРАВЛЕНИЕ.md, раздел Telegram)"
    if name == "maxbot" and not max_token_present():
        return "нет max_bot_token в config.json - бота создаёт верифицированный ИП на business.max.ru (до 48 ч модерации), потом токен в Настройки пульта"
    built = module_cmd(name, cfg)
    if not built:
        return "нет команды для модуля %s" % name
    cmd, cwd, extra, console, checkfile = built
    if checkfile and not os.path.exists(os.path.join(cwd, checkfile)):
        return "не найден %s в %s" % (checkfile, cwd)
    env = os.environ.copy()
    env.update(extra)
    try:
        if os.name == "nt":
            subprocess.Popen(cmd, cwd=cwd, env=env,
                             creationflags=subprocess.CREATE_NEW_CONSOLE)
        else:
            subprocess.Popen(cmd, cwd=cwd, env=env)
    except Exception as e:
        return "ошибка запуска: %s" % e
    return "запущено: %s" % MODULES.get(name, (name,))[0]


def run_capture(name, cfg, timeout=120):
    """Диагностика/оператор/голос/иллюстрации: запуск с выводом в строку."""
    built = module_cmd(name, cfg)
    if not built:
        return "нет команды для модуля %s" % name
    cmd, cwd, extra, _, _ = built
    env = os.environ.copy()
    env.update(extra)
    try:
        p = subprocess.run(cmd, cwd=cwd, env=env, timeout=timeout,
                           capture_output=True, encoding="utf-8", errors="ignore")
        out = (p.stdout or "") + (p.stderr or "")
        return out.strip() or "(пусто, код %s)" % p.returncode
    except subprocess.TimeoutExpired:
        return "превышено время ожидания (%s c)" % timeout
    except Exception as e:
        return "ошибка: %s" % e


def open_url(name, cfg):
    if name == "world":
        webbrowser.open("http://127.0.0.1:%s" % cfg.get("world_port", 8000))
    elif name == "chat":
        webbrowser.open("http://localhost:%s" % cfg.get("chat_port", 8080))


def open_image(path):
    """Открывает картинку системным просмотрщиком."""
    try:
        if os.name == "nt":
            os.startfile(path)  # noqa
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
        return True
    except Exception:
        return False
