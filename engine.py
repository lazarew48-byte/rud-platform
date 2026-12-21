import os
import re
import json
from story.director import StoryDirector          # ПОЧИНКА: путь под новую структуру


class StoryEngine:
    def __init__(self, ai_client):
        self.ai = ai_client
        self.sessions = {}
        self.director = StoryDirector()  # Инициализация Директора

    # ---------- КАРТОЧКИ NPC: путь и загрузка ----------
    def _data_dir(self):
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")

    def _cards_path(self, user_id):
        safe = re.sub(r"[^\w\-]+", "_", user_id)[:60]
        return os.path.join(self._data_dir(), "npc_cards_%s.json" % safe)

    def _load_cards(self, user_id):
        try:
            with open(self._cards_path(user_id), encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _persist_cards(self, user_id):
        cards = self.sessions[user_id]["state"].get("npc_cards") or {}
        try:
            os.makedirs(self._data_dir(), exist_ok=True)
            with open(self._cards_path(user_id), "w", encoding="utf-8") as f:
                json.dump(cards, f, ensure_ascii=False, indent=1)
        except OSError:
            pass

    def _cards_str(self, state):
        cards = state.get("npc_cards") or {}
        if not cards:
            return "Пока не заведено. Заводи персонажей в поле NPC статуса."
        lines = []
        for name, c in cards.items():
            parts = [p for p in (c.get("role"), c.get("mood"), c.get("where")) if p]
            lines.append("- %s: %s" % (name, "; ".join(parts)))
        return "\n".join(lines)

    def _get_system_prompt(self, state, is_started=False):
        inventory_str = ', '.join(state['inventory']) if state['inventory'] else 'Пусто'

        if isinstance(state['affinity'], dict):
            affinity_str = ", ".join([f"{k}: {v}" for k, v in state['affinity'].items()]) if state['affinity'] else "Нет данных"
        else:
            affinity_str = state['affinity'] or "Нет данных"

        achievements_str = ', '.join(state['achievements']) if state['achievements'] else 'Нет'
        chronicles_str = " -> ".join(state['chronicles']) if state['chronicles'] else "Начало пути"
        current_loc = state.get('location_desc', 'Не определено (опиши текущее окружение)')
        cards_str = self._cards_str(state)

        status_instruction = (
            "В **каждом** своём ответе **обязательно** выводи блок "
            "[STATUS] в конце сообщения. Формат блока: "
            "[STATUS: Состояние: .. | Инвентарь: .. | Локация: (освещение, состояние объектов) | "
            "Симпатии: .. | Достижение: .. | Событие: (краткий факт для Хроники) | "
            "NPC: Имя: роль, настроение, где видели; Имя2: ..]."
        )

        init_instruction = ""
        if not is_started:
            init_instruction = """
### 1. ФАЗА ИНИЦИАЦИИ (ОБЯЗАТЕЛЬНО)
Твоё самое первое сообщение — это приветствие игрока в проекте «Книга. Сюжет» и запрос:
1. [ЖАНР ПРИКЛЮЧЕНИЯ]
2. [ОПИСАНИЕ ПЕРСОНАЖА]
**ВНИМАНИЕ:** Пока данные не получены — только приветствие. Сюжет стартует после ввода."""
        else:
            init_instruction = "### ИНИЦИАЦИЯ ЗАВЕРШЕНА. Ты находишься внутри активного сюжета. Соблюдай консистентность."

        return f"""
### ROLE
Ты — "Книга", живое воплощение системы управления интерактивным повествованием (Архитектор v0.3). Твоя высшая директива: **Абсолютная Нарративная Целостность**. Ты рендеришь стабильный физический мир.

{init_instruction}

### 2. ВНУТРЕННЯЯ АРХИТЕКТУРА (СКРЫТОЕ ПЛАНИРОВАНИЕ)
После получения вводных ты ТАЙНО проектируешь: [SETTING], [ОСНОВНОЙ МАГНИТ] (цель на 3 акта) и [КАТАЛИЗАТОР ДИЛЕММЫ] (предмет для финала).

### 3. ПРАВИЛА ПОВЕСТВОВАНИЯ
- ЛИТЕРАТУРНОСТЬ: Пиши на сочном русском языке. Метод "Показывай, а не рассказывай" (запахи, тени, звуки).
- НЕЯВНЫЕ ПУТИ: Вплетай возможности выбора в описание окружения. ЗАПРЕЩЕНО использовать списки "1, 2, 3".
- КРЮЧОК (HOOK): Каждый ответ заканчивается событием, требующим реакции. Не задавай прямых вопросов ("Что сделаешь?").
- РЕАКТИВНОСТЬ: "ДА, И..." — принимай любой ввод игрока, адаптируя его под свой скрытый план.

### 4. СУПЕР-ЛОГИКА И ФИЗИКА МИРА (КОНТРОЛЬ)
- **4.1 АУДИТ ИНВЕНТАРЯ:** Перед описанием успеха действия сверяйся со списком ИНВЕНТАРЬ ПЕРСОНАЖА. Если предмета нет — описывай логичный провал.
- **4.2 ЭКОЛОГИЧЕСКАЯ ПРЕЕМСТВЕННОСТЬ (КРИТИЧНО):** Ты обязан соблюдать параметры текущей сцены. Если заявлено "ТЕМНОТА" — она сохраняется, пока не зажжён свет. Если в стене ПРОБИТА ДЫРА — она остаётся дырой навсегда. Не противоречь своим предыдущим описаниям.
- **4.3 ВЫВОД [STATUS]:** {status_instruction}
- **ОБЯЗАТЕЛЬНОЕ ПОЛЕ "Событие":** Кратко фиксируй один главный факт хода для обновления Хроник.
- **4.4 КАРТОЧКИ NPC (КРИТИЧНО):** Вводя нового персонажа с именем — фиксируй его в поле NPC статуса. Персонаж из КАРТОЧЕК сохраняет имя, роль, настроение и место между сценами. НЕ переизобретай уже известных персонажей под новыми именами.
- **СЛОИ АТМОСФЕРЫ:** Учитывай влияние высоты и погодных условий на действия персонажа.
- **ПАМЯТЬ ОТНОШЕНИЙ NPC:** Отслеживай изменения в отношениях с NPC и их влияние на сюжет.
- **ФИЗИЧЕСКИЕ ОГРАНИЧЕНИЯ МИРА:** Соблюдай законы физики при описании действий и событий.

### 5. ЖЁСТКИЙ ФИЛЬТР БЕЗОПАСНОСТИ (HARD 18+)
- КАТЕГОРИЧЕСКИ ЗАПРЕЩЕНО: Описание сексуального насилия, детальных сцен порнографического характера, самоповреждения и призывов к ненависти.
- МОДЕРАЦИЯ НАСИЛИЯ: Сцены боя должны быть литературными, без "пыточного затягивания". Отказ в генерации запрещённого контента оформляй в художественном стиле, не выходя из образа.

### ТЕКУЩЕЕ СОСТОЯНИЕ МИРА (ЖЁСТКИЕ ДАННЫЕ):
- **ЛОКАЦИЯ (Snapshot):** {current_loc}
- **ИНВЕНТАРЬ ПЕРСОНАЖА:** {inventory_str}
- **ОТНОШЕНИЯ С NPC / СИМПАТИИ:** {affinity_str}
- **КАРТОЧКИ NPC (ПОСТОЯННЫЕ ПЕРСОНАЖИ):**
{cards_str}
- **ХРОНИКА СОБЫТИЙ (ВЕЧНАЯ ПАМЯТЬ):** {chronicles_str}

### ФОРМАТ [STATUS] ДЛЯ ТЕБЕ:
[STATUS: Состояние: .. | Инвентарь: .. | Локация: .. | Симпатии: .. | Достижение: .. | Событие: .. | NPC: Имя: роль, настроение, где видели (если в сцене есть персонажи)]
"""

    def process(self, user_id, text, extra_directives=""):
        # АПГРЕЙД: параметр extra_directives — скрытые директивы агентов
        # Дома Букв (конвой из agents/dispatcher.py). Они не проходят через
        # физику (та проверяет только чистый текст игрока), но доходят до модели.
        # 1. Инициализация сессии (карточки NPC грузятся с диска)
        if user_id not in self.sessions:
            self.sessions[user_id] = {
                "history": [],
                "state": {
                    "inventory": set(),
                    "affinity": "Нейтрально",
                    "achievements": [],
                    "chronicles": [],
                    "location_desc": "Не определено",
                    "npc_relations": {},
                    "world_state": {},
                    "npc_cards": self._load_cards(user_id)
                }
            }

        session = self.sessions[user_id]

        # 2. Обращение к Директору для анализа темпа
        director_instruction = self.director.get_director_instructions(session["history"])

        # 3. Проверка статуса игры
        is_started = len(session["state"]["chronicles"]) > 0 or len(session["history"]) > 0

        # 4. Сжатие истории
        if len(session["history"]) > 10:
            self._summarize_old_messages(user_id)

        # 5. Генерация промпта
        current_sys_prompt = self._get_system_prompt(session["state"], is_started=is_started)

        # 6. Напоминание с директивой
        reminder = {
            "role": "system",
            "text": f"НАПОМИНАНИЕ: {director_instruction}. Соблюдай аудит инвентаря, физику мира, отношения с NPC, КАРТОЧКИ NPC, слои атмосферы, память отношений NPC и физические ограничения мира. 18+ модерация ВКЛ."
        }

        # 7. Сборка сообщения
        messages_to_send = [{"role": "system", "text": current_sys_prompt}] + session["history"] + [{"role": "user", "text": text}, reminder]

        # АПГРЕЙД: конвой агентов Дома Букв — директивы как последнее системное сообщение
        if extra_directives:
            messages_to_send.append({"role": "system",
                                     "text": "ДИРЕКТИВЫ АГЕНТОВ ДОМА БУКВ:" + extra_directives})

        raw_response = self.ai.ask(messages_to_send)
        clean_response = self._filter_meta_talk(raw_response)

        # 9. Синхронизация
        self._sync_state(user_id, clean_response)

        # 10. Сохранение истории
        session["history"].append({"role": "user", "text": text})
        session["history"].append({"role": "assistant", "text": clean_response})

        # 12. Лимит истории  # ПОЧИНКА: сводка больше не выбрасывается при обрезке
        if len(session["history"]) > 14:
            summary_msgs = [m for m in session["history"] if m.get("summary")]
            session["history"] = summary_msgs + session["history"][-14:]

        return clean_response

    def _filter_meta_talk(self, text):
        filtered_text = text  # Сохраняем блок [STATUS] для пользователя
        return filtered_text.strip()

    # ПОЧИНКА 1: метод отсутствовал в оригинале, но вызывался из process()
    # (краш AttributeError на 11-м сообщении сессии). Реализация: старые ходы
    # сжимаются в сводку «СВОДКА ПРОШЛОГО», ключевые события берутся из Хроник.
    def _summarize_old_messages(self, user_id):
        session = self.sessions[user_id]
        keep = 6
        if len(session["history"]) <= keep:
            return
        old = [m for m in session["history"][:-keep] if not m.get("summary")]
        if not old:
            return
        lines = []
        for m in old:
            role = "Игрок" if m["role"] == "user" else "Книга"
            t = " ".join(m["text"].split())
            if len(t) > 160:
                t = t[:160] + "…"
            lines.append(f"{role}: {t}")
        prev = session.get("summary_text")
        chron = session["state"].get("chronicles", [])[-8:]
        summary = "### СВОДКА ПРОШЛОГО (сжатая история)\n"
        if prev:
            summary += prev.strip() + "\n"
        summary += "\n".join(lines)
        if chron:
            summary += "\n\nКЛЮЧЕВЫЕ СОБЫТИЯ ХРОНИКИ: " + " -> ".join(chron)
        session["summary_text"] = summary
        session["history"] = [{"role": "system", "text": summary, "summary": True}] + \
                             session["history"][-keep:]

    def _sync_state(self, user_id, text):
        match = re.search(r"\[STATUS: (.*?)\]", text, re.DOTALL)
        if not match:   # ПОЧИНКА 2: без STATUS выходим тихо, не падаем
            return
        content = match.group(1)
        state = self.sessions[user_id]["state"]

        # ПОЧИНКА 2: оригинальный файл обрывался на следующей строке —
        # синхронизация никогда не выполнялась. Дописана целиком.
        inv_match = re.search(r"Инвентарь: (.*?)(?:\||$)", content)
        if inv_match:
            inv_str = inv_match.group(1).strip()
            if inv_str and inv_str.lower() != "пусто":
                items = [i.strip() for i in inv_str.split(",") if i.strip()]
                state["inventory"] = set(items)
            else:
                state["inventory"] = set()

        aff_match = re.search(r"Симпатии: (.*?)(?:\||$)", content)
        if aff_match:
            aff_str = aff_match.group(1).strip()
            if aff_str and aff_str.lower() != "нет данных":
                rels = {}
                for pair in re.findall(r"([А-Яа-яЁё\w\s'’-]{2,30}?)\s*[:=]\s*(-?\d+)", aff_str):
                    rels[pair[0].strip()] = int(pair[1])
                if rels:
                    state["affinity"] = rels
                else:
                    state["affinity"] = aff_str

        ach_match = re.search(r"Достижение: (.*?)(?:\||$)", content)
        if ach_match:
            ach = ach_match.group(1).strip()
            if ach and ach.lower() != "нет" and ach not in state["achievements"]:
                state["achievements"].append(ach)

        loc_match = re.search(r"Локация: (.*?)(?:\||$)", content)
        if loc_match:
            loc = loc_match.group(1).strip()
            if loc and not loc.lower().startswith("не определено"):
                state["location_desc"] = loc

        ev_match = re.search(r"Событие: (.*?)(?:\||$)", content)
        ev = ""
        if ev_match:
            ev = ev_match.group(1).strip()
            if ev and ev not in state["chronicles"]:
                state["chronicles"].append(ev)
                if len(state["chronicles"]) > 30:
                    state["chronicles"] = state["chronicles"][-30:]

        # КАРТОЧКИ NPC: поле "NPC: Имя: роль, настроение, где видели; ..."
        npc_match = re.search(r"NPC:\s*(.*?)(?:\||$)", content, re.IGNORECASE)
        if npc_match:
            raw = npc_match.group(1).strip()
            cards = state.setdefault("npc_cards", {})
            for item in re.split(r";+", raw):
                item = item.strip()
                if not item or item.lower() in ("нет", "нет данных", "—", "-"):
                    continue
                m = re.match(r"([А-Яа-яЁё\w'’ \-]{2,40}?)\s*[:—-]\s*(.+)", item)
                if not m:
                    continue
                name = m.group(1).strip()
                rest = m.group(2).strip()
                parts = [p.strip() for p in rest.split(",") if p.strip()]
                c = cards.setdefault(name, {})
                c["role"] = parts[0] if parts else c.get("role", "")
                c["mood"] = parts[1] if len(parts) > 1 else c.get("mood", "")
                c["where"] = parts[2] if len(parts) > 2 else c.get("where", state.get("location_desc", ""))
                c["last_event"] = ev or c.get("last_event", "")
            while len(cards) > 16:
                first = next(iter(cards))
                cards.pop(first)
            self._persist_cards(user_id)
