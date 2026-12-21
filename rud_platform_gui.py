# -*- coding: utf-8 -*-
"""RUD PLATFORM - настольный пульт (tkinter, без pip-зависимостей).

Вкладки: Главное, Оператор, Иллюстрации, Справка, Настройки, Журнал.
"""
import os, queue, sys, threading, tkinter as tk
from tkinter import ttk, simpledialog, messagebox

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import rud_platform_core as core
try:
    import ui_help
except ImportError:
    ui_help = None

BG = "#141a2c"; PANEL = "#1e2740"; PANEL2 = "#243052"; TXT = "#e6e9f2"
MUT = "#9aa4bf"; GOLD = "#e8b13c"; GOOD = "#7bd88f"; BAD = "#e07b7b"

MODULES = [
    ("anima", "Пульт Анимы", "память, факты, сны, ФАБРИКА хелперов"),
    ("world", "Мир: Дом Букв", "текстовая игра-платформа, сервер + браузер"),
    ("tg", "ТГ-мост мира", "Telegram-канал игры: каждый чат - игрок"),
    ("maxbot", "MAX-мост Анимы", "мессенджер MAX: диалог с Анимой по памяти"),
    ("worlds", "Миры: PlayTheBook", "генератор игр по фразе мира"),
    ("godot", "Godot-агент", "локации и персонажи для движка Godot"),
    ("brain", "Программа-мозг", "агент, знающий скормленную программу"),
    ("chat", "Чат RudChat", "свой мессенджер: браузер + шифрование"),
]


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("RUD PLATFORM v0.9 - ядро Анима, миры, чат, ТГ, MAX, голос, картины, векторная память, справка, RAG, каскад, агент, речь, проверка знаний, сон, агент")
        self.geometry("1020x740")
        self.configure(bg=BG)
        self.q = queue.Queue()
        self._build_style()
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=8, pady=8)
        self.tab_main = ttk.Frame(nb, style="TFrame"); nb.add(self.tab_main, text=" Главное ")
        self.tab_op = ttk.Frame(nb, style="TFrame"); nb.add(self.tab_op, text=" Оператор ")
        self.tab_pic = ttk.Frame(nb, style="TFrame"); nb.add(self.tab_pic, text=" Иллюстрации ")
        self.tab_help = ttk.Frame(nb, style="TFrame"); nb.add(self.tab_help, text=" Справка ")
        self.tab_cfg = ttk.Frame(nb, style="TFrame"); nb.add(self.tab_cfg, text=" Настройки ")
        self.tab_log = ttk.Frame(nb, style="TFrame"); nb.add(self.tab_log, text=" Журнал ")
        self._build_main()
        self._build_operator()
        self._build_pictures()
        self._build_help()
        self._build_config()
        self._build_log()
        self.after(150, self._poll)
        self.after(50, self.refresh_status)

    # ---------- стиль ----------
    def _build_style(self):
        s = ttk.Style(self)
        try:
            s.theme_use("clam")
        except Exception:
            pass
        s.configure("TNotebook", background=BG, borderwidth=0, tabmargins=[6, 6, 6, 0])
        s.configure("TNotebook.Tab", background=PANEL, foreground=MUT,
                    padding=(16, 9), font=("Segoe UI", 11, "bold"))
        s.map("TNotebook.Tab",
              background=[("selected", PANEL2)], foreground=[("selected", GOLD)])
        s.configure("TFrame", background=BG)
        s.configure("TLabel", background=BG, foreground=TXT, font=("Segoe UI", 11))
        s.configure("Muted.TLabel", background=BG, foreground=MUT, font=("Segoe UI", 10))
        s.configure("Gold.TLabel", background=BG, foreground=GOLD,
                    font=("Segoe UI", 12, "bold"))
        s.configure("Big.TButton", background=PANEL2, foreground=TXT,
                    font=("Segoe UI", 11, "bold"), padding=(12, 10))
        s.map("Big.TButton", background=[("active", GOLD)],
              foreground=[("active", "#10141f")])
        s.configure("Mid.TButton", background=PANEL, foreground=TXT,
                    font=("Segoe UI", 10), padding=(8, 6))
        s.map("Mid.TButton", background=[("active", PANEL2)])
        s.configure("TEntry", fieldbackground=PANEL, foreground=TXT,
                    insertcolor=GOLD)
        s.configure("TCheckbutton", background=BG, foreground=TXT)
        self.configure(bg=BG)

    # ---------- главное ----------
    def _build_main(self):
        f = self.tab_main
        hdr = ttk.Label(f, text="RUD PLATFORM", style="Gold.TLabel")
        hdr.pack(anchor="w", padx=16, pady=(14, 2))
        ttk.Label(f, text="Один агент - много тел: Анима, миры, программы, чат",
                  style="Muted.TLabel").pack(anchor="w", padx=16, pady=(0, 10))

        st = ttk.Frame(f, style="TFrame")
        st.pack(fill="x", padx=16)
        self.lb_mem = ttk.Label(st, text="", style="TLabel")
        self.lb_mem.grid(row=0, column=0, sticky="w")
        self.lb_ollama = ttk.Label(st, text="", style="TLabel")
        self.lb_ollama.grid(row=1, column=0, sticky="w")
        self.lb_deps = ttk.Label(st, text="", style="TLabel")
        self.lb_deps.grid(row=2, column=0, sticky="w")
        self.lb_tg = ttk.Label(st, text="", style="TLabel")
        self.lb_tg.grid(row=3, column=0, sticky="w")
        self.lb_max = ttk.Label(st, text="", style="TLabel")
        self.lb_max.grid(row=4, column=0, sticky="w")
        self.lb_last = ttk.Label(st, text="", style="TLabel")
        self.lb_last.grid(row=5, column=0, sticky="w", pady=(2, 0))

        row0 = ttk.Frame(f, style="TFrame"); row0.pack(fill="x", padx=16, pady=8)
        ttk.Button(row0, text="Обновить статус", style="Mid.TButton",
                   command=self.refresh_status).pack(side="left", padx=(0, 8))
        ttk.Button(row0, text="Установка/Проверка", style="Mid.TButton",
                   command=self.run_setup).pack(side="left", padx=(0, 8))
        ttk.Button(row0, text="Голос: тест", style="Mid.TButton",
                   command=lambda: self.say_something("RUD платформа готова. Один агент, много тел.")).pack(side="left", padx=(0, 8))
        ttk.Button(row0, text="Голос: обзор платформы", style="Mid.TButton",
                   command=self._help_tour).pack(side="left", padx=(0, 8))
        ttk.Button(row0, text="Иллюстрации", style="Mid.TButton",
                   command=lambda: self._select_pic()).pack(side="left")

        grid = ttk.Frame(f, style="TFrame")
        grid.pack(fill="both", expand=True, padx=16, pady=8)
        for i, (key, title, desc) in enumerate(MODULES):
            row, col = divmod(i, 2)
            cell = tk.Frame(grid, bg=PANEL, highlightthickness=1,
                            highlightbackground=PANEL2, padx=14, pady=12)
            cell.grid(row=row, column=col, sticky="nsew", padx=6, pady=6)
            grid.columnconfigure(col, weight=1)
            grid.rowconfigure(row, weight=1)
            ttk.Label(cell, text=title, style="Gold.TLabel").pack(anchor="w")
            ttk.Label(cell, text=desc, style="Muted.TLabel",
                      wraplength=380).pack(anchor="w", pady=(2, 8))
            ttk.Button(cell, text="ЗАПУСТИТЬ", style="Big.TButton",
                       command=lambda k=key: self.start_module(k)).pack(anchor="w")

        tools = ttk.Frame(f, style="TFrame")
        tools.pack(fill="x", padx=16, pady=(4, 10))
        ttk.Button(tools, text="Доктор: диагностика памяти", style="Mid.TButton",
                   command=lambda: self.run_diag("doctor")).pack(side="left", padx=(0, 8))
        ttk.Button(tools, text="Доктор: --fix", style="Mid.TButton",
                   command=lambda: self.run_diag("doctor_fix")).pack(side="left", padx=(0, 8))
        ttk.Button(tools, text="Открыть Дом Букв", style="Mid.TButton",
                   command=lambda: core.open_url("world", self.cfg())).pack(side="left", padx=(0, 8))
        ttk.Button(tools, text="Открыть RudChat", style="Mid.TButton",
                   command=lambda: core.open_url("chat", self.cfg())).pack(side="left", padx=(0, 8))
        ttk.Button(tools, text="Экспорт мира", style="Mid.TButton",
                   command=self.run_export).pack(side="left")

        tools2 = ttk.Frame(f, style="TFrame")
        tools2.pack(fill="x", padx=16, pady=(0, 10))
        ttk.Button(tools2, text="Индексировать папку", style="Mid.TButton",
                   command=self.rag_index).pack(side="left", padx=(0, 8))
        ttk.Button(tools2, text="Компакт памяти", style="Mid.TButton",
                   command=self.cascade_compact).pack(side="left", padx=(0, 8))
        ttk.Button(tools2, text="Агент: план", style="Mid.TButton",
                   command=self.agent_plan).pack(side="left", padx=(0, 8))
        ttk.Button(tools2, text="Агент: выполнить", style="Mid.TButton",
                   command=self.agent_run).pack(side="left", padx=(0, 8))
        ttk.Button(tools2, text="Проверка знаний", style="Mid.TButton",
                   command=self.run_evals).pack(side="left", padx=(0, 8))
        ttk.Button(tools2, text="Агент: список", style="Mid.TButton",
                   command=self.agent_list).pack(side="left")
        tools3 = ttk.Frame(f, style="TFrame")
        tools3.pack(fill="x", padx=16, pady=(0, 10))
        ttk.Button(tools3, text="Тест модели", style="Mid.TButton",
                   command=self.run_modeltest).pack(side="left", padx=(0, 8))
        ttk.Button(tools3, text="Факты из чата", style="Mid.TButton",
                   command=self.run_autofacts).pack(side="left", padx=(0, 8))
        ttk.Button(tools3, text="Сон", style="Mid.TButton",
                   command=self.run_sleep).pack(side="left")

    # ---------- оператор ----------
    def _build_operator(self):
        f = self.tab_op
        ttk.Label(f, text="Оператор Анимы (azet_operator)", style="Gold.TLabel").pack(anchor="w", padx=16, pady=(14, 4))
        ttk.Label(f, text="Фразы: статус, спроси ..., Research ..., Agent ..., Backup ..., Sleep ...", style="Muted.TLabel").pack(anchor="w", padx=16, pady=(0, 8))
        row = ttk.Frame(f, style="TFrame"); row.pack(fill="x", padx=16)
        self.ent_op = ttk.Entry(row)
        self.ent_op.pack(side="left", fill="x", expand=True, ipady=4)
        self.ent_op.bind("<Return>", lambda e: self.run_operator())
        ttk.Button(row, text="Выполнить", style="Big.TButton",
                   command=self.run_operator).pack(side="left", padx=(8, 0))

        rowv = ttk.Frame(f, style="TFrame"); rowv.pack(fill="x", padx=16, pady=(10, 0))
        ttk.Label(rowv, text="Озвучить:", style="Muted.TLabel").pack(side="left")
        self.ent_say = ttk.Entry(rowv)
        self.ent_say.pack(side="left", fill="x", expand=True, ipady=4, padx=8)
        self.ent_say.bind("<Return>", lambda e: self.say_something())
        ttk.Button(rowv, text="Голос", style="Mid.TButton",
                   command=self.say_something).pack(side="left")
        ttk.Button(rowv, text="Микрофон", style="Mid.TButton",
                   command=self.mic_listen).pack(side="left", padx=(8, 0))
        ttk.Button(rowv, text="Голосовой диалог", style="Mid.TButton",
                   command=self.voice_dialog).pack(side="left", padx=(8, 0))

        rowq = ttk.Frame(f, style="TFrame"); rowq.pack(fill="x", padx=16, pady=(10, 0))
        ttk.Label(rowq, text="Найти в памяти:", style="Muted.TLabel").pack(side="left")
        self.ent_q = ttk.Entry(rowq)
        self.ent_q.pack(side="left", fill="x", expand=True, ipady=4, padx=8)
        self.ent_q.bind("<Return>", lambda e: self.vsearch())
        ttk.Button(rowq, text="Найти", style="Mid.TButton",
                   command=self.vsearch).pack(side="left")
        ttk.Button(rowq, text="Recall", style="Mid.TButton",
                   command=self.recall_memory).pack(side="left", padx=(8, 0))

        rowr = ttk.Frame(f, style="TFrame"); rowr.pack(fill="x", padx=16, pady=(10, 0))
        ttk.Label(rowr, text="По документам:", style="Muted.TLabel").pack(side="left")
        self.ent_rag = ttk.Entry(rowr)
        self.ent_rag.pack(side="left", fill="x", expand=True, ipady=4, padx=8)
        self.ent_rag.bind("<Return>", lambda e: self.rag_ask())
        ttk.Button(rowr, text="Спросить", style="Mid.TButton",
                   command=self.rag_ask).pack(side="left")

        self.txt_op = tk.Text(f, bg=PANEL, fg=TXT, insertbackground=GOLD,
                              font=("Consolas", 10), wrap="word", relief="flat")
        self.txt_op.pack(fill="both", expand=True, padx=16, pady=10)

    # ---------- иллюстрации ----------
    def _build_pictures(self):
        f = self.tab_pic
        ttk.Label(f, text="Иллюстрации сцен (YandexART)", style="Gold.TLabel").pack(anchor="w", padx=16, pady=(14, 4))
        ttk.Label(f, text="Опишите сцену - вернётся широкая «книжная» иллюстрация 1344x768. Кэш: core/illustrations/ (повторы бесплатны).",
                  style="Muted.TLabel", wraplength=860).pack(anchor="w", padx=16, pady=(0, 8))
        row = ttk.Frame(f, style="TFrame"); row.pack(fill="x", padx=16)
        self.ent_scene = ttk.Entry(row)
        self.ent_scene.pack(side="left", fill="x", expand=True, ipady=4)
        self.ent_scene.bind("<Return>", lambda e: self.draw_scene())
        ttk.Button(row, text="Нарисовать", style="Big.TButton",
                   command=self.draw_scene).pack(side="left", padx=(8, 0))
        self.lb_pic = ttk.Label(f, text="Ключи YANDEX_API_KEY и YANDEX_FOLDER_ID - в world/dom_bukv/.env (см. Настройки).",
                                style="Muted.TLabel", wraplength=860)
        self.lb_pic.pack(anchor="w", padx=16, pady=10)
        self.txt_pic = tk.Text(f, bg=PANEL, fg=TXT, insertbackground=GOLD,
                               font=("Consolas", 10), wrap="word", relief="flat", height=8)
        self.txt_pic.pack(fill="x", padx=16, pady=(0, 10))

    def _select_pic(self):
        # открыть вкладку «Иллюстрации» нельзя напрямую без ссылки на nb; используем привязку по тексту
        for i in range(5):
            if self.nametowidget(".!notebook").tab(i, "text").strip() == "Иллюстрации":
                self.nametowidget(".!notebook").select(i)
                return

    # ---------- справка ----------
    def _build_help(self):
        f = self.tab_help
        ttk.Label(f, text="Голосовая справка", style="Gold.TLabel").pack(anchor="w", padx=16, pady=(14, 4))
        ttk.Label(f, text="Выберите кнопку или поле - прочитайте описание и послушайте его вслух.",
                  style="Muted.TLabel").pack(anchor="w", padx=16, pady=(0, 8))
        if ui_help is None:
            ttk.Label(f, text="Модуль tools/ui_help.py не найден - положите его в папку tools рядом с пультом.",
                      style="Muted.TLabel").pack(anchor="w", padx=16)
            return
        row = ttk.Frame(f, style="TFrame"); row.pack(fill="both", expand=True, padx=16)
        self.lb_help = tk.Listbox(row, bg=PANEL, fg=TXT, font=("Segoe UI", 10),
                                  relief="flat", highlightthickness=0, width=34,
                                  exportselection=False)
        self.lb_help.pack(side="left", fill="y", padx=(0, 8))
        self.lb_help.bind("<<ListboxSelect>>", self._help_show)
        self.txt_help = tk.Text(row, bg=PANEL, fg=TXT, insertbackground=GOLD,
                                font=("Segoe UI", 11), wrap="word", relief="flat")
        self.txt_help.pack(side="left", fill="both", expand=True)
        for key in ui_help.keys():
            self.lb_help.insert("end", ui_help.TITLE[key])
        rowb = ttk.Frame(f, style="TFrame"); rowb.pack(fill="x", padx=16, pady=(8, 10))
        ttk.Button(rowb, text="Озвучить описание", style="Big.TButton",
                   command=self._help_speak).pack(side="left")
        ttk.Button(rowb, text="Голос: обзор платформы", style="Mid.TButton",
                   command=self._help_tour).pack(side="left", padx=(8, 0))
        self.lb_help.selection_set(0)
        self._help_show()

    def _help_key(self):
        sel = self.lb_help.curselection()
        if not sel:
            return None
        return ui_help.keys()[sel[0]]

    def _help_show(self, event=None):
        key = self._help_key()
        if not key:
            return
        self.txt_help.delete("1.0", "end")
        self.txt_help.insert("end", ui_help.TEXT[key])

    def _help_speak(self):
        key = self._help_key()
        if not key:
            return
        self.say_something(ui_help.TEXT[key])

    def _help_tour(self):
        self.say_something(ui_help.TOUR)

    # ---------- настройки ----------
    def _build_config(self):
        f = self.tab_cfg
        self._cfg_vars = {}
        cfg = core.load_config()
        fields = [
            ("world_port", "Порт мира (Дом Букв)"),
            ("chat_port", "Порт RudChat"),
            ("ollama_url", "URL Ollama"),
            ("ollama_model", "Модель Ollama"),
            ("max_bot_token", "Токен бота MAX (business.max.ru -> Чат-боты -> Настройки)"),
            ("max_api", "API MAX (по умолчанию https://platform-api2.max.ru)"),
        ]
        ttk.Label(f, text="Настройки", style="Gold.TLabel").pack(anchor="w", padx=16, pady=(14, 8))
        for key, label in fields:
            ttk.Label(f, text=label, style="Muted.TLabel").pack(anchor="w", padx=16)
            v = tk.StringVar(value=str(cfg.get(key, "")))
            ttk.Entry(f, textvariable=v).pack(fill="x", padx=16, pady=(0, 8), ipady=3)
            self._cfg_vars[key] = v
        self.var_browser = tk.BooleanVar(value=bool(cfg.get("open_browser", True)))
        ttk.Checkbutton(f, text="Открывать браузер автоматически",
                        variable=self.var_browser).pack(anchor="w", padx=16, pady=4)
        ttk.Button(f, text="Сохранить настройки", style="Big.TButton",
                   command=self.save_config).pack(anchor="w", padx=16, pady=10)
        ttk.Label(f, text="Токен MAX - в поле выше (сохраняется в config.json). TELEGRAM_BOT_TOKEN - в world/dom_bukv/.env. YANDEX_API_KEY и YANDEX_FOLDER_ID - для иллюстраций, туда же. Ключ Anthropic - в world/playthebook/config.json по образцу config.example.json.",
                  style="Muted.TLabel", wraplength=820).pack(anchor="w", padx=16, pady=10)

    # ---------- журнал ----------
    def _build_log(self):
        f = self.tab_log
        ttk.Label(f, text="Журнал запусков", style="Gold.TLabel").pack(anchor="w", padx=16, pady=(14, 4))
        self.txt_log = tk.Text(f, bg=PANEL, fg=TXT, insertbackground=GOLD,
                               font=("Consolas", 10), wrap="word", relief="flat")
        self.txt_log.pack(fill="both", expand=True, padx=16, pady=8)

    # ---------- поведение ----------
    def cfg(self):
        c = core.load_config()
        c["open_browser"] = self.var_browser.get()
        return c

    def log(self, text):
        self.q.put(text)

    def _poll(self):
        try:
            while True:
                line = self.q.get_nowait()
                self.txt_log.insert("end", line + chr(10))
                self.txt_log.see("end")
        except queue.Empty:
            pass
        self.after(150, self._poll)

    def refresh_status(self):
        core.ensure_memory()
        mem = core.memory_info()
        if "error" in mem:
            self.lb_mem.configure(text="Память: ОШИБКА %s" % mem["error"], foreground=BAD)
        else:
            self.lb_mem.configure(
                text="Память: фактов %s, снов %s, XP %s, режим %s (%s КиБ)" %
                     (mem["facts"], mem["dreams"], mem["xp"], mem["mode"], mem["size_kb"]),
                foreground=TXT)
        ok, n, err = core.ollama_ok(core.load_config().get("ollama_url", ""))
        if ok:
            self.lb_ollama.configure(text="Ollama: работает, моделей %s" % n, foreground=GOOD)
        else:
            self.lb_ollama.configure(text="Ollama: не доступна (%s) - мир и генерация в мок-режиме" % err,
                                     foreground=MUT)
        missing = core.check_imports()
        if missing:
            self.lb_deps.configure(
                text="Дом Букв: не хватает %s - нажмите «Установка/Проверка» или pip install fastapi uvicorn jinja2 python-dotenv" %
                     ", ".join(missing), foreground=BAD)
        else:
            self.lb_deps.configure(text="Дом Букв: зависимости на месте", foreground=GOOD)
        if core.tg_token_present():
            self.lb_tg.configure(text="Telegram: токен найден - ТГ-мост готов", foreground=GOOD)
        else:
            self.lb_tg.configure(text="Telegram: токена нет в world/dom_bukv/.env (опционально)", foreground=MUT)
        if core.max_token_present():
            self.lb_max.configure(text="MAX: токен найден - мессенджер MAX готов", foreground=GOOD)
        else:
            self.lb_max.configure(text="MAX: токена нет (бот создаёт ИП на business.max.ru, токен - в Настройках)", foreground=MUT)

    def set_last(self, msg, ok):
        self.lb_last.configure(text=("OK: " if ok else "Ошибка: ") + msg,
                               foreground=GOOD if ok else BAD)

    def start_module(self, key):
        cfg = self.cfg()
        msg = core.launch(key, cfg)
        ok = "запущено" in msg
        self.set_last(msg, ok)
        self.log(msg)
        if ok and cfg.get("open_browser", True):
            if key == "world":
                self.after(2500, lambda: core.open_url("world", cfg))
            if key == "chat":
                self.after(2000, lambda: core.open_url("chat", cfg))

    def run_setup(self):
        self.set_last("установка/проверка запущена - вывод на вкладке Оператор", True)
        threading.Thread(target=self._run_diag_thread, args=("setup",), daemon=True).start()

    def run_diag(self, name):
        self.set_last("диагностика запущена, ждём вывод на вкладке Оператор", True)
        threading.Thread(target=self._run_diag_thread, args=(name,), daemon=True).start()

    def _run_diag_thread(self, name):
        out = core.run_capture(name, self.cfg(), timeout=600 if name == "setup" else 180)
        self.after(0, lambda: self.txt_op.insert("end", "--- %s ---" % name + chr(10) + out + chr(10)))
        self.after(0, lambda: self.log("готово: %s" % name))

    def say_something(self, text=None):
        phrase = text if text is not None else self.ent_say.get().strip()
        if not phrase:
            return
        cfg = self.cfg()
        cfg["_say"] = phrase
        self.set_last("озвучка запущена...", True)
        threading.Thread(target=self._run_say_thread, args=(phrase, cfg), daemon=True).start()

    def _run_say_thread(self, phrase, cfg):
        out = core.run_capture("voice", cfg, timeout=180)
        self.after(0, lambda: self.log("голос: %s (%s)" % (out, phrase[:40])))
        self.after(0, lambda: self.set_last("голос: %s" % out, "озвучено" in out))

    def vsearch(self):
        query = self.ent_q.get().strip()
        if not query:
            return
        cfg = self.cfg()
        cfg["_query"] = query
        self.txt_op.insert("end", "> поиск в памяти: %s" % query + chr(10))
        self.txt_op.see("end")
        threading.Thread(target=self._run_vsearch_thread, args=(query, cfg), daemon=True).start()

    def _run_vsearch_thread(self, query, cfg):
        out = core.run_capture("vsearch", cfg, timeout=120)
        self.after(0, lambda: self.txt_op.insert("end", out + chr(10) + chr(10)))
        self.after(0, lambda: self.set_last("поиск по памяти готов", True))

    # ---------- RAG и каскадная память (волны 5-6) ----------
    def _run_tool(self, name, cfg, timeout=300):
        self.set_last("%s: запущено, вывод на вкладке Оператор" % name, True)
        threading.Thread(target=self._run_tool_thread, args=(name, cfg, timeout), daemon=True).start()

    def _run_tool_thread(self, name, cfg, timeout):
        out = core.run_capture(name, cfg, timeout=timeout)
        self.after(0, lambda: self.txt_op.insert("end", out + chr(10) + chr(10)))
        self.after(0, lambda: self.txt_op.see("end"))
        self.after(0, lambda: self.log("готово: %s" % name))

    def rag_index(self):
        path = simpledialog.askstring(
            "RAG", "Папка с документами для индексации (md, txt, py, csv, pdf...):", parent=self)
        if not path:
            return
        path = path.strip()
        if not os.path.isdir(path):
            self.set_last("папка не найдена: %s" % path, False)
            return
        self._run_tool("ragindex", dict(self.cfg(), _ragpath=path))

    def rag_ask(self):
        q = self.ent_rag.get().strip()
        if not q:
            return
        self.txt_op.insert("end", "> по документам: %s" % q + chr(10))
        self.txt_op.see("end")
        self._run_tool("ragask", dict(self.cfg(), _ragq=q), timeout=240)

    def recall_memory(self):
        q = self.ent_q.get().strip()
        if not q:
            return
        self.txt_op.insert("end", "> recall памяти: %s" % q + chr(10))
        self.txt_op.see("end")
        self._run_tool("recall", dict(self.cfg(), _ragq=q))

    def cascade_compact(self):
        self._run_tool("cascade", self.cfg())

    # ---------- волна 7: агент-инструменты ----------
    def agent_plan(self):
        desc = simpledialog.askstring("Агент", "Что сделать? (описание задачи):", parent=self)
        if not desc:
            return
        self._run_tool("agentplan", dict(self.cfg(), _agentdesc=desc.strip()))

    def agent_list(self):
        self._run_tool("agentlist", self.cfg())

    def agent_run(self):
        tid = simpledialog.askstring("Агент", "Номер задачи (см. «Агент: план» и «Агент: список»):", parent=self)
        if not tid:
            return
        tid = tid.strip()
        cfg = dict(self.cfg(), _agentid=tid)
        self.set_last("агент: сухой прогон...", True)
        threading.Thread(target=self._agent_dry_thread, args=(tid, cfg), daemon=True).start()

    def _agent_dry_thread(self, tid, cfg):
        out = core.run_capture("agentrun", cfg, timeout=120)
        self.after(0, lambda: self._agent_confirm(tid, cfg, out))

    def _agent_confirm(self, tid, cfg, out):
        self.txt_op.insert("end", out + chr(10) + chr(10))
        self.txt_op.see("end")
        if not messagebox.askyesno("Агент", "Применить план задачи №%s по-настоящему?" % tid):
            self.set_last("агент: сухой прогон - ничего не изменено", True)
            return
        threading.Thread(target=self._agent_yes_thread, args=(cfg,), daemon=True).start()

    def _agent_yes_thread(self, cfg):
        out = core.run_capture("agentyes", cfg, timeout=300)
        self.after(0, lambda: self.txt_op.insert("end", out + chr(10) + chr(10)))
        self.after(0, lambda: self.txt_op.see("end"))
        self.after(0, lambda: self.set_last("агент: задача выполнена", True))

    # ---------- волна 8: микрофон и голосовой диалог ----------
    def mic_listen(self):
        self.set_last("слушаю микрофон (до 6 секунд)...", True)
        threading.Thread(target=self._mic_thread, daemon=True).start()

    def _mic_thread(self):
        out = core.run_capture("stt", self.cfg(), timeout=120)
        text = ""
        for line in out.splitlines():
            if line.startswith("RECOGNIZED:"):
                text = line[len("RECOGNIZED:"):].strip()
        self.after(0, lambda: self._mic_done(out, text))

    def _mic_done(self, out, text):
        if text:
            self.ent_op.delete(0, "end")
            self.ent_op.insert(0, text)
            self.set_last("распознано: %s" % text[:60], True)
        else:
            self.txt_op.insert("end", out + chr(10) + chr(10))
            self.txt_op.see("end")
            self.set_last("микрофон: не распознано - детали на вкладке Оператор", False)

    def voice_dialog(self):
        self.set_last("голосовой диалог: говори в микрофон, вывод на вкладке Оператор", True)
        threading.Thread(target=self._run_tool_thread,
                         args=("dialog", self.cfg(), 600), daemon=True).start()

    # ---------- волна 9: проверка знаний ----------
    def run_evals(self):
        self.set_last("проверка знаний запущена, вывод на вкладке Оператор", True)
        threading.Thread(target=self._run_tool_thread,
                         args=("evals", self.cfg(), 600), daemon=True).start()

    # ---------- волны 10-11: модель-тестер, автофакты, сон ----------
    def run_modeltest(self):
        self.set_last("тест модели запущен (5 задач), вывод на вкладке Оператор", True)
        threading.Thread(target=self._run_tool_thread,
                         args=("modeltest", self.cfg(), 900), daemon=True).start()

    def run_autofacts(self):
        default_file = self.cfg().get("chat_log", "")
        path = simpledialog.askstring(
            "Факты из чата",
            "Файл с репликами (лог чата/ТГ, заметки):",
            initialvalue=default_file, parent=self)
        if not path or not path.strip():
            return
        self.set_last("извлекаю факты из %s..." % os.path.basename(path.strip()), True)
        threading.Thread(target=self._run_tool_thread,
                         args=("autofacts", dict(self.cfg(), _facts_file=path.strip()), 300),
                         daemon=True).start()

    def run_sleep(self):
        self.set_last("Анима ложится спать: компакт, сводки, сон...", True)
        threading.Thread(target=self._run_tool_thread,
                         args=("sleep", self.cfg(), 600), daemon=True).start()

    def run_export(self):
        world = simpledialog.askstring("Экспорт мира", "Имя мира (папка в world/playthebook/worlds):", parent=self)
        if not world:
            return
        cfg = self.cfg()
        cfg["_world"] = world.strip()
        self.txt_op.insert("end", "> экспорт мира: %s" % world.strip() + chr(10))
        self.txt_op.see("end")
        threading.Thread(target=self._run_export_thread, args=(world.strip(), cfg), daemon=True).start()

    def _run_export_thread(self, world, cfg):
        out = core.run_capture("export", cfg, timeout=120)
        self.after(0, lambda: self.txt_op.insert("end", out + chr(10) + chr(10)))
        self.after(0, lambda: self.log("экспорт мира %s: %s" % (world, out[:120])))

    def draw_scene(self):
        scene = self.ent_scene.get().strip()
        if not scene:
            return
        cfg = self.cfg()
        cfg["_scene"] = scene
        self.lb_pic.configure(text="Рисуем (до 2 минут; повторная сцена из кэша)...", foreground=MUT)
        threading.Thread(target=self._run_draw_thread, args=(scene, cfg), daemon=True).start()

    def _run_draw_thread(self, scene, cfg):
        out = core.run_capture("draw", cfg, timeout=300)
        self.after(0, lambda: self._draw_done(out))

    def _draw_done(self, out):
        self.txt_pic.insert("end", out + chr(10))
        self.txt_pic.see("end")
        if out.startswith("OK:"):
            path = out[3:].strip()
            core.open_image(path)
            self.lb_pic.configure(text="Готово: %s" % path, foreground=GOOD)
            self.set_last("иллюстрация готова", True)
        else:
            self.lb_pic.configure(text=out, foreground=BAD)
            self.set_last("иллюстрация: отказ", False)

    def run_operator(self):
        phrase = self.ent_op.get().strip()
        if not phrase:
            return
        cfg = self.cfg()
        cfg["_phrase"] = phrase
        self.txt_op.insert("end", "> %s" % phrase + chr(10))
        self.txt_op.see("end")
        self.ent_op.delete(0, "end")
        threading.Thread(target=self._run_op_thread, args=(phrase, cfg), daemon=True).start()

    def _run_op_thread(self, phrase, cfg):
        out = core.run_capture("operator", cfg, timeout=180)
        self.after(0, lambda: self.txt_op.insert("end", out + chr(10) + chr(10)))

    def save_config(self):
        cfg = core.load_config()
        for key, var in self._cfg_vars.items():
            val = var.get().strip()
            if key in ("world_port", "chat_port"):
                try:
                    cfg[key] = int(val)
                except ValueError:
                    pass
            else:
                cfg[key] = val
        cfg["open_browser"] = self.var_browser.get()
        core.save_config(cfg)
        self.log("настройки сохранены")
        self.refresh_status()


def main():
    core.ensure_memory()
    App().mainloop()


if __name__ == "__main__":
    main()
