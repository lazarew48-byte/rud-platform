#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🐾 АНИМА — питомец, который мыслит вашими данными

Продуктовый вид Анимы 2.0: одно окно, живое существо, простые кнопки.
Запуск: все файлы проекта рядом (anima_atlas.py, ono.py, pet_memory.json, Anima*.py),
затем  python pet_gui.py
Полный инженерный центр — python hub_gui.py (кнопка в Настройках).
Правая кнопка мыши — копировать/вставить. Только stdlib. Лицензия MIT.
"""
import io, json, os, re, sys, threading, time, subprocess
import tkinter as tk
from tkinter import ttk, filedialog, scrolledtext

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

BG, PANEL, PANEL2 = "#101420", "#181f2e", "#222b3f"
GOLD, GREEN, YELLOW, RED = "#d4b06a", "#4cd97a", "#f5c542", "#e05555"
GRAY, TXT, DIM, ACT = "#566075", "#dfe4ee", "#8a93a8", "#3a3220"
FONT, FONTB, FONTH, FONTS = ("Courier", 10), ("Courier", 10, "bold"), ("Courier", 14, "bold"), ("Courier", 9)

DEFAULT_CFG = {"memory": "pet_memory.json", "anima_dir": ".", "interval": 15,
               "sources": "sources.txt", "tags": "", "model": "qwen2.5:3b"}

BARS = [("energy", "🍽 Сытость"), ("mood", "😊 Настроение"), ("bond", "💠 Доверие"),
        ("imagination", "🎈 Игривость"), ("stress", "😰 Волнение"), ("cleanliness", "🛁 Свежесть")]

SECTIONS = [("life", "ЖИЗНЬ"), ("feed", "НАКОРМИТЬ"), ("walk", "ПРОГУЛКА"), ("sleep", "СОН"),
            ("ask", "СПРОСИТЬ"), ("care", "ЗАБОТА"), ("helpers", "ПОМОЩНИКИ"), ("operator", "ОПЕРАТОР"),
            ("factory", "ФАБРИКА"), ("settings", "НАСТРОЙКИ")]

KP_CHECKLIST = [
    ("Полные реквизиты сторон (ИП/ООО, ИНН, контакты)",
     ["инн", "огрн", "паспорт", "реквизит"]),
    ("Дата, время начала и окончания мероприятия",
     ["дата мероприятия", "время начала", "время оконч", "начало мероприятия"]),
    ("Место проведения (адрес площадки)",
     ["адрес", "площадка", "место проведения", "зал"]),
    ("Предмет договора: перечень услуг (ведение, DJ, свет)",
     ["предмет", "услуг", "ведение", "диджей", "дж"]),
    ("Стоимость и порядок расчёта",
     ["стоимость", "цена", "руб", "сумма"]),
    ("Предоплата: размер % и срок",
     ["предоплат", "аванс", "задаток"]),
    ("Перенос/отмена и возврат предоплаты",
     ["перенос", "отмен", "возврат", "аннулир"]),
    ("Ответственность сторон за неявку/срыв",
     ["ответственност", "штраф", "неустойка", "срыв"]),
    ("Форс-мажор",
     ["форс-мажор", "форс мажор", "непреодолимой силы", "чрезвычайн"]),
    ("Согласие на фото/видео и публикацию",
     ["фото", "видео", "изображени", "съёмк", "съемк"]),
    ("Персональные данные гостей",
     ["персональных данных", "152-фз", "152 фз", "пдн"]),
    ("Технические требования (звук, микрофоны, питание)",
     ["звук", "микрофон", "оборудован", "питание", "розетк"]),
    ("Подписи сторон и дата договора",
     ["подпис", "дата договора"]),
    ("Приложения (сценарий, тайминг) — часть договора",
     ["приложен", "сценарий", "тайминг", "программа"]),
]

KP_TEMPLATES = {
    "бриф клиента": """БРИФ КЛИЕНТА — «Креативный праздник»
Дата мероприятия: [дата]
Время: начало [..:..] / окончание [..:..]
Площадка: [название, адрес, есть ли звук/свет]
Повод: [свадьба / юбилей / корпоратив / выпускной / НГ]
Число гостей: [..], возрастной состав: [..]
Бюджет (ориентир): [..]
Что уже есть у клиента: [DJ/фотограф/ведомый свет...]
Пожелания по стилю: [..]
СТОП-ЛИСТ (чего не будет): [пошлые конкурсы и т.п.]
Контакт заказчика: [имя, телефон, telegram]
Как передать: этот текст вставить в переписку и заполнить вместе с клиентом.""",
    "тайминг мероприятия": """ТАЙМИНГ МЕРОПРИЯТИЯ
[17:00] приезд команды, проверка звука и света
[17:30] встреча гостей, welcome-зона
[18:00] начало программы, представление команды
[18:20] поздравительный блок, тост
[19:00] интерактив 1 ([название])
[19:30] горячее, пауза
[20:00] интерактив 2 ([название])
[20:40] танцевальный блок (DJ)
[21:20] финал: торт, финальная сцена
[21:45] разъезд гостей, разбор оборудования
Замечания площадки: [..]""",
    "план подготовки (календарь)": """ПЛАН ПОДГОТОВКИ
За 30 дней: концепция согласована, дата забронирована, предоплата получена
За 21 день: площадка подтверждена, подрядчики (DJ/свет/фото) подтверждены
За 14 дней: сценарий первый вариант отправлен клиенту
За 7 дней: правки внесены, тайминг утверждён, райдер площадки согласован
За 3 дня: трек-лист и entrances получены, список гостей проверен
За 1 день: сборка команды, контрольная связка по таймингу
День Х: приезд за 30-45 минут до гостей, проверка звука/света/микрофонов""",
    "технический райдер": """ТЕХНИЧЕСКИЙ РАЙДЕР (шаблон)
Площадка: [название]
Звук: [своя акустика / звук площадки], мощность достаточна на [N] гостей
Микрофоны: [радио-петличка / радиосистема x1 / гарнитура]
Свет: [свет площадки / наш светорежиссёр с комплектом]
Питание: минимум [N] розеток на сцене/стойке DJ
Затемнение: [нужно/не нужно для шоу-номеров]
Доступ команды: время входа [..], парковка [..]
Ответственный от площадки: [имя, телефон]""",
    "запрос плейлиста": """ЗАПРОС ПЛЕЙЛИСТА У КЛИЕНТА
