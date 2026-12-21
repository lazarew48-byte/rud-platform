#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
⚔ АНИМА 2.0 — ЕДИНЫЙ ЦЕНТР (ХАБ) v2

Одно окно в RPG-визуале. Слева — характеристики Анимы, справа — лампочки слоёв.
Разделы открываются кнопками внизу В ЭТОМ ЖЕ окне: пояснение, параметры,
настройки и результат — ниже. Отчёт — раздел 📊 СВОДКА.

Статусы собираются в фоновом потоке (окно не подлагивает). Правая кнопка мыши
на любом поле — Копировать / Вставить / Выделить всё.

Запуск (все файлы рядом — anima_atlas.py, ono.py, vecmem.py, Anima*.py, pet_memory.json):
  python hub_gui.py

Лампочки:  🟢 работает   🟡 частично/устарело   ⚪ выключено (не критично)   🔴 проблема
Настройки — в разделе ⚙ НАСТР. (hub_config.json). Только stdlib. Лицензия MIT.
"""

import io
import json
import os
import re
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext, filedialog

try:
    import anima_atlas as A
except ImportError:
    sys.exit("[!] рядом должен лежать anima_atlas.py")
try:
    import ono as O
except ImportError:
    sys.exit("[!] рядом должен лежать ono.py")
try:
    import vecmem as V
except ImportError:
    V = None

HERE = os.path.dirname(os.path.abspath(__file__))
CFG_FILE = os.path.join(HERE, "hub_config.json")
REPORT_FILE = os.path.join(HERE, "hub_report.txt")

BG      = "#12151f"
PANEL   = "#1b2030"
PANEL2  = "#232a3d"
GOLD    = "#d4b06a"
GREEN   = "#4cd97a"
YELLOW  = "#f5c542"
RED     = "#e05555"
GRAY    = "#566075"
TXT     = "#d8dde8"
DIM     = "#8a93a8"
ACT     = "#3a3220"
FONT    = ("Courier", 10)
FONTB   = ("Courier", 10, "bold")
FONTH   = ("Courier", 13, "bold")
FONTS   = ("Courier", 9)

LAMP_COLORS = {"green": GREEN, "yellow": YELLOW, "off": GRAY, "red": RED}
LAMP_MARK = {"green": "🟢", "yellow": "🟡", "off": "⚪", "red": "🔴"}
BAR_BG = {"green": "#1f2b1f", "yellow": "#2c2a13", "off": PANEL2, "red": "#2c1414"}

DEFAULT_CFG = {
    "memory": "pet_memory.json",
    "anima_dir": ".",
    "dim": 512, "k": 32,
    "budget": 30000,
    "interval": 15,
    "sources": "sources.txt",
    "tags": "",
    "model": "qwen2.5:3b",
}

LAMPS = [
    ("core",     "ЯДРО",        "Анима читает память, характеристики в норме"),
    ("vector",   "ВЕКТОРА",     "векторный индекс построен и свеж"),
    ("zone",     "ЗОНА",        "карта зоны проекта построена"),
    ("instinct", "ИНСТИНКТЫ",   "8 фактов-инстинктов в памяти"),
    ("ollama",   "OLLAMA",      "локальная модель отвечает (не обязательна)"),
    ("daemon",   "ДЕМОН",       "автономный цикл: собрал→скормил→сон"),
    ("gather",   "СОБИРАТЕЛЬ",  "sources.txt с источниками"),
    ("agents",   "АГЕНТЫ",      "агенты с пакетом знаний"),
    ("backup",   "БЭКАПЫ",      "свежая копия памяти"),
    ("journal",  "ЖУРНАЛЫ",     "ono_links / anima_links / отчёты"),
]

SECTIONS = [
    ("summary",  "СВОДКА"),
    ("dreams",   "СНЫ"),
    ("vector",   "ВЕКТОР"),
    ("zone",     "ЗОНА"),
    ("instinct", "ИНСТ."),
    ("gather",   "ЗНАНИЯ"),
    ("daemon",   "ДЕМОН"),
    ("agents",   "АГЕНТЫ"),
    ("atlas",    "АТЛАС"),
    ("weave",    "ТКАЧ"),
    ("journal",  "ЖУРНАЛ"),
    ("settings", "НАСТР."),
    ("report",   "ОТЧЁТ"),
]

LAMP_TO_SECTION = {
    "core": "summary", "vector": "vector", "zone": "zone", "instinct": "instinct",
    "ollama": "settings", "daemon": "daemon", "gather": "gather",
    "agents": "agents", "backup": "atlas", "journal": "journal",
}

SECTION_INFO = {
    "summary": ("📊 СВОДКА", "Состояние всех слоёв: лампочки, характеристики Анимы, цифры и рекомендации. "
                             "Лампочка кликабельна: 🟢 работает · 🟡 частично · ⚪ выключено · 🔴 проблема."),
    "dreams": ("🌙 СНЫ", "Сны собираются из двух фактов, связанных тегами и мостами. Пустая тема — грезит по своим "
                          "связям. «Чистый путь» снимает сны без ваших мостов (живая память не трогается). "
                          "Сны сохраняются автоматически (xp, мосты, журнал)."),
    "vector": ("🧠 ВЕКТОР", "Векторная память: каждый факт — разреженный вектор (код+текст, IDF, 2/3-граммы) "
                             "в pet_memory_vec.json рядом с памятью. Поиск — по смыслу, а не только по словам. "
                             "Агенты и Оно используют индекс автоматически, если он построен."),
    "zone": ("🗺 ЗОНА", "Зона — папка проекта. Карта индексирует файлы, кормление скармливает их Аниме "
                        "(source = путь файла). «Спросить зону» — ответ только фактами этой папки. "
                        "Папку задаёте полем ниже."),
    "instinct": ("👁 ИНСТИНКТЫ", "8 базовых фактов-инстинктов Оно (поиск, память, сон, границы зоны и т.д.). "
                                  "Вкладываются один раз, с бэкапом памяти."),
    "gather": ("📖 ЗНАНИЯ", "Сборщик: Wikipedia + RSS-ленты из sources.txt по тегам. «Найти» — посмотреть, "
                             "«Найти и скормить» — добавить в память Анимы (дедуп, лимиты). "
                             "sources.txt задаётся в ⚙ НАСТР."),
    "daemon": ("🌐 ДЕМОН", "Автономный цикл без человека: собрал (Wikipedia/RSS по тегам + sources.txt) → "
                            "скормил памяти → если добавилось новое — Анима видит сон. Старт/стоп ниже, "
                            "интервал — в ⚙ НАСТР."),
    "agents": ("🧩 АГЕНТЫ", "Агент = зона + фокус-теги + пакет знаний (полные файлы + выжимки фактов + мосты). "
                             "Управляется мостами: «тега,тегаБ → слово» расширяет его кругозор. "
                             "Ответы — только по пакету."),
    "atlas": ("🗺 АТЛАС", "Карта памяти (пути оптимизации), список мёртвых фактов, карта архива и кормление "
                           "архива родным форматом Анимы (лимиты: 30 файлов, дедуп, бэкап)."),
    "weave": ("🕸 ТКАЧ", "Вы выбираете, какие факты соединить мостом — так у Анимы образуются смысловые связи. "
                          "Режим «смысловые теги» ищет пары с общими редкими тегами, «чистый рандом» даёт любые. "
                          "Каждый мост — с бэкапом памяти."),
    "journal": ("📜 ЖУРНАЛЫ", "ono_links (сбор), anima_links (мосты), atlas_report (карта), dream_journal (сны), "
                               "ono_zone (зона). Показ последних 8 КиБ файла."),
    "settings": ("⚙ НАСТР.", "Все параметры проекта. Путь памяти — pet_memory.json рядом с файлами; папка Анимы — "
                              "где лежит Anima*.py; dim/k — векторный индекс; бюджет агента — максимальный размер "
                              "пакета знаний; интервал — период цикла демона; модель — Ollama (env ANIMA_MODEL)."),
    "report": ("📊 ОТЧЁТ", "Полный отчёт: лампочки всех слоёв, состояние Анимы, рекомендации. "
                            "Сохраняется в hub_report.txt рядом."),
}


# ---------- кэши, чтобы окно не подлагивало ----------
_MEM_CACHE = {"path": None, "mtime": None, "mem": None}


def load_mem_cached(mp):
    try:
        m = os.path.getmtime(mp)
    except OSError:
        return None
    if _MEM_CACHE["path"] == mp and _MEM_CACHE["mtime"] == m:
        return _MEM_CACHE["mem"]
    try:
        mem = A.load_memory(mp)
    except Exception:
        return None
    _MEM_CACHE.update(path=mp, mtime=m, mem=mem)
    return mem


_OLLAMA = {"t": 0.0, "ok": False}
_OLLAMA_LOCK = threading.Lock()


def ollama_cached(force=False):
    with _OLLAMA_LOCK:
        if force or time.time() - _OLLAMA["t"] > 30:
            try:
                _OLLAMA["ok"] = O.ollama_alive()
            except Exception:
                _OLLAMA["ok"] = False
            _OLLAMA["t"] = time.time()
        return _OLLAMA["ok"]


def cfg_load():
    if os.path.exists(CFG_FILE):
        try:
            d = json.load(open(CFG_FILE, encoding="utf-8"))
            if isinstance(d, dict):
                cfg = dict(DEFAULT_CFG)
                cfg.update(d)
                return cfg
        except Exception:
            pass
    return dict(DEFAULT_CFG)


def cfg_save(cfg):
    json.dump(cfg, open(CFG_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def mempath(cfg):
    m = cfg["memory"]
    return m if os.path.isabs(m) else os.path.join(HERE, m)


def links_path(cfg):
    return os.path.join(os.path.dirname(mempath(cfg)) or HERE, "anima_links.json")


def hub_load_links(cfg):
    p = links_path(cfg)
    if os.path.exists(p):
        try:
            return json.load(open(p, encoding="utf-8"))
        except Exception:
            pass
    return {"linked": [], "rejected": [], "dream_links": []}


def hub_save_links(cfg, links):
    json.dump(links, open(links_path(cfg), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


HUB = {}


def collect_status(cfg):
    """Состояние всех слоёв → dict с лампочками. Быстро: кэш памяти и Ollama."""
    st = {}
    mp = mempath(cfg)
    mem = load_mem_cached(mp)
    state = (mem or {}).get("state", {})
    ok_mem = mem is not None
    st["state"] = state
    st["core"] = {"lamp": "green" if ok_mem else "red",
                  "info": ("фактов %d | снов %d | мостов %d" % (
                      state.get("facts_count", 0),
                      len(mem.get("dream_log", [])) if mem else 0,
                      len(mem.get("bridges", {})) if mem else 0)) if ok_mem else "память не найдена"}

    vp = os.path.join(os.path.dirname(mp) or HERE, "pet_memory_vec.json")
    if V is None:
        st["vector"] = {"lamp": "off", "info": "vecmem.py не найден рядом"}
    elif not os.path.exists(vp):
        st["vector"] = {"lamp": "off", "info": "индекс не построен"}
    else:
        try:
            idx = json.load(open(vp, encoding="utf-8"))
            nv, nf = len(idx.get("vecs", {})), len(mem.get("facts", [])) if mem else 0
            if nv >= nf:
                st["vector"] = {"lamp": "green", "info": "%d векторов, %.0f КиБ, %s" % (
                    nv, os.path.getsize(vp) / 1024.0, idx.get("updated", "?"))}
            else:
                st["vector"] = {"lamp": "yellow", "info": "%d/%d векторов — постройте индекс" % (nv, nf)}
        except Exception as e:
            st["vector"] = {"lamp": "red", "info": "индекс повреждён: %s" % e}

    zp = os.path.join(HERE, "ono_zone.json")
    if not os.path.exists(zp):
        st["zone"] = {"lamp": "off", "info": "карта не построена"}
    else:
        try:
            z = json.load(open(zp, encoding="utf-8"))
            if os.path.isdir(z.get("path", "")):
                st["zone"] = {"lamp": "green", "info": "%s (%d файлов)" % (
                    os.path.basename(z["path"]) or z["path"], len(z.get("files", [])))}
            else:
                st["zone"] = {"lamp": "yellow", "info": "папка зоны недоступна"}
        except Exception:
            st["zone"] = {"lamp": "red", "info": "карта повреждена"}

    n_inst = sum(1 for f in (mem.get("facts", []) if mem else []) if "оно" in f.get("tags", []))
    st["instinct"] = {"lamp": "green" if n_inst >= 8 else ("yellow" if n_inst > 0 else "off"),
                      "info": "%d/8 в памяти" % n_inst}

    alive = ollama_cached()
    st["ollama"] = {"lamp": "green" if alive else "off",
                    "info": (O.MODEL + " отвечает") if alive else "не запущена (не обязательно)"}

    st["daemon"] = {"lamp": "green" if HUB.get("daemon_on") else "off",
                    "info": "цикл каждые %d мин" % cfg["interval"] if HUB.get("daemon_on") else "выключен"}

    sp = os.path.join(HERE, cfg["sources"])
    if not os.path.exists(sp):
        st["gather"] = {"lamp": "off", "info": "sources.txt не найден"}
    else:
        try:
            urls = O.read_sources(sp)
        except Exception:
            urls = []
        st["gather"] = {"lamp": "green" if urls else "yellow", "info": "%d источников" % len(urls)}

    adir = os.path.join(HERE, O.AGENT_DIR)
    names = sorted(os.listdir(adir)) if os.path.isdir(adir) else []
    st["agents"] = {"lamp": "green" if names else "off",
                    "info": ", ".join(names[:3]) if names else "агентов нет"}

    bdir = os.path.dirname(mp) or HERE
    baks = sorted([f for f in os.listdir(bdir) if f.startswith("pet_memory_backup_")])
    if not baks:
        st["backup"] = {"lamp": "off", "info": "копий нет"}
    else:
        last = baks[-1]
        age_h = (time.time() - os.path.getmtime(os.path.join(bdir, last))) / 3600.0
        st["backup"] = {"lamp": "green" if age_h < 24 else "yellow",
                        "info": "%s (%.1f ч назад)" % (last.split("pet_memory_backup_")[-1], age_h)}

    have = [n for n in ("ono_links.json", "anima_links.json", "atlas_report.md")
            if os.path.exists(os.path.join(HERE, n))]
    st["journal"] = {"lamp": "green" if have else "off", "info": ", ".join(have) or "журналов нет"}
    return st


def report_text(cfg, st):
    lines = ["╔══════════════════════════════════════════════════╗",
             "║  АНИМА 2.0 — ОТЧЁТ ЕДИНОГО ЦЕНТРА                ║",
             "║  %s          ║" % time.strftime("%d.%m.%Y %H:%M"),
             "╚══════════════════════════════════════════════════╝", ""]
    lines.append("— ЛАМПОЧКИ —")
    for key, title, _hint in LAMPS:
        d = st[key]
        lines.append("%s %-10s %s" % (LAMP_MARK[d["lamp"]], title, d["info"]))
    s = st["state"]
    lines += ["", "— АНИМА —",
              "энергия %s | настроение %s | стресс %s | связь %s" % (
                  s.get("energy", "?"), s.get("mood", "?"), s.get("stress", "?"), s.get("bond", "?")),
              "xp %s | фактов %s | снов %s (принято %s, отклонено %s)" % (
                  s.get("xp", "?"), s.get("facts_count", "?"),
                  len(st.get("_dream_log", [])), s.get("accepted_dreams", "?"), s.get("rejected_dreams", "?")),
              "режим %s | ходов %s | мостов %s" % (s.get("mode", "?"), s.get("turns", "?"), len(st.get("_bridges", {}))),
              "", "— РЕКОМЕНДАЦИИ —"]
    recs = []
    if st["vector"]["lamp"] in ("off", "yellow"):
        recs.append("• построить векторный индекс: раздел 🧠 ВЕКТОР → «Построить»")
    if st["instinct"]["lamp"] != "green":
        recs.append("• дать Аниме инстинкты: раздел 👁 ИНСТ. → «Вложить»")
    if st["gather"]["lamp"] != "green":
        recs.append("• заполнить sources.txt (URL/RSS/пути): раздел ⚙ НАСТР.")
    if st["zone"]["lamp"] == "off":
        recs.append("• построить зону проекта: раздел 🗺 ЗОНА → «Карта+Кормить»")
    if st["agents"]["lamp"] == "off":
        recs.append("• собрать первого агента: раздел 🧩 АГЕНТЫ → «Собрать»")
    if st["backup"]["lamp"] != "green":
        recs.append("• свежего бэкапа нет — любая запись памяти сделает его автоматически")
    if st["ollama"]["lamp"] == "off":
        recs.append("• Ollama не запущена — цитатный режим (не блокирует работу)")
    lines += recs or ["• всё зелёное — питайте знаниями и слушайте сны."]
    lines.append("")
    lines.append("— ЛЕГЕНДА —  🟢 работает   🟡 частично   ⚪ выключено   🔴 проблема")
    return "\n".join(lines)


class HubApp:
    def __init__(self, root):
        self.root = root
        root.title("⚔ АНИМА 2.0 — ЕДИНЫЙ ЦЕНТР")
        root.configure(bg=BG)
        root.geometry("1020x780")
        self.cfg = cfg_load()
        O.MODEL = self.cfg["model"]
        self.hlog = []
        self.frames = {}
        self.cur = None
        self.cur_pair = None
        self.status = None
        self._daemon_stop = threading.Event()
        self._daemon_thread = None
        self.build_main()
        self._apply_status(collect_status(self.cfg))
        threading.Thread(target=self._status_loop, daemon=True).start()
        root.after(100, lambda: self.show_section("summary"))

    # ---------- фоновый статус ----------
    def _status_loop(self):
        while True:
            try:
                st = collect_status(self.cfg)
                self.root.after(0, lambda s=st: self._apply_status(s))
            except Exception:
                pass
            time.sleep(8)

    def _apply_status(self, st):
        self.status = st
        s = st["state"]
        for key in ("energy", "mood", "bond", "imagination", "cleanliness"):
            val = float(s.get(key, 0))
            c = self.bars[key]
            c.delete("all")
            c.create_rectangle(0, 0, 110, 12, fill=PANEL2, outline="")
            col = GREEN if val >= 30 else (YELLOW if val >= 10 else RED)
            c.create_rectangle(0, 0, max(2, 110 * min(100.0, val) / 100.0), 12, fill=col, outline="")
            c.create_text(105, 6, anchor="e", text="%d" % val, font=FONTS, fill="#0d1017")
        val = float(s.get("stress", 0))
        c = self.bars["stress"]
        c.delete("all")
        c.create_rectangle(0, 0, 110, 12, fill=PANEL2, outline="")
        col = GREEN if val < 20 else (YELLOW if val < 60 else RED)
        c.create_rectangle(0, 0, max(2, 110 * min(100.0, val) / 100.0), 12, fill=col, outline="")
        c.create_text(105, 6, anchor="e", text="%d" % val, font=FONTS, fill="#0d1017")
        self.stats_label.configure(text="xp %s | режим %s | ходов %s\nпринято снов %s | отклонено %s" % (
            s.get("xp", 0), s.get("mode", "?"), s.get("turns", 0),
            s.get("accepted_dreams", 0), s.get("rejected_dreams", 0)))
        for key, _t, _h in LAMPS:
            d = st[key]
            canv, lbl, inf, _hint = self.lamps[key]
            canv.delete("all")
            canv.create_oval(1, 1, 13, 13, fill=LAMP_COLORS[d["lamp"]], outline=GOLD if d["lamp"] == "green" else "")
            inf.configure(text=d["info"][:60])
        if self.cur == "summary":
            self._out_set(self.out, self.report_text_now())

    # ---------- сборка окна ----------
    def build_main(self):
        top = tk.Frame(self.root, bg=PANEL)
        top.pack(fill="x")
        tk.Label(top, text="⚔ АНИМА 2.0", font=FONTH, bg=PANEL, fg=GOLD).pack(side="left", padx=12, pady=6)
        tk.Label(top, text="ЕДИНЫЙ ЦЕНТР · v2", font=FONTS, bg=PANEL, fg=DIM).pack(side="left")

        body = tk.Frame(self.root, bg=BG)
        body.pack(fill="x", padx=10, pady=(6, 0))

        left = tk.Frame(body, bg=PANEL, padx=8, pady=6)
        left.pack(side="left", fill="y", padx=(0, 4))
        tk.Label(left, text="✦ ХАРАКТЕРИСТИКИ", font=FONTB, bg=PANEL, fg=GOLD).pack(anchor="w")
        self.bars = {}
        for key, label in (("energy", "❤ Энергия"), ("mood", "✦ Настроение"),
                           ("bond", "💠 Связь"), ("imagination", "✧ Воображение"),
                           ("stress", "⚠ Стресс"), ("cleanliness", "✚ Чистота")):
            fr = tk.Frame(left, bg=PANEL)
            fr.pack(fill="x", pady=1)
            tk.Label(fr, text=label, font=FONTS, bg=PANEL, fg=TXT, width=14, anchor="w").pack(side="left")
            self.bars[key] = tk.Canvas(fr, width=110, height=12, bg=PANEL2, highlightthickness=0)
            self.bars[key].pack(side="left")
        self.stats_label = tk.Label(left, text="", font=FONTS, bg=PANEL, fg=DIM, justify="left")
        self.stats_label.pack(anchor="w", pady=3)
        tk.Button(left, text="🌙 Сон (1)", command=lambda: self.show_section("dreams"), bg=PANEL2,
                  fg=GOLD, font=FONTB, relief="flat").pack(fill="x", pady=2)

        right = tk.Frame(body, bg=BG)
        right.pack(side="left", fill="both", expand=True)
        tk.Label(right, text="❖ СЛОИ (клик — раздел)", font=FONTB, bg=BG, fg=GOLD).pack(anchor="w", padx=4)
        self.lamps = {}
        grid = tk.Frame(right, bg=BG)
        grid.pack(anchor="w")
        for i, (key, title, hint) in enumerate(LAMPS):
            r, c = divmod(i, 2)
            cell = tk.Frame(grid, bg=PANEL, padx=6, pady=4)
            cell.grid(row=r, column=c, padx=3, pady=3, sticky="w")
            canv = tk.Canvas(cell, width=13, height=13, bg=PANEL, highlightthickness=0)
            canv.pack(side="left")
            lbl = tk.Label(cell, text=title, font=FONTS, bg=PANEL, fg=TXT, cursor="hand2")
            lbl.pack(side="left", padx=(5, 0))
            inf = tk.Label(cell, text="", font=FONTS, bg=PANEL, fg=DIM)
            inf.pack(side="left", padx=(8, 0))
            self.lamps[key] = (canv, lbl, inf, hint)
            for w in (canv, lbl, inf):
                w.bind("<Button-1>", lambda e, k=key: self.show_section(LAMP_TO_SECTION.get(k, "summary")))

        # центральная область разделов
        self.center = tk.Frame(self.root, bg=BG)
        self.center.pack(fill="both", expand=True, padx=10, pady=4)

        # кнопки разделов внизу
        bar = tk.Frame(self.root, bg=PANEL)
        bar.pack(fill="x", padx=10)
        self.secbtn = {}
        for key, title in SECTIONS:
            b = tk.Button(bar, text=title, command=lambda k=key: self.show_section(k),
                          bg=PANEL2, fg=TXT, font=FONTS, relief="flat", padx=7)
            b.pack(side="left", padx=2, pady=3)
            self.secbtn[key] = b

        # строка событий
        self.evline = tk.Label(self.root, text="готово", font=FONTS, bg=BG, fg=DIM, anchor="w", justify="left")
        self.evline.pack(fill="x", padx=12, pady=(2, 6))

    # ---------- утилиты полей (копирование/вставка) ----------
    def _bind_clip(self, w, is_out=False):
        w.bind("<Button-3>", self._popup_clip)

    def _popup_clip(self, ev):
        w = ev.widget
        m = tk.Menu(self.root, tearoff=0, bg=PANEL, fg=TXT, font=FONTS)
        if isinstance(w, tk.Entry):
            m.add_command(label="Копировать", command=lambda: self._copy_entry(w))
            m.add_command(label="Вставить", command=lambda: w.event_generate("<<Paste>>"))
            m.add_command(label="Выделить всё", command=lambda: w.selection_range(0, "end"))
        else:
            m.add_command(label="Копировать выбранное", command=lambda: self._copy_sel(w))
            m.add_command(label="Копировать всё", command=lambda: self._copy_all(w))
        try:
            m.tk_popup(ev.x_root, ev.y_root)
        finally:
            m.grab_release()
        return "break"

    def _copy_entry(self, w):
        try:
            w.clipboard_clear()
            w.clipboard_append(w.selection_get())
        except Exception:
            pass

    def _copy_sel(self, w):
        sel = w.tag_ranges("sel")
        if sel:
            w.clipboard_clear()
            w.clipboard_append(w.get(sel[0], sel[1]))

    def _copy_all(self, w):
        w.clipboard_clear()
        w.clipboard_append(w.get("1.0", "end"))
        self._event("скопировано в буфер")

    def ent(self, parent, **kw):
        e = ttk.Entry(parent, **kw)
        self._bind_clip(e)
        return e

    def spin(self, parent, **kw):
        e = ttk.Spinbox(parent, **kw)
        self._bind_clip(e)
        return e

    # ---------- разделы ----------
    def show_section(self, key):
        if self.cur:
            self.frames[self.cur].pack_forget()
            self.secbtn[self.cur].configure(bg=PANEL2, fg=TXT)
        fr = self.frames.get(key)
        if fr is None:
            fr = self._build_section(key)
        fr.pack(fill="both", expand=True)
        self.frames[key] = fr
        self.cur = key
        self.secbtn[key].configure(bg=ACT, fg=GOLD)
        self._event("раздел: %s" % SECTION_INFO[key][0])

    def _build_section(self, key):
        fr = tk.Frame(self.center, bg=BG)
        title, desc = SECTION_INFO[key]
        tk.Label(fr, text=title, font=FONTB, bg=BG, fg=GOLD, anchor="w").pack(fill="x", pady=(0, 1))
        tk.Label(fr, text=desc, font=FONTS, bg=BG, fg=DIM, justify="left", wraplength=950).pack(fill="x")
        ctrl = tk.Frame(fr, bg=PANEL)
        ctrl.pack(fill="x", pady=3)
        self.out = self.make_out(fr)
        getattr(self, "build_" + key)(ctrl)
        return fr

    def make_out(self, parent):
        t = scrolledtext.ScrolledText(parent, height=13, font=FONTS, bg="#0d1017", fg=TXT,
                                      wrap="word", state="disabled", relief="flat")
        t.pack(fill="both", expand=True, pady=(3, 0))
        self._bind_clip(t, is_out=True)
        return t

    def _out_set(self, t, text):
        t.configure(state="normal")
        t.delete("1.0", "end")
        t.insert("1.0", text)
        t.configure(state="disabled")

    def _out_add(self, text):
        try:
            self.out.configure(state="normal")
            self.out.insert("end", text)
            self.out.see("end")
            self.out.configure(state="disabled")
        except Exception:
            pass

    def _event(self, msg):
        self.evline.configure(text="[%s] %s" % (time.strftime("%H:%M:%S"), msg))

    def _log(self, msg):
        self.hlog.append("[%s] %s" % (time.strftime("%H:%M:%S"), msg))
        self.hlog = self.hlog[-300:]
        self._event(msg.splitlines()[0][:120])

    def _run_bg(self, fn, *a, **kw):
        def run():
            buf = io.StringIO()
            old, olderr = sys.stdout, sys.stderr
            sys.stdout = sys.stderr = buf
            try:
                fn(*a, **kw)
            except Exception as e:
                print("[!] ошибка: %s" % e)
            finally:
                sys.stdout, sys.stderr = old, olderr
            text = buf.getvalue()
            self.root.after(0, lambda: (self._out_add(text), self._event(text.splitlines()[-1][:120] if text.strip() else "готово")))
        threading.Thread(target=run, daemon=True).start()

    def report_text_now(self):
        st = self.status or collect_status(self.cfg)
        try:
            mem = load_mem_cached(mempath(self.cfg))
            st["_dream_log"] = mem.get("dream_log", []) if mem else []
            st["_bridges"] = mem.get("bridges", {}) if mem else {}
        except Exception:
            st["_dream_log"], st["_bridges"] = [], {}
        return report_text(self.cfg, st)

    # --- СВОДКА ---
    def build_summary(self, ctrl):
        self._out_set(self.out, self.report_text_now())

    # --- СНЫ ---
    def build_dreams(self, ctrl):
        tk.Label(ctrl, text="тема (пусто = по своим связям):", font=FONTS, bg=PANEL, fg=DIM).pack(side="left")
        topic = tk.StringVar()
        self.ent(ctrl, textvariable=topic, width=24).pack(side="left", padx=4)
        n = tk.IntVar(value=3)
        self.spin(ctrl, from_=1, to=20, textvariable=n, width=4).pack(side="left", padx=2)
        pure = tk.BooleanVar(value=False)
        ttk.Checkbutton(ctrl, text="чистый путь (без ваших мостов, память не трогается)", variable=pure).pack(side="left", padx=4)
        tk.Button(ctrl, text="🌙 Снять сны", command=lambda: self._run_bg(self._dreams_job,
                  int(n.get()), topic.get().strip() or None, pure.get()),
                  bg=PANEL2, fg=GOLD, font=FONTB, relief="flat").pack(side="left", padx=8)
        tk.Label(ctrl, text="  результат появится ниже", font=FONTS, bg=PANEL, fg=GRAY).pack(side="left")

    def _dreams_job(self, n, topic, pure):
        mp = mempath(self.cfg)
        adir = os.path.join(HERE, self.cfg["anima_dir"])
        print("=== СНЫ: n=%d тема=%s чистый=%s ===" % (n, topic or "(свои связи)", pure))
        work = mp
        tmp = None
        if pure:
            tmp = os.path.join(os.path.dirname(mp) or HERE, "_hub_pure_mem_%d" % int(time.time()))
            os.makedirs(tmp, exist_ok=True)
            work = os.path.join(tmp, "pet_memory.json")
            mem = A.load_memory(mp)
            links = hub_load_links(self.cfg)
            for e2 in links.get("linked", []):
                if e2.get("by") == "user":
                    mem.get("bridges", {}).pop("%d-%d" % (e2["a"], e2["b"]), None)
            A.save_memory(work, mem)
        try:
            anima_file = None
            for name in sorted(os.listdir(adir)):
                if re.match(r"Anima.*\.py$", name) and "backup" not in name.lower() and "atlas" not in name.lower():
                    anima_file = os.path.join(adir, name)
                    break
            if not anima_file:
                print("[!] Anima*.py не найден в %s" % adir)
                return
            mod, anima_file = A.load_anima_module(anima_file)
            if mod is None:
                print("[!] не удалось импортировать Anima*.py")
                return
            agent = mod.PetAgent(memory_path=work)
            agent.state["mode"] = "seer"
            agent.state["mode_turns"] = max(2, agent.state.get("mode_turns", 0))
            for i in range(n):
                msgs = agent.dream(topic=topic) if topic else agent.dream()
                print("🌙 сон %d/%d: %s" % (i + 1, n, " ".join(m[1] for m in msgs) if msgs else "(пусто)"))
            if hasattr(agent, "save") and not pure:
                agent.save()
        finally:
            if tmp:
                try:
                    for f in os.listdir(tmp):
                        os.remove(os.path.join(tmp, f))
                    os.rmdir(tmp)
                except Exception:
                    pass
        if not pure:
            print("[+] сны записаны в память (xp, мосты, журнал)")

    # --- ВЕКТОР ---
    def build_vector(self, ctrl):
        tk.Button(ctrl, text="🧠 Построить/обновить индекс", command=lambda: self._run_bg(self._vec_build),
                  bg=PANEL2, fg=GOLD, font=FONTB, relief="flat").pack(side="left")
        q = tk.StringVar()
        self.ent(ctrl, textvariable=q, width=30).pack(side="left", padx=6)
        tk.Button(ctrl, text="🔍 Найти по смыслу", command=lambda: self._run_bg(self._vec_search, q.get().strip()),
                  bg=PANEL2, fg=TXT, relief="flat").pack(side="left")
        tk.Label(ctrl, text="  dim/k — в НАСТР.", font=FONTS, bg=PANEL, fg=GRAY).pack(side="left")

    def _vec_build(self):
        if V is None:
            print("[!] vecmem.py не найден рядом"); return
        V.cmd_build(type("Args", (), {"memory": mempath(self.cfg), "dim": self.cfg["dim"], "k": self.cfg["k"]})())

    def _vec_search(self, q):
        if not q:
            print("(пусто)"); return
        if V is None:
            print("[!] vecmem.py не найден рядом"); return
        V.cmd_search(type("Args", (), {"memory": mempath(self.cfg), "query": q, "top": 10})())

    # --- ЗОНА ---
    def build_zone(self, ctrl):
        zpath0 = HERE
        zp = os.path.join(HERE, "ono_zone.json")
        if os.path.exists(zp):
            try:
                zpath0 = json.load(open(zp, encoding="utf-8"))["path"]
            except Exception:
                zpath0 = HERE
        path = tk.StringVar(value=zpath0)
        ttk.Label(ctrl, text="папка:").pack(side="left")
        self.ent(ctrl, textvariable=path, width=38).pack(side="left", padx=4)
        tk.Button(ctrl, text="🗺 Карта+Кормить", command=lambda: self._run_bg(self._zone_job, path.get(), True),
                  bg=PANEL2, fg=GOLD, font=FONTB, relief="flat").pack(side="left")
        tk.Button(ctrl, text="🗺 Только карта", command=lambda: self._run_bg(self._zone_job, path.get(), False),
                  bg=PANEL2, fg=TXT, relief="flat").pack(side="left", padx=3)
        r2 = tk.Frame(ctrl, bg=PANEL)
        r2.pack(side="left", padx=(12, 0))
        q = tk.StringVar()
        ttk.Label(r2, text="вопрос:").pack(side="left")
        self.ent(r2, textvariable=q, width=26).pack(side="left", padx=2)
        tk.Button(r2, text="❓ Спросить", command=lambda: self._run_bg(self._zone_ask, path.get(), q.get().strip()),
                  bg=PANEL2, fg=TXT, relief="flat").pack(side="left")

    def _zone_job(self, path, feed):
        if not os.path.isdir(path):
            print("[!] папка не найдена: %s" % path); return
        O.cmd_zone(type("Args", (), {"memory": mempath(self.cfg), "path": path, "feed": feed, "max_files": 30})())

    def _zone_ask(self, path, q):
        if not q:
            print("(пусто)"); return
        O.cmd_ask(type("Args", (), {"memory": mempath(self.cfg), "path": path, "question": q})())

    # --- ИНСТИНКТЫ ---
    def build_instinct(self, ctrl):
        tk.Button(ctrl, text="👁 Вложить 8 инстинктов", command=lambda: self._run_bg(self._inst_job),
                  bg=PANEL2, fg=GOLD, font=FONTB, relief="flat").pack(side="left")
        tk.Label(ctrl, text="  один раз; повторный запуск ничего не испортит (дедуп)", font=FONTS,
                 bg=PANEL, fg=GRAY).pack(side="left", padx=6)

    def _inst_job(self):
        O.cmd_instincts(type("Args", (), {"memory": mempath(self.cfg), "yes": True})())

    # --- ЗНАНИЯ ---
    def build_gather(self, ctrl):
        tags = tk.StringVar(value=self.cfg["tags"])
        ttk.Label(ctrl, text="теги поиска:").pack(side="left")
        self.ent(ctrl, textvariable=tags, width=24).pack(side="left", padx=4)
        lim = tk.IntVar(value=8)
        ttk.Label(ctrl, text="лимит:").pack(side="left")
        self.spin(ctrl, from_=1, to=30, textvariable=lim, width=3).pack(side="left", padx=2)
        tk.Button(ctrl, text="🔎 Найти", command=lambda: self._run_bg(self._gather_job, tags.get(), False, int(lim.get())),
                  bg=PANEL2, fg=TXT, relief="flat").pack(side="left", padx=4)
        tk.Button(ctrl, text="⤵ Найти и скормить", command=lambda: self._run_bg(self._gather_job, tags.get(), True, int(lim.get())),
                  bg=PANEL2, fg=GOLD, font=FONTB, relief="flat").pack(side="left")

    def _ensure_sources(self, sp):
        if os.path.exists(sp):
            return
        with open(sp, "w", encoding="utf-8") as f:
            f.write("# строки: URL страницы или RSS-лента; строки с # — комментарии\n"
                    "https://nplus1.ru/rss\n"
                    "https://habr.com/ru/rss/news/?fl=ru\n"
                    "https://lenta.ru/rss\n")
        print("[+] создан %s с примерами источников — дописывай свои URL/RSS строками" % os.path.basename(sp))

    def _gather_job(self, tags, feed, limit):
        sp = os.path.join(HERE, self.cfg["sources"])
        self._ensure_sources(sp)
        O.cmd_topics(type("Args", (), {"memory": mempath(self.cfg), "tags": tags,
                                       "sources": sp, "feed": feed, "yes": True, "limit": limit})())

    # --- ДЕМОН ---
    def build_daemon(self, ctrl):
        self.daemon_lbl = tk.Label(ctrl, text=("🟢 работает" if self._daemon_thread and self._daemon_thread.is_alive()
                                               else "⚪ выключен"), font=FONTB, bg=PANEL,
                                   fg=GREEN if self._daemon_thread and self._daemon_thread.is_alive() else GRAY)
        self.daemon_lbl.pack(side="left", padx=(0, 8))
        tk.Button(ctrl, text="▶ Старт (каждые %d мин)" % self.cfg["interval"], command=self._daemon_start,
                  bg=PANEL2, fg=GOLD, font=FONTB, relief="flat").pack(side="left")
        tk.Button(ctrl, text="⏹ Стоп", command=self._daemon_stop.set, bg=PANEL2, fg=RED,
                  relief="flat").pack(side="left", padx=4)
        tk.Button(ctrl, text="↻ Один цикл сейчас", command=lambda: self._run_bg(self._daemon_once),
                  bg=PANEL2, fg=TXT, relief="flat").pack(side="left", padx=4)

    def _daemon_once(self):
        sp = os.path.join(HERE, self.cfg["sources"])
        self._ensure_sources(sp)
        O.cmd_daemon(type("Args", (), {"memory": mempath(self.cfg), "sources": sp, "interval": self.cfg["interval"],
                                       "limit": 8, "feed": True, "tags": self.cfg["tags"], "dream": 1, "once": True})())

    def _daemon_loop(self):
        while not self._daemon_stop.is_set():
            try:
                self._daemon_once()
            except Exception as e:
                print("[daemon] ошибка: %s" % e)
            for _ in range(self.cfg["interval"] * 60):
                if self._daemon_stop.is_set():
                    break
                time.sleep(1)

    def _daemon_start(self):
        if self._daemon_thread and self._daemon_thread.is_alive():
            return
        self._daemon_stop.clear()
        HUB["daemon_on"] = True
        self._daemon_thread = threading.Thread(target=self._daemon_loop, daemon=True)
        self._daemon_thread.start()
        if hasattr(self, "daemon_lbl"):
            self.daemon_lbl.configure(text="🟢 работает", fg=GREEN)
        self._log("демон запущен: интервал %d мин" % self.cfg["interval"])

    # --- АГЕНТЫ ---
    def build_agents(self, ctrl):
        name = tk.StringVar()
        path = tk.StringVar()
        tags = tk.StringVar()
        ttk.Label(ctrl, text="имя:").pack(side="left")
        self.ent(ctrl, textvariable=name, width=12).pack(side="left", padx=2)
        ttk.Label(ctrl, text="зона:").pack(side="left")
        self.ent(ctrl, textvariable=path, width=26).pack(side="left", padx=2)
        ttk.Label(ctrl, text="фокус-теги:").pack(side="left")
        self.ent(ctrl, textvariable=tags, width=14).pack(side="left", padx=2)
        r1 = tk.Frame(self.frames.get("_agents_r1", ctrl), bg=PANEL) if False else tk.Frame(self.center, bg=PANEL)
        r1.pack(fill="x", pady=2)
        ask = tk.StringVar()
        tk.Button(r1, text="🧩 Собрать агента из зоны",
                  command=lambda: self._run_bg(self._agent_pack, name.get().strip(), path.get(), tags.get()),
                  bg=PANEL2, fg=GOLD, font=FONTB, relief="flat").pack(side="left")
        ttk.Label(r1, text="вопрос:").pack(side="left", padx=(8, 2))
        self.ent(r1, textvariable=ask, width=24).pack(side="left")
        tk.Button(r1, text="❓ Спросить", command=lambda: self._run_bg(self._agent_ask, name.get().strip(), ask.get().strip()),
                  bg=PANEL2, fg=TXT, relief="flat").pack(side="left", padx=4)
        r2 = tk.Frame(self.center, bg=PANEL)
        r2.pack(fill="x", pady=2)
        bt = tk.StringVar()
        bw = tk.StringVar()
        ttk.Label(r2, text="мост (тега,тегаБ → слово):").pack(side="left")
        self.ent(r2, textvariable=bt, width=18).pack(side="left", padx=2)
        self.ent(r2, textvariable=bw, width=10).pack(side="left", padx=2)
        tk.Button(r2, text="🔗 Связать", command=lambda: self._run_bg(self._agent_bridge, name.get().strip(),
                  bt.get(), bw.get().strip()), bg=PANEL2, fg=TXT, relief="flat").pack(side="left", padx=4)
        tk.Label(r2, text="агенты:", font=FONTS, bg=PANEL, fg=DIM).pack(side="left", padx=(10, 0))
        self.agent_list = tk.Label(r2, text=", ".join(self._agent_names()) or "—", font=FONTS, bg=PANEL, fg=GOLD)
        self.agent_list.pack(side="left", padx=4)

    def _agent_names(self):
        adir = os.path.join(HERE, O.AGENT_DIR)
        return sorted(os.listdir(adir)) if os.path.isdir(adir) else []

    def _agent_pack(self, name, path, tags):
        if not name or not os.path.isdir(path):
            print("[!] укажите имя агента и существующую папку зоны"); return
        O.cmd_pack(type("Args", (), {"memory": mempath(self.cfg), "path": path, "agent": name,
                                     "tags": tags, "budget": self.cfg["budget"], "max_files": 30})())
        if hasattr(self, "agent_list"):
            self.agent_list.configure(text=", ".join(self._agent_names()) or "—")

    def _agent_ask(self, name, q):
        if not name or not q:
            print("[!] выберите агента (имя) и вопрос"); return
        O.cmd_say(type("Args", (), {"agent": name, "question": q})())

    def _agent_bridge(self, name, tags, word):
        if not name or "," not in (tags or ""):
            print("[!] формат: «тегА,тегБ»"); return
        O.cmd_bridge(type("Args", (), {"agent": name, "tags": tags, "word": word})())

    # --- АТЛАС ---
    def build_atlas(self, ctrl):
        tk.Button(ctrl, text="🗺 Карта памяти", command=lambda: self._run_bg(self._atlas_job, "atlas", ""),
                  bg=PANEL2, fg=GOLD, font=FONTB, relief="flat").pack(side="left")
        tk.Button(ctrl, text="❄ Мёртвые списком", command=lambda: self._run_bg(self._atlas_job, "cold", ""),
                  bg=PANEL2, fg=TXT, relief="flat").pack(side="left", padx=3)
        zpath = tk.StringVar()
        ttk.Label(ctrl, text="архив:").pack(side="left", padx=(8, 2))
        self.ent(ctrl, textvariable=zpath, width=26).pack(side="left")
        tk.Button(ctrl, text="📦 Карта", command=lambda: self._run_bg(self._atlas_job, "zipmap", zpath.get()),
                  bg=PANEL2, fg=TXT, relief="flat").pack(side="left", padx=3)
        tk.Button(ctrl, text="📦 Скормить", command=lambda: self._run_bg(self._atlas_job, "zipfeed", zpath.get()),
                  bg=PANEL2, fg=GOLD, font=FONTB, relief="flat").pack(side="left")

    def _atlas_job(self, mode, zpath):
        if mode == "atlas":
            A.cmd_atlas(type("Args", (), {"memory": mempath(self.cfg), "cold_dead": False, "archive_dead": False, "yes": False})())
        elif mode == "cold":
            A.cmd_atlas(type("Args", (), {"memory": mempath(self.cfg), "cold_dead": True, "archive_dead": False, "yes": False})())
        elif mode in ("zipmap", "zipfeed"):
            if not zpath or not os.path.exists(zpath):
                print("[!] укажите существующий архив"); return
            A.cmd_zip(type("Args", (), {"memory": mempath(self.cfg), "action": "feed" if mode == "zipfeed" else "map",
                                        "zpath": zpath, "max_files": 30})())

    # --- ТКАЧ ---
    def build_weave(self, ctrl):
        mode = tk.StringVar(value="смысловые теги")
        ttk.Label(ctrl, text="режим:").pack(side="left")
        ttk.Combobox(ctrl, textvariable=mode, values=["смысловые теги", "чистый рандом"],
                     state="readonly", width=15).pack(side="left", padx=4)
        word = tk.StringVar()
        ttk.Label(ctrl, text="слово моста:").pack(side="left", padx=(8, 2))
        self.ent(ctrl, textvariable=word, width=14).pack(side="left", padx=2)
        self.weave_lbl = tk.Label(self.center, text="пара не выбрана — нажмите «Показать пару»",
                                  font=FONTS, bg=BG, fg=GOLD, justify="left", wraplength=940)
        self.weave_lbl.pack(fill="x", pady=2)
        r1 = tk.Frame(self.center, bg=PANEL)
        r1.pack(fill="x", pady=2)
        tk.Button(r1, text="⇄ Показать пару", command=lambda: self._run_bg(self._weave_pair, mode.get() == "чистый рандом"),
                  bg=PANEL2, fg=GOLD, font=FONTB, relief="flat").pack(side="left")
        tk.Button(r1, text="🔗 Связать", command=lambda: self._run_bg(self._weave_decide, word.get().strip(), "y"),
                  bg=PANEL2, fg=GREEN, relief="flat").pack(side="left", padx=4)
        tk.Button(r1, text="✖ Отклонить", command=lambda: self._run_bg(self._weave_decide, word.get().strip(), "n"),
                  bg=PANEL2, fg=RED, relief="flat").pack(side="left")
        tk.Button(r1, text="→ Пропустить", command=lambda: self._run_bg(self._weave_decide, word.get().strip(), "s"),
                  bg=PANEL2, fg=TXT, relief="flat").pack(side="left", padx=4)

    def _weave_pair(self, pure_random):
        mem = A.load_memory(mempath(self.cfg))
        facts = [f for f in mem.get("facts", []) if f["id"] not in {q2["id"] for q2 in mem.get("quarantine", [])}]
        if len(facts) < 2:
            print("[!] фактов меньше двух"); return
        tfreq = {}
        for f in facts:
            for t in f["tags"]:
                tfreq[t] = tfreq.get(t, 0) + 1
        lim = max(5, int(0.02 * len(facts)))
        gw = mem.get("guided_weights", {})
        src_words = set()
        for s in {f.get("source", "") for f in facts}:
            src_words.update(w for w in re.findall(r"[a-zа-яё0-9]{3,}", s.lower()))
        meaningful = {t for t, c in tfreq.items()
                      if t not in A.STRUCT_TAGS and t not in src_words and (c <= lim or gw.get(t, 0) > 1.0)}
        bridges = mem.get("bridges", {})
        rejected = {tuple(sorted(x)) for x in hub_load_links(self.cfg).get("rejected", [])}
        import random as _r
        rnd = _r.Random(time.time())
        for _ in range(12000):
            a, b = rnd.sample(facts, 2)
            common = {t for t in set(a["tags"]) & set(b["tags"]) if t in meaningful}
            if (pure_random or len(common) >= 2) and \
               "%d-%d" % (a["id"], b["id"]) not in bridges and "%d-%d" % (b["id"], a["id"]) not in bridges \
               and tuple(sorted((a["id"], b["id"]))) not in rejected:
                self.cur_pair = (a, b)
                self.root.after(0, lambda: self.weave_lbl.configure(
                    text="А #%d: %s\nБ #%d: %s\nобщие теги: %s" % (
                        a["id"], A.short(a["text"], 120), b["id"], A.short(b["text"], 120),
                        ", ".join(sorted(common)[:8]) if common else "(рандом: смысла в тегах может не быть)")))
                print("[*] пара предложена: #%d ↔ #%d" % (a["id"], b["id"]))
                return
        print("[*] пар не нашлось — всё связано или отклонено")

    def _weave_decide(self, word, ans):
        if not self.cur_pair:
            print("[!] сначала «Показать пару»"); return
        a, b = self.cur_pair
        A.backup_memory(mempath(self.cfg))
        mem = A.load_memory(mempath(self.cfg))
        links = hub_load_links(self.cfg)
        if ans == "y":
            wd = word or "связь"
            mem.setdefault("bridges", {})["%d-%d" % (a["id"], b["id"])] = wd
            gw = mem.setdefault("guided_weights", {})
            gw[wd] = min(10.0, gw.get(wd, 0) + 0.5)
            links.setdefault("linked", []).append({"a": a["id"], "b": b["id"], "word": wd, "by": "user", "time": A.now()})
            print("✅ мост «%s» создан (#%d ↔ #%d), буст тега сделан" % (wd, a["id"], b["id"]))
        elif ans == "n":
            links.setdefault("rejected", []).append([a["id"], b["id"]])
            print("✖ пара отклонена")
        else:
            print("→ пропущено")
        A.save_memory(mempath(self.cfg), mem)
        hub_save_links(self.cfg, links)
        self.cur_pair = None
        self.root.after(0, lambda: self.weave_lbl.configure(text="пара не выбрана — нажмите «Показать пару»"))

    # --- ЖУРНАЛЫ ---
    def build_journal(self, ctrl):
        sel = tk.StringVar(value="ono_links.json")
        for name in ("ono_links.json", "anima_links.json", "atlas_report.md", "dream_journal.json", "ono_zone.json"):
            tk.Radiobutton(ctrl, text=name, variable=sel, value=name, bg=PANEL, fg=TXT,
                           selectcolor=PANEL2, activebackground=PANEL).pack(side="left", padx=3)
        tk.Button(ctrl, text="📜 Показать", command=lambda: self._run_bg(self._journal_job, sel.get()),
                  bg=PANEL2, fg=GOLD, font=FONTB, relief="flat").pack(side="left", padx=8)

    def _journal_job(self, name):
        p = os.path.join(HERE, name)
        if not os.path.exists(p):
            print("[!] файла нет: %s" % name); return
        data = open(p, encoding="utf-8").read()
        print("=== %s (%.1f КиБ) ===" % (name, len(data) / 1024.0))
        print(data[-8000:] if len(data) > 8000 else data)

    # --- НАСТРОЙКИ ---
    def build_settings(self, ctrl):
        e = {}
        for label, key, width in (("путь памяти", "memory", 28), ("папка Анимы", "anima_dir", 10),
                                  ("dim", "dim", 6), ("k", "k", 6), ("бюджет агента", "budget", 8),
                                  ("интервал демона, мин", "interval", 4),
                                  ("sources.txt", "sources", 16), ("теги демона", "tags", 14),
                                  ("модель Ollama", "model", 14)):
            row = tk.Frame(ctrl, bg=PANEL)
            row.pack(side="left", padx=6, anchor="w")
            tk.Label(row, text=label, font=FONTS, bg=PANEL, fg=DIM).pack(anchor="w")
            var = tk.StringVar(value=str(self.cfg[key]))
            e[key] = var
            self.ent(row, textvariable=var, width=width).pack(anchor="w")
        self._settings_entries = e
        tk.Button(ctrl, text="💾 Сохранить", command=self._save_cfg,
                  bg="#2c2413", fg=GOLD, font=FONTB, relief="flat").pack(side="left", padx=10)
        tk.Label(ctrl, text="  изменится: индекс, демон, агенты — берут настройки отсюда",
                 font=FONTS, bg=PANEL, fg=GRAY).pack(side="left")

    def _save_cfg(self):
        cfg = dict(self.cfg)
        for k, var in self._settings_entries.items():
            v = var.get().strip()
            if k in ("dim", "k", "budget", "interval"):
                try:
                    cfg[k] = int(v)
                except ValueError:
                    self._event("[!] %s: нужно число" % k); return
            else:
                cfg[k] = v
        self.cfg = cfg
        cfg_save(cfg)
        O.MODEL = cfg["model"]
        self._event("[+] настройки сохранены в hub_config.json")

    # --- ОТЧЁТ ---
    def build_report(self, ctrl):
        tk.Button(ctrl, text="📊 Собрать отчёт и сохранить", command=self._make_report,
                  bg="#2c2413", fg=GOLD, font=FONTB, relief="flat").pack(side="left")
        tk.Label(ctrl, text="  сохраняется в hub_report.txt", font=FONTS, bg=PANEL, fg=GRAY).pack(side="left", padx=6)
        self._out_set(self.out, self.report_text_now())

    def _make_report(self):
        text = self.report_text_now()
        with open(REPORT_FILE, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        self._out_set(self.out, text + "\n\n[+] сохранено: " + REPORT_FILE)


def main():
    root = tk.Tk()
    HubApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
