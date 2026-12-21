#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A*Zet Operator — мост-исполнитель: агент управляет питомцем по фразам.

Принцип безопасности: исполнитель выбирает действие ТОЛЬКО из белого списка
команд ниже. Свободных команд shell нет, память только локальная, сеть — только
на чтение (через anima_scholar). Если нейронка (Ollama) запущена, она предлагает
команду из того же списка; без нейронки работает лексический подбор по фразе.

Запуск:  python azet_operator.py                 # диалог в консоли
Диалог:  печатай фразу («исследуй тему нейросети», «доктор», «спроси: что такое ИИ»),
         «помощь» — список команд, «выход» — завершение.

Нейронка (необязательно): --model qwen2.5:3b — выбор команды силами Ollama
(localhost), с жёсткой проверкой белого списка в коде."""
import argparse, json, os, re, shutil, subprocess, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
MEM = os.path.join(HERE, "pet_memory.json")

def hline(c="=", n=62):
    return c * n

def load_mem():
    with open(MEM, encoding="utf-8") as fh:
        return json.load(fh)

def pick_topic(phrase):
    m = re.search(r"тема\s+[«\"']?([^,.;]+)", phrase, re.I)
    if m:
        return m.group(1).strip(" «\"'")
    rest = re.sub(r"(исслед|изуч|наполни|собери агента|агент|пожалуйста|по тегам)\S*", " ", phrase, flags=re.I)
    rest = re.sub(r"\s+", " ", rest).strip()
    return rest[:60] if len(rest) >= 3 else None

def pick_tags(phrase):
    m = re.search(r"по тегам\s+([^.;]+)", phrase, re.I)
    if m:
        return [t.strip() for t in m.group(1).split(",") if t.strip()]
    return ""

def run(phrase):
    low = phrase.lower()
    if re.search(r"^(спроси|ответь|что такое|как работает|расскажи о)", low) or "спроси:" in low:
        q = phrase.split(":", 1)[1].strip() if ":" in phrase else re.sub(
            r"^(спроси|ответь|что такое|как работает|расскажи о)\s*", "", phrase, flags=re.I)
        sys.path.insert(0, HERE)
        from Anima_v5 import PetAgent
        ag = PetAgent(memory_path=MEM)
        hits, verdict = ag.smart_query(q)
        print("  вердикт:", verdict)
        for f in hits:
            print("  • (%s) %s" % (f.get("source", "?"), f["text"][:220]))
        return True
    if re.search(r"(исслед|изуч|наполни)", low):
        topic = pick_topic(phrase)
        if not topic:
            print("  не понял тему. Пример: «исследуй тему нейросети по тегам основы,структура»")
            return True
        cmd = [sys.executable, os.path.join(HERE, "anima_scholar.py"),
               "--topic", topic, "--max", "8"]
        tags = pick_tags(phrase)
        if tags:
            cmd += ["--tags", ",".join(tags)]
        print("  запускаю исследователя по теме «%s»..." % topic)
        subprocess.run(cmd, cwd=HERE)
        return True
    if re.search(r"(собери агента|сделай агента|экспортируй агента)", low):
        topic = pick_topic(phrase) or "знания"
        m = re.search(r"агента\s+[«\"']?([А-Яа-яA-Za-z0-9_ -]+?)(?:\s+по|\s*$)", phrase, re.I)
        name = m.group(1).strip() if m else "Помощник"
        cmd = [sys.executable, os.path.join(HERE, "anima_scholar.py"),
               "--topic", topic, "--max", "1", "--agent", name]
        print("  собираю агента «%s» по теме «%s»..." % (name, topic))
        subprocess.run(cmd, cwd=HERE)
        return True
    if re.search(r"(доктор|диагност|проверь память|почини память)", low):
        cmd = [sys.executable, os.path.join(HERE, "azet_doctor.py"), MEM]
        if "почини" in low:
            cmd.append("--fix")
        subprocess.run(cmd)
        return True
    if re.search(r"(бэкап|резервн|сохрани копию)", low):
        data = load_mem()
        stamp = time.strftime("%Y%m%d-%H%M%S")
        out = MEM.replace(".json", "") + "-backup-%s.json" % stamp
        with open(out, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1)
        print("  копия памяти: %s (%d фактов)" % (out, len(data.get("facts", []))))
        return True
    if re.search(r"(спать|сон|усни|видит сны)", low):
        sys.path.insert(0, HERE)
        from Anima_v5 import PetAgent
        ag = PetAgent(memory_path=MEM)
        before = len(ag.dream_log)
        for _ in range(3):
            ag.dream()
        ag.state["facts_count"] = len(ag.facts)
        ag.save()
        print("  сны за сеанс: %d → %d; фактов: %d" % (before, len(ag.dream_log), len(ag.facts)))
        return True
    if re.search(r"(статус|состояние|сколько фактов)", low):
        try:
            data = load_mem()
            print("  фактов: %d | снов: %d | мостов: %d | энергия: %s | настроение: %s" % (
                len(data.get("facts", [])), len(data.get("dream_log", [])),
                len(data.get("bridges", {})),
                data.get("state", {}).get("energy"), data.get("state", {}).get("mood")))
        except FileNotFoundError:
            print("  память не найдена: %s" % MEM)
        return True
    return False

def llm_pick(phrase, model):
    try:
        body = json.dumps({"model": model, "stream": False, "messages": [
            {"role": "system", "content":
                "Ты диспетчер локального агента A*Zet. Выбери ровно одну команду из списка "
                "и верни только JSON без пояснений: {\"command\": \"...\", \"phrase\": \"...\"}. "
                "Команды: ask (вопрос к памяти, phrase = сам вопрос), research (исследование "
                "темы, phrase = 'исследуй тему X по тегам a,b'), agent (собрать агента, "
                "phrase = 'собери агента Имя по теме X'), doctor (проверка памяти), "
                "doctor_fix (починить память), backup, sleep (заставить питомца увидеть сны), "
                "status, none (если ничего не подходит)."},
            {"role": "user", "content": phrase}]})
        req = urllib.request.Request("http://localhost:11434/api/chat",
                                     data=body.encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=120) as r:
            out = json.loads(r.read().decode("utf-8", "ignore"))
        text = out.get("message", {}).get("content", "")
        m = re.search(r"\{.*\}", text, re.S)
        if not m:
            return None
        pick = json.loads(m.group(0))
        cmd = pick.get("command", "none")
        if cmd not in {"ask", "research", "agent", "doctor", "doctor_fix",
                       "backup", "sleep", "status", "none"}:
            return None
        if cmd == "none":
            return None
        if cmd == "doctor_fix":
            cmd = "doctor"
            pick["phrase"] = "почини память"
        return (pick.get("phrase") or phrase, cmd)
    except Exception:
        return None

HELP = """доступные команды:
  спроси: <вопрос>            — честный поиск по памяти (или «что такое …»)
  исследуй тему X [по тегам a,b] — агент ищет знания в Википедии и кормит память
  собери агента Имя по теме X — собрать отсоединённого помощника из памяти
  доктор | почини память      — azet_doctor (починить = --fix с бэкапом)
  бэкап                       — копия памяти с отметкой времени
  сон / спать                 — уложить питомца спать (3 попытки сна)
  статус                      — факты, сны, мосты, энергия
  помощь | выход"""

def main():
    global MEM
    ap = argparse.ArgumentParser(description="A*Zet Operator: диалоговый мост-исполнитель")
    ap.add_argument("--model", default="", help="Ollama-модель для выбора команды (необязательно)")
    ap.add_argument("--memory", default=MEM)
    ap.add_argument("--once", metavar="ФРАЗА", help="выполнить одну фразу и выйти (мост для GUI)")
    args = ap.parse_args()
    MEM = args.memory
    if args.once:
        ok = run(args.once)
        sys.exit(0 if ok else 2)
    print(hline())
    print("A*ZET OPERATOR — мост-исполнитель. Белый список команд, свободных shell нет.")
    print(HELP)
    print(hline())
    while True:
        try:
            phrase = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nвыход.")
            break
        if not phrase:
            continue
        if phrase.lower() in ("выход", "quit", "exit"):
            print("выход.")
            break
        if phrase.lower() in ("помощь", "help"):
            print(HELP)
            continue
        command = None
        handled = None
        if args.model:
            res = llm_pick(phrase, args.model)
            if res:
                handled, command = res
        if command:
            print("[нейронка выбрала: %s]" % command)
            ok = run(handled)
            if not ok:
                print("  команда распознана, но не выполнилась")
        elif run(phrase):
            pass
        else:
            print("  не понял. Напиши «помощь» — покажу, что умею.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