1. Три трека, под которые вы хотите войти в зал: [1][2][3]
2. Первый танец: [трек] (полная/урезанная версия?)
3. Запреты: артисты или жанры, которых НЕ должно звучать: [..]
4. Обязательные «золотые» треки поколения родителей: [..]
5. Момент торта: [трек]
6. Финал вечера: [трек]
Отправить DJ не позднее, чем за 3 дня.""",
}

SECTION_INFO = {
    "life": ("🐾 ЖИЗНЬ", "Здесь живёт Анима. Кормите её текстами и папками, отправляйте гулять за новостями, "
                         "укладывайте спать и спрашивайте о том, что она знает. Остальное она делает сама."),
    "feed": ("🍽 НАКОРМИТЬ", "Аниму можно кормить папкой, архивом, отдельными файлами почти любых форматов "
                              "(docx, epub, odt, html, pdf, txt и другие — текст извлекается автоматически) "
                              "или просто текстом. Галочка «осмыслить» просит нейронку сделать конспект и "
                              "связать его мостом с прочитанным — конспект попадает в сны."),
    "walk": ("🌐 ПРОГУЛКА", "Прогулка — поход в интернет за свежими знаниями: Wikipedia и новости по вашим темам. "
                             "«Гулять сейчас» — одна прогулка; «Гулять сама» — питомец гуляет каждые N минут "
                             "и после каждой прогулки видит сон. Темы задаются в Настройках."),
    "sleep": ("🌙 СОН", "Во сне Анима вспоминает услышанное и находит связи. Тема сна — что-то важное для вас сейчас. "
                         "Пустая тема — грезит по своим связям. После сна сон остаётся в памяти навсегда."),
    "ask": ("💬 СПРОСИТЬ", "Задайте вопрос — Анима ответит только тем, что действительно знает: из вашей папки проекта "
                            "и своей памяти. Ничего не придумывает: если не знает — честно скажет."),
    "care": ("❤ ЗАБОТА", "Погладить, умыть, сделать копию памяти, посмотреть прошлые сны. Забота — часть жизни питомца: "
                          "настроение влияет на то, какие сны ей снятся."),
            "helpers": ("🧩 ПОМОЩНИКИ", "Помощники растут вместе с Анимой: «Обновить знания» берёт свежий снимок её памяти "
                                 "и пересобирает пакет зоны; «Спросить» ищет по всей памяти Анимы; «Отсоединить» "
                                 "экспортирует самостоятельного помощника helper_<имя>.py с окном: вопросы по знаниям, "
                                 "проверка документов (docx/pdf/txt/html) по вшитому чек-листу договора и готовые шаблоны "
                                 "брифов и таймингов. python helper_<имя>.py --q «вопрос» — ответ в консоль; "
                                 "--check файл — проверка документа в консоль."),
    "operator": ("⚙ ОПЕРАТОР", "Мост-исполнитель: говорите Аниме обычными фразами — она сама исследует тему, "
                              "укладывает себя спать, проверяет память доктором, делает копии. Действия только из "
                              "белого списка безопасных команд: свободных команд shell нет, всё предпросмотрено кодом."),
    "factory": ("🏭 ФАБРИКА АГЕНТОВ", "Сфера → профессиональный агент: выберите профиль или впишите свою тему. "
                                "Анима накормится знаниями (Википедия + то, что уже в её памяти) и выпустит "
                                "самостоятельного помощника helper_<имя>.py, который шарит в этой сфере. "
                                "Чтобы агент был профессиональнее — накормите Аниму и своими файлами по сфере "
                                "(раздел НАКОРМИТЬ) перед выпуском."),
    "settings": ("⚙ НАСТРОЙКИ", "Путь памяти, темы прогулок (sources.txt), как часто гулять, какая модель отвечает. "
                                 "Здесь же — полный инженерный центр (hub_gui.py) для тонкой настройки."),
}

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


def ollama_cached():
    with _OLLAMA_LOCK:
        if time.time() - _OLLAMA["t"] > 30:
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
                cfg = dict(DEFAULT_CFG); cfg.update(d); return cfg
        except Exception:
            pass
    return dict(DEFAULT_CFG)


def cfg_save(cfg):
    json.dump(cfg, open(CFG_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def mempath(cfg):
    m = cfg["memory"]
    return m if os.path.isabs(m) else os.path.join(HERE, m)


def mood_word(mood):
    if mood >= 80: return "сияет"
    if mood >= 55: return "доволен"
    if mood >= 30: return "тих"
    if mood >= 12: return "грустит"
    return "тоскует"


def status_dots(cfg):
    st = {}
    mp = mempath(cfg)
    if not os.path.exists(mp):
        st["Дом"] = (RED, "нет памяти"); st["Память"] = (RED, "пусто")
    else:
        mem = load_mem_cached(mp)
        st["Дом"] = (GREEN, "дом в порядке")
        st["Память"] = (GREEN, "%d фактов" % len((mem or {}).get("facts", [])))
    sp = os.path.join(HERE, cfg["sources"])
    st["Прогулка"] = (GREEN if os.path.exists(sp) else YELLOW, "готова" if os.path.exists(sp) else "нужен sources.txt")
    adir = os.path.join(HERE, "agents")
    names = sorted(os.listdir(adir)) if os.path.isdir(adir) else []
    st["Помощники"] = (GREEN if names else GRAY, ", ".join(names[:2]) or "пока никого")
    return st


def apply_theme(root):
    """Единая тёмная тема ttk: поля ввода, счётчики и галочки в стиле остального окна."""
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass
    style.configure("TEntry", fieldbackground=PANEL2, foreground=TXT, insertcolor=GOLD, borderwidth=0, padding=3)
    style.configure("TSpinbox", fieldbackground=PANEL2, foreground=TXT, insertcolor=GOLD, arrowcolor=GOLD, borderwidth=0)
    style.configure("TLabel", background=PANEL, foreground=TXT)
    style.configure("TCheckbutton", background=PANEL, foreground=TXT, focuscolor=GOLD)
    style.map("TCheckbutton", background=[("active", PANEL)], foreground=[("active", GOLD)])


PROFILES = [
    ("ивент", "организация праздников", "свадьба,корпоратив,диджей,тайминг"),
    ("python", "язык python", "функции,классы,исключения,модули"),
    ("право", "гражданское право", "договор,сделка,ответственность,иски"),
    ("налоги ИП", "налоги", "ип,усн,взносы,декларация"),
    ("нейросети", "нейросеть", "машинное обучение,трансформер,обучение"),
    ("маркетинг", "маркетинг", "позиционирование,реклама,воронка"),
    ("кулинария", "кулинария", "рецепты,техника,ингредиенты"),
    ("здоровье", "здоровье", "питание,сон,физическая активность"),
]


class PetApp:
    def __init__(self, root):
        self.root = root
        root.title("🐾 Анима — питомец, который мыслит вашими данными")
        root.configure(bg=BG)
        root.geometry("980x760")
        self.cfg = cfg_load()
        O.MODEL = self.cfg["model"]
        self.frames = {}
        self.cur = None
        self.walk_stop = threading.Event()
        self.walk_thread = None
        self.sleeping_until = 0
        self.build_main()
        self.draw_pet()
        self.update_bars()
        threading.Thread(target=self._status_loop, daemon=True).start()
        self._blink()
        self._hotkeys()
        root.after(300, lambda: self.show_section("life"))

    def _hotkeys(self):
        r = self.root
        for i in range(10):
            r.bind("<Control-Key-%d>" % i, self._jump)
        r.bind("<Control-k>", lambda e: self.show_section("feed"))
        r.bind("<Control-f>", lambda e: self.show_section("feed"))
        r.bind("<Control-o>", lambda e: self.show_section("operator"))
        r.bind("<F5>", lambda e: self.show_section(self.cur) if self.cur else None)

    def _jump(self, ev):
        try:
            idx = 9 if ev.keysym == "0" else int(ev.keysym)
        except ValueError:
            return None
        keys = [k for k, _ in SECTIONS]
        if 0 <= idx - 1 < len(keys):
            self.show_section(keys[idx - 1])
            return "break"
        return None


    def _status_loop(self):
        while True:
            try:
                self.root.after(0, self.update_bars)
            except Exception:
                pass
            time.sleep(6)

    def build_main(self):
        tk.Frame(self.root, bg=GOLD, height=3).pack(fill="x")
        top = tk.Frame(self.root, bg=PANEL)
        top.pack(fill="x")
        tk.Label(top, text="🐾 АНИМА", font=FONTH, bg=PANEL, fg=GOLD).pack(side="left", padx=12, pady=6)
        tk.Label(top, text="питомец, который мыслит вашими данными", font=FONTS, bg=PANEL, fg=DIM).pack(side="left")

        body = tk.Frame(self.root, bg=BG)
        body.pack(fill="x", padx=10, pady=(6, 0))

        left = tk.Frame(body, bg=PANEL, padx=10, pady=8)
        left.pack(side="left", fill="y")
        self.pet_canvas = tk.Canvas(left, width=170, height=150, bg=PANEL, highlightthickness=0)
        self.pet_canvas.pack()
        self.mood_lbl = tk.Label(left, text="", font=FONTB, bg=PANEL, fg=GOLD)
        self.mood_lbl.pack()
        self.bars = {}
        for key, label in BARS:
            fr = tk.Frame(left, bg=PANEL)
            fr.pack(fill="x", pady=1)
            tk.Label(fr, text=label, font=FONTS, bg=PANEL, fg=TXT, width=13, anchor="w").pack(side="left")
            self.bars[key] = tk.Canvas(fr, width=100, height=10, bg=PANEL2, highlightthickness=0)
            self.bars[key].pack(side="left")

        right = tk.Frame(body, bg=BG)
        right.pack(side="left", fill="both", expand=True)
        tk.Label(right, text="◆ ДОМ АНИМЫ", font=FONTB, bg=BG, fg=GOLD).pack(anchor="w", padx=4)
        self.dot_lbls = {}
        grid = tk.Frame(right, bg=BG)
        grid.pack(anchor="w", padx=4)
        for i, name in enumerate(("Дом", "Прогулка", "Память", "Помощники")):
            cell = tk.Frame(grid, bg=PANEL, padx=6, pady=3)
            cell.grid(row=0, column=i, padx=3, pady=3, sticky="w")
            dot = tk.Canvas(cell, width=11, height=11, bg=PANEL, highlightthickness=0)
            dot.pack(side="left")
            lbl = tk.Label(cell, text=name, font=FONTS, bg=PANEL, fg=TXT)
            lbl.pack(side="left", padx=(4, 0))
            val = tk.Label(cell, text="", font=FONTS, bg=PANEL, fg=DIM)
            val.pack(side="left", padx=(6, 0))
            self.dot_lbls[name] = (dot, lbl, val)

        self.center = tk.Frame(self.root, bg=BG)
        self.center.pack(fill="both", expand=True, padx=10, pady=4)

        bar = tk.Frame(self.root, bg=PANEL)
        bar.pack(fill="x", padx=10)
        self.secbtn = {}
        for key, title in SECTIONS:
            b = tk.Button(bar, text=title, command=lambda k=key: self.show_section(k),
                          bg=PANEL2, fg=TXT, font=FONTS, relief="flat", padx=8, pady=2)
            b.pack(side="left", padx=2, pady=4)
            self.secbtn[key] = b
            b.bind("<Enter>", lambda e, b=b: b.configure(
                bg=(ACT if self.secbtn.get(self.cur) is b else "#2e3a55")))
            b.bind("<Leave>", lambda e, b=b: b.configure(
                bg=(ACT if self.secbtn.get(self.cur) is b else PANEL2)))
        tk.Frame(bar, bg=PANEL).pack(side="left", expand=True)
        tk.Label(bar, text="Ctrl+1…0 — разделы", font=FONTS, bg=PANEL, fg=GRAY).pack(side="right", padx=6)
        self.evline = tk.Label(self.root, text="готово", font=FONTS, bg=BG, fg=DIM, anchor="w", justify="left")
        self.evline.pack(fill="x", padx=12, pady=(2, 6))
        tk.Label(self.root, text="клавиши: Ctrl+1…0 разделы · Ctrl+K накормить · Ctrl+O оператор · F5 обновить раздел",
                 font=FONTS, bg=BG, fg=GRAY, anchor="w").pack(fill="x", padx=12, pady=(0, 2))

    def draw_pet(self):
        c = self.pet_canvas
        c.delete("all")
        mem = load_mem_cached(mempath(self.cfg))
        s = (mem or {}).get("state", {})
        mood = float(s.get("mood", 50))
        stress = float(s.get("stress", 0))
        sleeping = time.time() < self.sleeping_until
        body_c = "#2a3450" if not sleeping else "#232c44"
        if mood < 30:
            body_c = "#3a2c40"
        if stress > 60:
            body_c = "#402a2e"
        c.create_oval(25, 28, 145, 148, fill=body_c, outline=GOLD, width=2)
        c.create_oval(45, 10, 125, 46, fill=body_c, outline=GOLD, width=2)
        ex = (62, 108)
        ey = 26
        if sleeping:
            for x in ex:
                c.create_arc(x - 9, ey - 5, x + 9, ey + 7, start=180, extent=180, style="arc", outline=GOLD, width=2)
            c.create_text(85, 12, text="zZz", font=FONTS, fill=GOLD)
        else:
            for x in ex:
                c.create_oval(x - 7, ey - 7, x + 7, ey + 7, fill=GOLD, outline="#2a2416", width=1)
                c.create_oval(x - 3, ey - 4, x + 1, ey, fill="#fffbe8", outline="")
            if mood >= 55:
                c.create_arc(72, 30, 98, 44, start=200, extent=140, style="arc", outline=GOLD, width=2)
            elif mood >= 30:
                c.create_line(76, 38, 94, 38, fill=GOLD, width=2)
            else:
                c.create_arc(72, 40, 98, 28, start=20, extent=140, style="arc", outline=GOLD, width=2)
            if stress > 50:
                c.create_text(150, 20, text="!", font=("Courier", 13, "bold"), fill=RED)
        c.create_line(85, 10, 85, 0, fill=GOLD, width=2)
        c.create_oval(82, 0, 88, 6, fill=GREEN if mood >= 55 else YELLOW, outline="")
        self.mood_lbl.configure(text="Анима %s" % mood_word(mood))

    def _blink(self):
        if time.time() >= self.sleeping_until:
            self.draw_pet()
        self.root.after(3600, self._blink)

    def update_bars(self):
        mem = load_mem_cached(mempath(self.cfg))
        s = (mem or {}).get("state", {})
        for key, _label in BARS:
            val = float(s.get(key, 0))
            c = self.bars[key]
            c.delete("all")
            c.create_rectangle(0, 0, 100, 10, fill=PANEL2, outline="")
            if key == "stress":
                col = GREEN if val < 20 else (YELLOW if val < 60 else RED)
            else:
                col = GREEN if val >= 30 else (YELLOW if val >= 10 else RED)
            c.create_rectangle(0, 0, max(2, 100 * min(100.0, val) / 100.0), 10, fill=col, outline="")
            c.create_text(96, 5, anchor="e", text="%d" % val, font=("Courier", 8), fill="#0d1017")
        self.draw_pet()
        st = status_dots(self.cfg)
        for name, (col, info) in st.items():
            dot, _lbl, val = self.dot_lbls[name]
            dot.delete("all")
            dot.create_oval(1, 1, 10, 10, fill=col, outline="")
            val.configure(text=info[:20])
        if self.cur == "life" and hasattr(self, "out"):
            self._out_set(self.out, self.life_text())

    def _bind_clip(self, w):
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

    def _event(self, msg):
        self.evline.configure(text="[%s] %s" % (time.strftime("%H:%M:%S"), msg))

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
            self.root.after(0, lambda: self._out_add(text))
        threading.Thread(target=run, daemon=True).start()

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
        self._event(SECTION_INFO[key][0])

    def _build_section(self, key):
        fr = tk.Frame(self.center, bg=BG)
        title, desc = SECTION_INFO[key]
        tk.Label(fr, text=title, font=FONTB, bg=BG, fg=GOLD, anchor="w").pack(fill="x")
        tk.Label(fr, text=desc, font=FONTS, bg=BG, fg=DIM, justify="left", wraplength=880).pack(fill="x")
        ctrl = tk.Frame(fr, bg=PANEL)
        ctrl.pack(fill="x", pady=3)
        self.out = self.make_out(fr)
        getattr(self, "build_" + key)(ctrl)
        return fr

    def make_out(self, parent):
        t = scrolledtext.ScrolledText(parent, height=12, font=FONTS, bg="#0d1017", fg=TXT,
                                      wrap="word", state="disabled", relief="flat")
        t.pack(fill="both", expand=True, pady=(3, 0))
        self._bind_clip(t)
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

    def life_text(self):
        mem = load_mem_cached(mempath(self.cfg))
        if not mem:
            return "🏠 Анимы пока нет.\nНажмите ⚙ НАСТРОЙКИ и укажите память (pet_memory.json)."
        s = mem["state"]
        return ("🐾 Анима %s.\n\n"
                "фактов: %d\nснов: %d (принято %d, отвергнуто %d)\nсвязей: %d\nходов: %d\n"
                "сытость %s · настроение %s · доверие %s\n\n"
                "Чем больше вы её кормите и чем чаще она гуляет, тем интереснее её сны.\n"
                "Она узнаёт вас по памяти — не по логину." % (
                    mood_word(float(s.get("mood", 50))),
                    s.get("facts_count", 0), len(mem.get("dream_log", [])),
                    s.get("accepted_dreams", 0), s.get("rejected_dreams", 0),
                    len(mem.get("bridges", {})), s.get("turns", 0),
                    s.get("energy", "?"), s.get("mood", "?"), s.get("bond", "?")))

    def build_life(self, ctrl):
        self._out_set(self.out, self.life_text())

    # ---------- извлечение текста из любых файлов (stdlib-only) ----------
    @staticmethod
    def _strip_tags(data):
        txt = data.decode("utf-8", "ignore") if isinstance(data, bytes) else data
        txt = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", txt)
        txt = re.sub(r"(?s)<[^>]+>", " ", txt)
        txt = re.sub(r"\s+", " ", txt)
        try:
            import html as _h
            txt = _h.unescape(txt)
        except Exception:
            pass
        return txt.strip()

    @staticmethod
    def _pdf_text(path):
        """Базовое извлечение текста из PDF без библиотек: строки (…) в операторах Tj/TJ,
        потоки при необходимости распаковываются; если потоков нет — прямые BT..ET."""
        try:
            import zlib
            data = open(path, "rb").read()
            out = []
            for m in re.finditer(rb"stream\r?\n(.*?)endstream", data, re.S):
                raw = m.group(1)
                try:
                    s = zlib.decompress(raw)
                except Exception:
                    s = raw
                if b"Tj" not in s and b"TJ" not in s and b"BT" not in s:
                    continue
                for t in re.findall(rb"\((.*?)\)", s):
                    out.append(t.decode("latin-1", "ignore"))
            if not out:
                for seg in re.finditer(rb"BT(.*?)ET", data, re.S):
                    for t in re.findall(rb"\((.*?)\)", seg.group(1)):
                        out.append(t.decode("latin-1", "ignore"))
            txt = " ".join(out)
            txt = re.sub(r"\\([()\\])", r"\1", txt)
            return txt.strip()
        except Exception:
            return ""

    @classmethod
    def extract_text(cls, path):
        """Текст из файла почти любого формата. Возвращает (текст, заметка)."""
        ext = os.path.splitext(path)[1].lower()
        try:
            if ext in (".docx",):
                import zipfile
                with zipfile.ZipFile(path) as z:
                    xml = z.read("word/document.xml")
                return cls._strip_tags(xml), "docx"
            if ext in (".odt", ".ods", ".odp"):
                import zipfile
                with zipfile.ZipFile(path) as z:
                    xml = z.read("content.xml")
                return cls._strip_tags(xml), "opendocument"
            if ext in (".epub",):
                import zipfile
                parts = []
                with zipfile.ZipFile(path) as z:
                    for n in z.namelist():
                        if n.lower().endswith((".xhtml", ".html", ".htm")):
                            parts.append(cls._strip_tags(z.read(n)))
                return " ".join(parts).strip(), "epub"
            if ext in (".pdf",):
                t = cls._pdf_text(path)
                if t:
                    return t, "pdf"
                return "", "pdf: текст не извлёкся (возможно, скан — распознавание нужно отдельно)"
            if ext in (".html", ".htm", ".xml"):
                return cls._strip_tags(open(path, "rb").read()), ext[1:]
            for enc in ("utf-8", "cp1251", "latin-1"):
                try:
                    return open(path, encoding=enc).read(), ext[1:] or "txt"
                except UnicodeDecodeError:
                    continue
            return "", "не удалось прочитать как текст"
        except Exception as e:
            return "", "ошибка чтения: %s" % e

    # ---------- кормление файлами + осмысление ----------
    def _feed_files(self, understand):
        paths = filedialog.askopenfilenames(
            title="Выберите файлы — Анима запомнит их",
            filetypes=[("Информационные файлы", "*.txt *.md *.docx *.epub *.odt *.pdf *.html *.htm *.xml *.json *.csv *.log"),
                       ("Все файлы", "*.*")])
        if not paths:
            return
        zd = os.path.join(HERE, "ono_zone")
        os.makedirs(zd, exist_ok=True)
        fed = []
        for p in paths:
            text, note = self.extract_text(p)
            if not text:
                print("[!] %s: %s" % (os.path.basename(p), note))
                continue
            text = text[:12000]
            safe = re.sub(r"[^a-zA-Zа-яА-ЯёЁ0-9_.-]", "_", os.path.basename(p))
            out = os.path.join(zd, safe + ".txt")
            with open(out, "w", encoding="utf-8") as f:
                f.write(text)
            fed.append((os.path.basename(p), out, text))
            print("[+] %s (%s): %d символов — скормлю" % (os.path.basename(p), note, len(text)))
        if not fed:
            return
        O.cmd_zone(type("Args", (), {"memory": mempath(self.cfg), "path": zd, "feed": True, "max_files": 30})())
        self._last_fed = fed
        if understand:
            self._digest()

    def _digest(self):
        """Осмысление: конспект последнего кормления нейронкой + мосты к прочитанному + сон."""
        if not getattr(self, "_last_fed", None):
            print("[!] сначала покормите файлом"); return
        name, path, text = self._last_fed[-1]
        if not O.ollama_alive():
            print("[*] нейронка не запущена — Анима запомнила, конспект сделает позже")
            print("    (запустите Ollama и повторите осмысление позже)")
            return
        print("[*] осмысление %s (модель %s)..." % (name, O.MODEL))
        digest = O.ollama_say(
            "Ты — Анима. Сделай краткий конспект по-русски (до 8 пунктов, только факты из текста):\n\n"
            + text[:6000])
        if not digest:
            print("[!] модель не ответила"); return
        mp = mempath(self.cfg)
        digest = digest[:2000]
        fact = O.new_fact(digest, "осмысление/" + name, extra_tag="конспект")
        O.feed_facts(mp, [fact])
        mem = A.load_memory(mp)
        did = max(f["id"] for f in mem.get("facts", []))
        src_ids = [f["id"] for f in sorted(mem.get("facts", []), key=lambda f: f["id"])
                   if name in f.get("source", "")][-3:]
        for sid in src_ids:
            mem.setdefault("bridges", {})["%d-%d" % (did, sid)] = "конспект"
        gw = mem.setdefault("guided_weights", {})
        gw["конспект"] = min(10.0, gw.get("конспект", 0) + 0.5)
        A.save_memory(mp, mem)
        print("[+] конспект записан (#%d), мостов к прочитанному: %d" % (did, len(src_ids)))
        try:
            anima_file = None
            adir = os.path.join(HERE, self.cfg["anima_dir"])
            for nm in sorted(os.listdir(adir)):
                if re.match(r"Anima.*\.py$", nm) and "backup" not in nm.lower() and "atlas" not in nm.lower():
                    anima_file = os.path.join(adir, nm)
                    break
            if anima_file:
                mod, _ = A.load_anima_module(anima_file)
                if mod:
                    agent = mod.PetAgent(memory_path=mp)
                    agent.state["mode"] = "seer"
                    agent.state["mode_turns"] = max(2, agent.state.get("mode_turns", 0))
                    agent.dream(topic="конспект")
                    if hasattr(agent, "save"):
                        agent.save()
                    print("[+] сон о прочитанном записан")
        except Exception as e:
            print("[!] сон не сложился: %s" % e)
        self.root.after(0, lambda: self._nap_anim(4))

    def build_feed(self, ctrl):
        tk.Button(ctrl, text="📁 Выбрать папку", command=lambda: self._run_bg(self._feed_dir),
                  bg=PANEL2, fg=GOLD, font=FONTB, relief="flat").pack(side="left")
        tk.Button(ctrl, text="📦 Выбрать архив", command=lambda: self._run_bg(self._feed_zip),
                  bg=PANEL2, fg=TXT, relief="flat").pack(side="left", padx=4)
        self.understand = tk.BooleanVar(value=True)
        tk.Button(ctrl, text="📄 Выбрать файлы (docx, epub, pdf, html...)",
                  command=lambda: self._run_bg(self._feed_files, self.understand.get()),
                  bg=PANEL2, fg=GOLD, font=FONTB, relief="flat").pack(side="left")
        ttk.Checkbutton(ctrl, text="осмыслить нейронкой (конспект + мосты в сны)",
                        variable=self.understand).pack(side="left", padx=6)
        r2 = tk.Frame(self.center, bg=PANEL)
        r2.pack(fill="x", pady=3)
        txt = tk.StringVar()
        ttk.Label(r2, text="или дать текст:").pack(side="left")
        self.ent(r2, textvariable=txt, width=40).pack(side="left", padx=4)
        tk.Button(r2, text="🍽 Запомнить", command=lambda: self._run_bg(self._feed_text, txt.get().strip()),
                  bg=PANEL2, fg=GOLD, font=FONTB, relief="flat").pack(side="left")
        tk.Label(r2, text="  например: «Я больше всего люблю дождь в ноябре»",
                 font=FONTS, bg=PANEL, fg=GRAY).pack(side="left")

    def _feed_dir(self):
        path = filedialog.askdirectory(title="Выберите папку — Анима запомнит её")
        if not path:
            return
        O.cmd_zone(type("Args", (), {"memory": mempath(self.cfg), "path": path, "feed": True, "max_files": 30})())

    def _feed_zip(self):
        z = filedialog.askopenfilename(title="Выберите архив проекта",
                                       filetypes=[("Архивы", "*.zip"), ("Все файлы", "*.*")])
        if not z:
            return
        A.cmd_zip(type("Args", (), {"memory": mempath(self.cfg), "action": "feed", "zpath": z, "max_files": 30})())

    def _feed_text(self, text):
        if not text:
            print("(пусто — нечего запоминать)"); return
        zd = os.path.join(HERE, "ono_zone")
        os.makedirs(zd, exist_ok=True)
        fn = os.path.join(zd, "хозяин_%d.txt" % int(time.time()))
        with open(fn, "w", encoding="utf-8") as f:
            f.write(text)
        O.cmd_zone(type("Args", (), {"memory": mempath(self.cfg), "path": zd, "feed": True, "max_files": 30})())

    def build_walk(self, ctrl):
        tags = tk.StringVar(value=self.cfg["tags"])
        ttk.Label(ctrl, text="темы прогулки:").pack(side="left")
        self.ent(ctrl, textvariable=tags, width=28).pack(side="left", padx=4)
        tk.Button(ctrl, text="🌐 Гулять сейчас", command=lambda: self._run_bg(self._walk_once, tags.get()),
                  bg=PANEL2, fg=GOLD, font=FONTB, relief="flat").pack(side="left", padx=4)
        self.walk_lbl = tk.Label(ctrl, text="⚪ не гуляет", font=FONTB, bg=PANEL, fg=GRAY)
        self.walk_lbl.pack(side="left", padx=10)
        tk.Button(ctrl, text="🔁 Гулять сама", command=self._walk_start,
                  bg=PANEL2, fg=GOLD, font=FONTB, relief="flat").pack(side="left")
        tk.Button(ctrl, text="⏹ Домой", command=self.walk_stop.set,
                  bg=PANEL2, fg=RED, relief="flat").pack(side="left", padx=3)
        tk.Label(ctrl, text="  (каждые %d мин)" % self.cfg["interval"], font=FONTS, bg=PANEL, fg=GRAY).pack(side="left")

    def _ensure_sources(self):
        sp = os.path.join(HERE, self.cfg["sources"])
        if not os.path.exists(sp):
            with open(sp, "w", encoding="utf-8") as f:
                f.write("# строки: URL страницы или RSS-лента; строки с # — комментарии\n"
                        "https://nplus1.ru/rss\n"
                        "https://habr.com/ru/rss/news/?fl=ru\n"
                        "https://lenta.ru/rss\n")
            print("[+] создан sources.txt с примерами источников")
        return sp

    def _walk_once(self, tags):
        sp = self._ensure_sources()
        if self.cfg.get("tags"):
            tags = tags or self.cfg["tags"]
        O.cmd_daemon(type("Args", (), {"memory": mempath(self.cfg), "sources": sp, "interval": self.cfg["interval"],
                                       "limit": 8, "feed": True, "tags": tags, "dream": 1, "once": True})())

    def _walk_loop(self):
        while not self.walk_stop.is_set():
            try:
                self._walk_once(self.cfg["tags"])
            except Exception as e:
                print("[прогулка] ошибка: %s" % e)
            for _ in range(self.cfg["interval"] * 60):
                if self.walk_stop.is_set():
                    break
                time.sleep(1)

    def _walk_start(self):
        if self.walk_thread and self.walk_thread.is_alive():
            return
        self.walk_stop.clear()
        self.walk_thread = threading.Thread(target=self._walk_loop, daemon=True)
        self.walk_thread.start()
        if hasattr(self, "walk_lbl"):
            self.walk_lbl.configure(text="🟢 гуляет", fg=GREEN)
        self._event("прогулка началась: каждые %d мин" % self.cfg["interval"])

    def build_sleep(self, ctrl):
        topic = tk.StringVar()
        ttk.Label(ctrl, text="тема сна:").pack(side="left")
        self.ent(ctrl, textvariable=topic, width=24).pack(side="left", padx=4)
        n = tk.IntVar(value=1)
        self.spin(ctrl, from_=1, to=10, textvariable=n, width=3).pack(side="left")
        pure = tk.BooleanVar(value=False)
        ttk.Checkbutton(ctrl, text="не считать мои пометки", variable=pure).pack(side="left", padx=4)
        tk.Button(ctrl, text="🌙 Уложить спать",
                  command=lambda: self._run_bg(self._sleep_job, int(n.get()), topic.get().strip() or None, pure.get()),
                  bg="#2c2413", fg=GOLD, font=FONTB, relief="flat").pack(side="left", padx=8)
        tk.Label(ctrl, text="  приснившееся появится ниже", font=FONTS, bg=PANEL, fg=GRAY).pack(side="left")

    def _sleep_job(self, n, topic, pure):
        mp = mempath(self.cfg)
        adir = os.path.join(HERE, self.cfg["anima_dir"])
        print("=== СОН: n=%d тема=%s ===" % (n, topic or "(свои связи)"))
        work = mp
        tmp = None
        if pure:
            tmp = os.path.join(HERE, "_pet_pure_%d" % int(time.time()))
            os.makedirs(tmp, exist_ok=True)
            work = os.path.join(tmp, "pet_memory.json")
            mem = A.load_memory(mp)
            lp = os.path.join(os.path.dirname(mp) or HERE, "anima_links.json")
            if os.path.exists(lp):
                links = json.load(open(lp, encoding="utf-8"))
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
                print("[!] не найден Anima*.py в %s" % adir)
                return
            mod, _ = A.load_anima_module(anima_file)
            if mod is None:
                print("[!] не удалось импортировать Аниму")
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
            print("[+] сон записан в память")
        self.root.after(0, lambda: self._nap_anim(4))

    def _nap_anim(self, sec):
        self.sleeping_until = time.time() + sec
        self.draw_pet()
        self.root.after(sec * 1000, self.draw_pet)

    def build_ask(self, ctrl):
        q = tk.StringVar()
        ttk.Label(ctrl, text="вопрос:").pack(side="left")
        self.ent(ctrl, textvariable=q, width=50).pack(side="left", padx=4)
        tk.Button(ctrl, text="💬 Спросить", command=lambda: self._run_bg(self._ask_job, q.get().strip()),
                  bg=PANEL2, fg=GOLD, font=FONTB, relief="flat").pack(side="left")

    def _ask_job(self, q):
        if not q:
            print("(пусто)"); return
        zp = os.path.join(HERE, "ono_zone.json")
        if os.path.exists(zp):
            try:
                z = json.load(open(zp, encoding="utf-8"))
                if os.path.isdir(z.get("path", "")):
                    print("[спросить зону проекта]")
                    O.cmd_ask(type("Args", (), {"memory": mempath(self.cfg), "path": z["path"], "question": q})())
                    return
            except Exception:
                pass
        if V is not None:
            vp = os.path.join(os.path.dirname(mempath(self.cfg)) or HERE, "pet_memory_vec.json")
            if os.path.exists(vp):
                print("[спросить память — по смыслу]")
                V.cmd_search(type("Args", (), {"memory": mempath(self.cfg), "query": q, "top": 8})())
                return
        print("[!] Анима пока не знает ничего по теме. Накормите её (раздел НАКОРМИТЬ) — и спрашивайте снова.")

    def build_care(self, ctrl):
        tk.Button(ctrl, text="🤲 Погладить", command=lambda: self._run_bg(self._stroke),
                  bg=PANEL2, fg=GOLD, font=FONTB, relief="flat").pack(side="left")
        tk.Button(ctrl, text="🛁 Умыть", command=lambda: self._run_bg(self._wash),
                  bg=PANEL2, fg=TXT, relief="flat").pack(side="left", padx=3)
        tk.Button(ctrl, text="💾 Копия памяти", command=lambda: self._run_bg(self._backup),
                  bg=PANEL2, fg=TXT, relief="flat").pack(side="left", padx=3)
        tk.Button(ctrl, text="📜 Прошлые сны", command=lambda: self._run_bg(self._show_dreams),
                  bg=PANEL2, fg=TXT, relief="flat").pack(side="left", padx=3)

    def _touch(self, key, amount):
        mp = mempath(self.cfg)
        mem = A.load_memory(mp)
        if not mem:
            print("[!] памяти нет"); return
        s = mem["state"]
        s[key] = min(100, int(s.get(key, 0)) + amount)
        A.save_memory(mp, mem)
        self.root.after(0, lambda: self.update_bars())
        print("[+] готово")

    def _stroke(self):
        self._touch("mood", 2)

    def _wash(self):
        self._touch("cleanliness", 3)

    def _backup(self):
        A.backup_memory(mempath(self.cfg))
        print("[+] копия памяти сделана")

    def _show_dreams(self):
        mp = mempath(self.cfg)
        dj = os.path.join(os.path.dirname(mp) or HERE, "dream_journal.json")
        if os.path.exists(dj):
            data = open(dj, encoding="utf-8").read()
            print("=== Дневник снов (полные тексты) ===")
            print(data[-6000:] if len(data) > 6000 else data)
            return
        mem = load_mem_cached(mp)
        log = (mem or {}).get("dream_log", [])[-12:]
        print("=== Последние сны (метки; полные тексты появятся, когда вы сохраняете сны через окно) ===")
        for d in log:
            print("• %s | тема: %s | принято: %s" % (
                d.get("time", "?"), d.get("topic", "(по связям)"), d.get("accepted", "?")))

    def build_helpers(self, ctrl):
        name = tk.StringVar()
        tags = tk.StringVar()
        ttk.Label(ctrl, text="имя:").pack(side="left")
        self.ent(ctrl, textvariable=name, width=12).pack(side="left", padx=2)
        ttk.Label(ctrl, text="фокус-теги:").pack(side="left")
        self.ent(ctrl, textvariable=tags, width=12).pack(side="left", padx=2)
        tk.Button(ctrl, text="🧩 Создать из папки", command=lambda: self._run_bg(self._helper_make, name.get().strip(), tags.get()),
                  bg=PANEL2, fg=GOLD, font=FONTB, relief="flat").pack(side="left", padx=4)
        tk.Button(ctrl, text="🔄 Обновить знания из Анимы", command=lambda: self._run_bg(self._helper_train, name.get().strip(), tags.get()),
                  bg=PANEL2, fg=TXT, relief="flat").pack(side="left", padx=4)
        tk.Button(ctrl, text="📦 Отсоединить (экспорт)", command=lambda: self._run_bg(self._helper_export, name.get().strip()),
                  bg=PANEL2, fg=GOLD, font=FONTB, relief="flat").pack(side="left")
        r2 = tk.Frame(self.center, bg=PANEL)
        r2.pack(fill="x", pady=2)
        ask = tk.StringVar()
        ttk.Label(r2, text="спросить о слове/фразе:").pack(side="left")
        self.ent(r2, textvariable=ask, width=28).pack(side="left", padx=4)
        tk.Button(r2, text="❓ Спросить", command=lambda: self._run_bg(self._helper_ask, name.get().strip(), ask.get().strip()),
                  bg=PANEL2, fg=TXT, relief="flat").pack(side="left")
        tk.Label(r2, text="  ищет во всей памяти Анимы; с нейронкой — связный ответ",
                 font=FONTS, bg=PANEL, fg=GRAY).pack(side="left")
        self.helper_list = tk.Label(self.center, text="помощники: " + (", ".join(self._helper_names()) or "—"),
                                    font=FONTS, bg=PANEL, fg=GOLD)
        self.helper_list.pack(anchor="w", padx=8, pady=2)

    def _helper_names(self):
        adir = os.path.join(HERE, "agents")
        out = []
        if os.path.isdir(adir):
            for n in sorted(os.listdir(adir)):
                if os.path.isfile(os.path.join(adir, n, "agent.json")):
                    out.append(n)
        return out

    def _helper_make(self, name, tags):
        if not name:
            print("[!] придумайте имя помощника"); return
        path = filedialog.askdirectory(title="Папка знаний помощника «%s»" % name)
        if not path:
            print("[!] папка не выбрана"); return
        O.cmd_pack(type("Args", (), {"memory": mempath(self.cfg), "path": path, "agent": name,
                                     "tags": tags, "budget": 30000, "max_files": 30})())
        self.root.after(0, lambda: self.helper_list.configure(
            text="помощники: " + (", ".join(self._helper_names()) or "—")))

    def _helper_train(self, name, tags):
        """Обучение вместе с Анимой: свежий снимок её памяти + пересборка пакета зоны."""
        if not name:
            print("[!] придумайте имя помощника"); return
        mp = mempath(self.cfg)
        mem = A.load_memory(mp)
        focus = [t.strip().lower() for t in (tags or "").split(",") if t.strip()]
        facts = mem.get("facts", [])
        if focus:
            fs = set(focus)
            picked = sorted(facts, key=lambda f: (len(set(f.get("tags", [])) & fs), f.get("id", 0)),
                            reverse=True)[:400]
        else:
            picked = facts[-400:]
        cfg = O.load_agent_cfg(name) or {"name": name}
        cfg["name"] = name
        cfg["tags"] = focus
        cfg["memory_built"] = A.now()
        cfg["memory_facts"] = len(facts)
        cfg["memory"] = [{"id": f.get("id"), "text": f["text"][:240], "tags": f.get("tags", [])[:8],
                          "source": f.get("source", ""), "created": f.get("created", "")}
                         for f in picked]
        O.save_agent_cfg(name, cfg)
        if cfg.get("zone") and os.path.isdir(cfg["zone"]):
            O.cmd_pack(type("Args", (), {"memory": mp, "path": cfg["zone"], "agent": name,
                                         "tags": ",".join(focus), "budget": 30000, "max_files": 30})())
        print("[+] помощник «%s» обучен на памяти Анимы: %d фактов в снимке (всего в памяти %d, время %s)" % (
            name, len(picked), len(facts), cfg["memory_built"]))
        if not focus:
            print("    фокус-теги не заданы — взяты последние 400 фактов (самые свежие)")

    def _memory_retrieval(self, q, top=8):
        """Честный поиск по всей памяти Анимы: морфология (префиксы 4+), нормированный
        порог; при низкой релевантности — честное «не знаю» вместо нерелевантных фактов."""
        mp = mempath(self.cfg)
        ag = getattr(self, "_q_agent", None)
        if ag is None or getattr(self, "_q_path", None) != mp:
            try:
                ag = A.PetAgent(memory_path=mp)
            except Exception:
                ag = None
            self._q_agent, self._q_path = ag, mp
        if ag is None:
            return [], {"facts": []}
        hits, verdict = ag.smart_query(q, top=top)
        if not hits:
            print("[*] «%s» → %s" % (q, verdict))
        return hits, {"facts": ag.facts}

    def _helper_ask(self, name, q):
        if not q:
            print("[!] введите слово или фразу"); return
        hits, mem = self._memory_retrieval(q)
        print("=== ПОИСК ПО ПАМЯТИ АНИМЫ: «%s» — найдено фактов: %d ===" % (q, len(hits)))
        ctx = "\n".join("• (%s, %s) %s" % (f.get("source", ""), f.get("created", ""), f["text"][:240])
                        for f in hits)
        print(ctx or "(ничего не найдено)")
        if not hits:
            return
        if O.ollama_alive():
            who = "помощник «%s» питомца Анимы" % name if name else "помощник питомца Анимы"
            ans = O.ollama_say(
                "Ты — %s. Ниже — факты из памяти питомца по вопросу. Ответь по-русски связно и по делу, "
                "опираясь ТОЛЬКО на эти факты. Не выдумывай. Если данных не хватает — честно скажи.\n\n%s\n\nВопрос: %s\nОтвет:" % (
                    who, ctx, q))
            if ans:
                print("\n=== ОТВЕТ ПОМОЩНИКА ===")
                print(ans)
                return
        print("[*] нейронка не запущена — Анима отвечает тем, что помнит (факты выше)")

    def _helper_export(self, name):
        """Отсоединение: самостоятельный процесс с окном, встроенными знаниями, чек-листом и шаблонами."""
        if not name:
            print("[!] выберите имя помощника"); return
        cfg = O.load_agent_cfg(name)
        if not cfg or not cfg.get("memory"):
            print("[!] сначала «Обновить знания из Анимы» — помощник должен чему-то научиться"); return
        mp = mempath(self.cfg)
        mem = A.load_memory(mp)
        instincts = [f["text"][:240] for f in mem.get("facts", []) if f.get("source") == "ОНО/инстинкты"][:8]
        focus = cfg.get("tags", [])
        facts = list(cfg.get("memory", []))
        if focus:
            fs = set(focus)
            seen = {f["text"] for f in facts}
            extra = [f for f in mem.get("facts", []) if set(f.get("tags", [])) & fs and f["text"][:240] not in seen]
            facts += [{"id": f.get("id"), "text": f["text"][:240], "tags": f.get("tags", [])[:8],
                       "source": f.get("source", ""), "created": f.get("created", "")}
                      for f in extra[:300]]
        safe = re.sub(r"[^a-zA-Zа-яА-ЯёЁ0-9_]", "_", name)
        out = os.path.join(HERE, "helper_" + safe + ".py")
        cfg["exported"] = A.now()
        cfg["export_facts"] = len(facts)
        cfg["export_file"] = out
        O.save_agent_cfg(name, cfg)
        header = (
            '# -*- coding: utf-8 -*-\n'
            '"""Помощник «%s» — отсоединён от Анимы (A*Zet) %s.\n'
            'Знания — снимок памяти на момент отсоединения (%d фактов).\n'
            'Запуск: python %s                    (окно помощника)\n'
            '        python %s --q "вопрос"      (один ответ в консоль)\n'
            '        python %s --check файл.docx (проверка документа в консоль)\n'
            'Умеет: ответы по знаниям, проверка документов (docx/pdf/txt/html) по вшитому\n'
            'чек-листу договора, выдача готовых шаблонов (бриф, тайминг, райдер, плейлист).\n'
            'С запущенной Ollama — связные ответы, без неё — факты и эвристика. Только stdlib."""\n' % (
                name, A.now(), len(facts), os.path.basename(out), os.path.basename(out), os.path.basename(out)))
        data = ("NAME = %r\nMODEL = %r\nFOCUS = %r\nINSTINCTS = %r\nFACTS = %r\nCHECKLIST = %r\nTEMPLATES = %r\n\n" % (
            name, self.cfg.get("model", "qwen2.5:3b"), focus, instincts, facts, KP_CHECKLIST, KP_TEMPLATES))
        body = r"""import re, sys, os, json, threading, urllib.request

try:
    import tkinter as tk
    from tkinter import ttk, scrolledtext, filedialog
except ImportError:
    tk = None

def alive():
    try:
        with urllib.request.urlopen("http://localhost:11434/api/tags", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False

def ask_ollama(prompt):
    try:
        req = urllib.request.Request("http://localhost:11434/api/generate",
            data=json.dumps({"model": MODEL, "prompt": prompt, "stream": False}).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=180) as r:
            return (json.loads(r.read().decode("utf-8", "ignore")).get("response") or "").strip()
    except Exception:
        return None

STOPWORDS = {"как", "что", "кто", "когда", "где", "почему", "сколько", "какие",
             "какой", "какая", "зачем", "откуда", "можно", "нужно", "есть", "ли",
             "там", "это", "правила", "форма"}

def search(q, top=8):
    '''Честный поиск: морфология через префиксы 4+ символов и нормированный порог.
    Возвращает только реально релевантные факты; иначе — пусто.'''
    toks = [t.replace("ё", "е") for t in re.findall(r"[a-zа-яё0-9]{3,}", (q or "").lower())]
    toks = [t for t in toks if t not in STOPWORDS and len(t) >= 4]
    scored = []
    for f in FACTS:
        ftext = f["text"].lower().replace("ё", "е")
        ftoks = set(re.findall(r"[a-zа-я0-9]{3,}", ftext))
        ftags = {t.replace("ё", "е") for t in f.get("tags", [])}
        sc = 0.0
        for t in toks:
            if t in ftags:
                sc += 2.0
            elif t in ftoks:
                sc += 1.0
            else:
                p4 = t[:4]
                if len(p4) == 4:
                    if any(x.startswith(p4) for x in ftags if len(x) >= 4):
                        sc += 1.0
                    elif any(x.startswith(p4) for x in ftoks if len(x) >= 4):
                        sc += 0.7
        if sc > 0:
            scored.append((sc, f))
    if not scored:
        return []
    best = max(s for s, _ in scored)
    if best < 1.5:
        return []
    scored.sort(key=lambda x: -x[0])
    return [f for s, f in scored if s >= best * 0.4][:top]

def answer(q):
    hits = search(q)
    if not hits:
        return "не знаю: в моих знаниях нет ничего по этому вопросу", []
    if alive():
        ctx = "\n".join("• (%s) %s" % (f["source"], f["text"]) for f in hits)
        a = ask_ollama("Ты — помощник «%s». Ниже факты из памяти питомца Анимы. Отвечай по-русски связно, "
                       "опираясь ТОЛЬКО на эти факты; не выдумывай; если не хватает — честно скажи.\n\n%s\n\nВопрос: %s\nОтвет:" % (
                           NAME, ctx, q))
        if a:
            return a, []
    return "нейронка не запущена — память отвечает фактами:", hits

def extract_text(path):
    ext = path.lower().rsplit(".", 1)[-1] if "." in path else ""
    try:
        if ext in ("txt", "md", "csv", "json"):
            return open(path, encoding="utf-8", errors="ignore").read()[:200000]
        if ext in ("html", "xml"):
            import html as _h
            data = open(path, encoding="utf-8", errors="ignore").read()
            data = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", data, flags=re.S | re.I)
            data = re.sub(r"<[^>]+>", " ", data)
            return _h.unescape(data)[:200000]
        if ext == "docx":
            import zipfile, html as _h
            with zipfile.ZipFile(path) as z:
                data = z.read("word/document.xml").decode("utf-8", "ignore")
            data = re.sub(r"</w:p>", "\n", data)
            return _h.unescape(re.sub(r"<[^>]+>", " ", data))[:200000]
        if ext == "pdf":
            import zlib
            data = open(path, "rb").read()
            parts = []
            for m in re.finditer(rb"stream\r?\n(.*?)endstream", data, re.S):
                try:
                    raw = zlib.decompress(m.group(1))
                except Exception:
                    continue
                for t in re.findall(rb"\((.*?)(?<!\\)\)\s*Tj", raw):
                    parts.append(t.decode("latin-1", "ignore"))
                for t in re.findall(rb"\[(.*?)\]\s*TJ", raw, re.S):
                    parts.append("".join(p.decode("latin-1", "ignore") for p in re.findall(rb"\((.*?)(?<!\\)\)", t)))
            text = "\n".join(parts).strip()
            return text[:200000] if text else None
    except Exception:
        return None
    try:
        return open(path, encoding="utf-8", errors="ignore").read()[:200000]
    except Exception:
        return None

def check_document(path):
    text = extract_text(path)
    if not text or len(text) < 30:
        return ("не смог прочитать файл. Поддержка: docx, txt, html, json, csv; pdf — как получится "
                "(если пусто — пересохраните документ как txt). Файл: " + os.path.basename(path))
    if alive():
        prompt = ("Ты — помощник «%s» в ивент-агентстве. Проверь документ по чек-листу ниже. "
                  "Для каждого пункта ответь кратко: ✔ есть / ✘ нет / ? неясно, и приведи короткую цитату "
                  "из документа как доказательство. Не выдумывай: если пункта нет — так и скажи.\n\n"
                  "ЧЕК-ЛИСТ:\n%s\n\nДОКУМЕНТ:\n%s\n\nОТЧЁТ:" % (
                      NAME,
                      "\n".join("%d. %s" % (i + 1, c[0]) for i, c in enumerate(CHECKLIST)),
                      text[:12000]))
        a = ask_ollama(prompt)
        if a:
            return a
    low = text.lower()
    lines = []
    for cname, markers in CHECKLIST:
        found = False
        for mk in markers:
            pos = low.find(mk)
            if pos >= 0:
                frag = text[max(0, pos - 40):pos + 80].replace("\n", " ").strip()
                lines.append("✔ %s — «%s...»" % (cname, frag))
                found = True
                break
        if not found:
            lines.append("✘ %s — в тексте не нашёл" % cname)
    return "(нейронка не запущена — быстрая проверка по ключевым словам)\n\n" + "\n".join(lines)

def show(out, text):
    out.configure(state="normal")
    out.delete("1.0", "end")
    out.insert("1.0", text)
    out.configure(state="disabled")

def console():
    print("Помощник «%s» — знаний: %d фактов, чек-лист: %d пунктов, шаблонов: %d." % (NAME, len(FACTS), len(CHECKLIST), len(TEMPLATES)))
    if len(sys.argv) >= 3 and sys.argv[1] == "--q":
        text, hits = answer(sys.argv[2])
        print(text)
        for h in hits:
            print("• (%s) %s" % (h["source"] or "?", h["text"]))
        return
    if len(sys.argv) >= 3 and sys.argv[1] == "--check":
        print(check_document(sys.argv[2]))
        return
    while True:
        try:
            q = input("вопрос> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not q:
            continue
        text, hits = answer(q)
        print(text)
        for h in hits:
            print("• (%s) %s" % (h["source"] or "?", h["text"]))

def run_gui():
    root = tk.Tk()
    root.title("Помощник «%s» — знаний: %d фактов" % (NAME, len(FACTS)))
    root.configure(bg="#101420")
    top = tk.Frame(root, bg="#101420")
    top.pack(fill="x", padx=10, pady=(10, 4))
    tk.Label(top, text="🧩 Помощник «%s»" % NAME, font=("Courier", 12, "bold"),
             bg="#101420", fg="#d4b06a").pack(side="left")
    tk.Label(top, text="  снимок памяти от отсоединения", font=("Courier", 9),
             bg="#101420", fg="#566075").pack(side="left")
    row = tk.Frame(root, bg="#101420")
    row.pack(fill="x", padx=10, pady=4)
    qvar = tk.StringVar()
    ent = tk.Entry(row, textvariable=qvar, bg="#222b3f", fg="#dfe4ee",
                   insertbackground="#d4b06a", relief="flat", width=42)
    ent.pack(side="left", fill="x", expand=True)

    def on_ask():
        q = qvar.get().strip()
        if not q:
            return
        qvar.set("")
        show(out, "ищу в знаниях...\n")
        def work():
            text, hits = answer(q)
            full = text
            if hits:
                full += "\n\n" + "\n".join("• (%s) %s" % (h["source"] or "?", h["text"]) for h in hits)
            root.after(0, lambda: show(out, full))
        threading.Thread(target=work, daemon=True).start()

    def on_check():
        path = filedialog.askopenfilename(title="Документ для проверки (docx, pdf, txt, html)")
        if not path:
            return
        show(out, "проверяю документ «%s»...\n" % os.path.basename(path))
        def work():
            rep = check_document(path)
            root.after(0, lambda: show(out, rep))
        threading.Thread(target=work, daemon=True).start()

    def on_tpl():
        menu = tk.Menu(root, tearoff=0, bg="#222b3f", fg="#dfe4ee")
        for k in TEMPLATES:
            menu.add_command(label=k, command=lambda k=k: show(out, TEMPLATES[k]))
        menu.tk_popup(btn_tpl.winfo_rootx(), btn_tpl.winfo_rooty() + btn_tpl.winfo_height())

    btn = tk.Button(row, text="Спросить", command=on_ask, bg="#222b3f", fg="#d4b06a",
                    font=("Courier", 10, "bold"), relief="flat")
    btn.pack(side="left", padx=(8, 0))
    btn_chk = tk.Button(row, text="📁 Проверить документ", command=on_check, bg="#222b3f", fg="#dfe4ee",
                        font=("Courier", 10), relief="flat")
    btn_chk.pack(side="left", padx=(8, 0))
    btn_tpl = tk.Button(row, text="📋 Шаблоны", command=on_tpl, bg="#222b3f", fg="#dfe4ee",
                        font=("Courier", 10), relief="flat")
    btn_tpl.pack(side="left", padx=(8, 0))
    ent.bind("<Return>", lambda e: on_ask())
    out = scrolledtext.ScrolledText(root, bg="#181f2e", fg="#dfe4ee",
                                    insertbackground="#d4b06a", relief="flat",
                                    font=("Courier", 10), state="disabled", width=80, height=22)
    out.pack(fill="both", expand=True, padx=10, pady=(4, 10))
    show(out, "Знаний: %d фактов (снимок на момент отсоединения).\n"
              "• Введите вопрос — найду факты; с Ollama (%s) отвечу связно.\n"
              "• «Проверить документ» — сверю договор по чек-листу из %d пунктов\n"
              "  (есть/нет/неясно + цитаты). Форматы: docx, pdf, txt, html.\n"
              "• «Шаблоны» — бриф клиента, тайминг, план подготовки, райдер, плейлист.\n"
              "Помощник не выдумывает: отвечает только тем, что есть в его знаниях." % (
                  len(FACTS), MODEL, len(CHECKLIST)))
    root.mainloop()

if __name__ == "__main__":
    if tk is None:
        console()
    else:
        if len(sys.argv) >= 2 and sys.argv[1] in ("--q", "--check"):
            console()
        else:
            run_gui()
"""
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(header + data + body)
        print("[+] помощник «%s» отсоединён: %s (%d фактов, чек-лист %d пунктов, %d шаблонов)" % (
            name, out, len(facts), len(KP_CHECKLIST), len(KP_TEMPLATES)))
        print("    запуск: python %s — окно; --q «вопрос» — консоль; --check файл — проверка документа" % os.path.basename(out))

    def build_operator(self, ctrl):
        q = tk.StringVar()
        ttk.Label(ctrl, text="фраза:").pack(side="left")
        self.ent(ctrl, textvariable=q, width=44).pack(side="left", padx=4)
        tk.Button(ctrl, text="⚙ Выполнить",
                  command=lambda: self._run_bg(self._op_run, q.get().strip()),
                  bg=PANEL2, fg=GOLD, font=FONTB, relief="flat").pack(side="left")
        tk.Label(ctrl, text="  «исследуй тему X по тегам a,b» · «доктор» · «спроси: …» · «статус» · «сон» · «бэкап»",
                 font=FONTS, bg=PANEL, fg=GRAY).pack(side="left")

    def _op_run(self, phrase):
        if not phrase:
            print("(пусто)"); return
        op = os.path.join(HERE, "azet_operator.py")
        if not os.path.exists(op):
            print("[!] рядом нет azet_operator.py — положите его в папку Анимы"); return
        r = subprocess.run([sys.executable, op, "--memory", mempath(self.cfg), "--once", phrase],
                           capture_output=True, text=True, cwd=HERE, timeout=900)
        out = (r.stdout or "").strip()
        if r.returncode == 2:
            out += "\n(оператор не понял команду — напишите «помощь» в ОПЕРАТОРЕ)"
        print(out or "(нет вывода)")

    def build_factory(self, ctrl):
        name = tk.StringVar()
        topic = tk.StringVar()
        tags = tk.StringVar()
        ttk.Label(ctrl, text="имя агента:").pack(side="left")
        self.ent(ctrl, textvariable=name, width=14).pack(side="left", padx=2)
        ttk.Label(ctrl, text="сфера:").pack(side="left")
        self.ent(ctrl, textvariable=topic, width=22).pack(side="left", padx=2)
        ttk.Label(ctrl, text="теги:").pack(side="left")
        self.ent(ctrl, textvariable=tags, width=18).pack(side="left", padx=2)
        tk.Button(ctrl, text="🍳 Выпустить агента",
                  command=lambda: self._run_bg(self._factory_run, name.get().strip(),
                                               topic.get().strip(), tags.get().strip()),
                  bg=PANEL2, fg=GOLD, font=FONTB, relief="flat").pack(side="left", padx=4)
        r2 = tk.Frame(self.center, bg=PANEL)
        r2.pack(fill="x", pady=2)
        ttk.Label(r2, text="профили:").pack(side="left")
        for pname, ptopic, ptags in PROFILES:
            def pick(n=pname, t=ptopic, g=ptags):
                name.set("Знаток " + n)
                topic.set(t)
                tags.set(g)
            tk.Button(r2, text=pname, command=pick, bg="#2e3a55", fg=TXT,
                      font=FONTS, relief="flat", padx=5).pack(side="left", padx=2, pady=2)

    def _factory_run(self, name, topic, tags):
        if not name or not topic:
            print("[!] нужны имя агента и сфера (или выберите профиль)"); return
        sc = os.path.join(HERE, "anima_scholar.py")
        if not os.path.exists(sc):
            print("[!] рядом нет anima_scholar.py — положите его в папку Анимы"); return
        cmd = [sys.executable, sc, "--topic", topic, "--agent", name,
               "--memory", mempath(self.cfg), "--max", "8"]
        if tags:
            cmd += ["--tags", tags]
        print("=== ФАБРИКА: агент «%s» по сфере «%s» ===" % (name, topic))
        print("    Анима учится (Википедия + её память), затем выпускает помощника...")
        r = subprocess.run(cmd, capture_output=True, text=True, cwd=HERE, timeout=1800)
        print((r.stdout or "") + (r.stderr or ""))
        helper = os.path.join(HERE, "helper_" + re.sub(r"[^a-zA-Zа-яА-ЯёЁ0-9_]", "_", name) + ".py")
        if os.path.exists(helper):
            print("[+] агент выпущен: python %s — окно;  python %s --q \"вопрос\" — консоль" % (
                os.path.basename(helper), os.path.basename(helper)))
            self.root.after(0, lambda: self._event("[+] агент «%s» выпущен" % name))

    def build_settings(self, ctrl):
        e = {}
        for label, key, width in (("память", "memory", 24), ("папка Анимы", "anima_dir", 8),
                                  ("интервал прогулки, мин", "interval", 4),
                                  ("sources.txt", "sources", 16), ("темы по умолчанию", "tags", 14),
                                  ("модель", "model", 14)):
            row = tk.Frame(ctrl, bg=PANEL)
            row.pack(side="left", padx=6, anchor="w")
            tk.Label(row, text=label, font=FONTS, bg=PANEL, fg=DIM).pack(anchor="w")
            var = tk.StringVar(value=str(self.cfg[key]))
            e[key] = var
            self.ent(row, textvariable=var, width=width).pack(anchor="w")
        self._set_e = e
        tk.Button(ctrl, text="💾 Сохранить", command=self._save_cfg,
                  bg="#2c2413", fg=GOLD, font=FONTB, relief="flat").pack(side="left", padx=8)
        tk.Button(ctrl, text="🔧 Полный центр (для мастера)", command=self._open_hub,
                  bg=PANEL2, fg=TXT, relief="flat").pack(side="left", padx=4)
        tk.Label(ctrl, text="  откроется отдельным окном", font=FONTS, bg=PANEL, fg=GRAY).pack(side="left")

    def _save_cfg(self):
        cfg = dict(self.cfg)
        for k, var in self._set_e.items():
            v = var.get().strip()
            if k == "interval":
                try:
                    cfg[k] = int(v)
                except ValueError:
                    self._event("[!] интервал: нужно число"); return
            else:
                cfg[k] = v
        self.cfg = cfg
        cfg_save(cfg)
        O.MODEL = cfg["model"]
        self._event("[+] настройки сохранены")

    def _open_hub(self):
        hub = os.path.join(HERE, "hub_gui.py")
        if os.path.exists(hub):
            subprocess.Popen([sys.executable, hub])
            self._event("[+] открыт полный центр в отдельном окне")
        else:
            print("[!] hub_gui.py не найден рядом — положите его в эту же папку")


def main():
    root = tk.Tk()
    apply_theme(root)
    PetApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
