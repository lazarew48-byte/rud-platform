# -*- coding: utf-8 -*-
"""Инструменты агента RUD PLATFORM: задачи над файлами с белым списком.

Безопасность:
  • агент работает ТОЛЬКО внутри agent_workspace/ в корне платформы —
    любое имя вне её отклоняется;
  • по умолчанию «run» делает сухой прогон (ничего не меняет) и печатает
    план; реальные действия — только с флагом --yes;
  • каждый шаг пишется в журнал core/agent_log.jsonl.

Операции (белый список): scan, mkdir, move, copy, sortby, report.

CLI:
  python tools/agent_tools.py plan "описание"     # новая задача (скан + отчёт)
  python tools/agent_tools.py add <id> <op> [args]
  python tools/agent_tools.py list
  python tools/agent_tools.py run <id> [--yes]
"""

import argparse, json, os, shutil, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE = os.path.join(ROOT, "core")
if not os.path.isdir(CORE):
    CORE = os.path.dirname(os.path.abspath(__file__))
WORKSPACE = os.path.join(ROOT, "agent_workspace")
LOG = os.path.join(CORE, "agent_log.jsonl")
TASKS_DIR = os.path.join(CORE, "agent_tasks")

OPS = ["scan", "mkdir", "move", "copy", "sortby", "report"]

EXAMPLE = ("примеры: mkdir отчёты | move старый.txt отчёты/старый.txt | "
           "copy a.txt b.txt | sortby . type | sortby . date | scan . | report")


def _safe(path):
    """Путь внутри workspace или None (защита от выхода наружу)."""
    if not path:
        return None
    p = os.path.normpath(os.path.join(WORKSPACE, str(path)))
    if p == os.path.normpath(WORKSPACE) or p.startswith(os.path.normpath(WORKSPACE) + os.sep):
        return p
    return None


def _ws_exists():
    os.makedirs(WORKSPACE, exist_ok=True)
    os.makedirs(TASKS_DIR, exist_ok=True)


def _log(task, op, args, result):
    try:
        entry = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "task": task,
                 "op": op, "args": args, "result": result}
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        pass


def _task_path(tid):
    return os.path.join(TASKS_DIR, "task_%s.json" % tid)


def _load_task(tid):
    if not os.path.exists(_task_path(tid)):
        return None
    try:
        with open(_task_path(tid), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _save_task(task):
    with open(_task_path(task["id"]), "w", encoding="utf-8") as f:
        json.dump(task, f, ensure_ascii=False, indent=1)


def _next_id():
    nums = []
    try:
        for name in os.listdir(TASKS_DIR):
            if name.startswith("task_") and name.endswith(".json"):
                try:
                    nums.append(int(name[5:-5]))
                except ValueError:
                    pass
    except OSError:
        pass
    return (max(nums) + 1) if nums else 1


def _num_id(s):
    try:
        return (0, int(s))
    except (TypeError, ValueError):
        return (1, str(s))


def op_scan(path):
    p = _safe(path)
    if not p or not os.path.isdir(p):
        return "нет такой папки в workspace: %s" % path
    entries = []
    for name in sorted(os.listdir(p)):
        fp = os.path.join(p, name)
        if os.path.isdir(fp):
            entries.append("  папка     %s/" % name)
        else:
            try:
                size = os.path.getsize(fp)
            except OSError:
                size = -1
            entries.append("  %8d  %s" % (size, name))
    return "файлов/папок: %d\n%s" % (len(entries), "\n".join(entries) or "  (пусто)")


def op_mkdir(path):
    p = _safe(path)
    if not p:
        return "имя вне workspace отклонено"
    if os.path.exists(p):
        return "уже существует: %s" % path
    os.makedirs(p, exist_ok=True)
    return "создана папка: %s" % path


def _check_two(src, dst):
    s, d = _safe(src), _safe(dst)
    if not s or not d:
        return None, None, "имя вне workspace отклонено"
    if not os.path.exists(s):
        return None, None, "нет файла: %s" % src
    if os.path.abspath(s) == os.path.abspath(d):
        return None, None, "источник и приёмник совпадают"
    return s, d, None


def op_move(src, dst):
    s, d, err = _check_two(src, dst)
    if err:
        return err
    if os.path.exists(d):
        return "приёмник уже существует (не перезаписываю): %s" % dst
    os.makedirs(os.path.dirname(d) or WORKSPACE, exist_ok=True)
    shutil.move(s, d)
    return "перемещено: %s -> %s" % (src, dst)


def op_copy(src, dst):
    s, d, err = _check_two(src, dst)
    if err:
        return err
    if os.path.isdir(s):
        return "копирование папок не поддерживается: %s" % src
    if os.path.exists(d):
        return "приёмник уже существует (не перезаписываю): %s" % dst
    os.makedirs(os.path.dirname(d) or WORKSPACE, exist_ok=True)
    shutil.copy2(s, d)
    return "скопировано: %s -> %s" % (src, dst)


def op_sortby(path, mode="type"):
    p = _safe(path)
    if not p or not os.path.isdir(p):
        return "нет такой папки в workspace: %s" % path
    moved = []
    for name in sorted(os.listdir(p)):
        fp = os.path.join(p, name)
        if os.path.isdir(fp) or name.startswith("."):
            continue
        if mode == "date":
            stamp = time.strftime("%Y-%m", time.localtime(os.path.getmtime(fp)))
        else:
            stamp = (os.path.splitext(name)[1].lstrip(".").lower() or "no_ext")
        target_dir = os.path.join(p, stamp)
        if not os.path.exists(target_dir):
            os.makedirs(target_dir, exist_ok=True)
        target = os.path.join(target_dir, name)
        i = 1
        while os.path.exists(target):
            base, ext = os.path.splitext(name)
            target = os.path.join(target_dir, "%s_%d%s" % (base, i, ext))
            i += 1
        shutil.move(fp, target)
        moved.append("%s -> %s/" % (name, stamp))
    return "разложено %d файлов (%s):\n%s" % (
        len(moved), mode, "\n".join(moved) or "  (пусто)")


def op_report(_):
    total_files, total_dirs, by_ext = 0, 0, {}
    for dirpath, dirnames, filenames in os.walk(WORKSPACE):
        total_dirs += len(dirnames)
        for name in filenames:
            total_files += 1
            ext = os.path.splitext(name)[1].lower() or "no_ext"
            by_ext[ext] = by_ext.get(ext, 0) + 1
    parts = ["workspace: %s" % WORKSPACE,
             "файлов: %d | папок: %d" % (total_files, total_dirs)]
    if by_ext:
        tops = sorted(by_ext.items(), key=lambda x: -x[1])[:8]
        parts.append("по типам: " + ", ".join("%s×%d" % (e, c) for e, c in tops))
    return "\n".join(parts)


def do_step(op, args):
    if op == "scan":
        return op_scan(args[0] if args else ".")
    if op == "mkdir":
        if not args:
            return "mkdir требует имя папки (" + EXAMPLE + ")"
        return op_mkdir(args[0])
    if op == "move":
        if len(args) < 2:
            return "move требует источник и приёмник (" + EXAMPLE + ")"
        return op_move(args[0], args[1])
    if op == "copy":
        if len(args) < 2:
            return "copy требует источник и приёмник (" + EXAMPLE + ")"
        return op_copy(args[0], args[1])
    if op == "sortby":
        return op_sortby(args[0] if args else ".", args[1] if len(args) > 1 else "type")
    if op == "report":
        return op_report(args)
    return "операция вне белого списка: %s" % op


def cmd_plan(desc, steps=None):
    _ws_exists()
    task = {"id": _next_id(), "desc": desc.strip()[:500],
            "steps": steps or [{"op": "scan", "args": ["."]},
                               {"op": "report", "args": []}],
            "status": "draft", "created": time.strftime("%Y-%m-%d %H:%M"),
            "log": []}
    _save_task(task)
    print("=== АГЕНТ: ЗАДАЧА №%d СОЗДАНА ===" % task["id"])
    print("описание: %s" % task["desc"])
    print("шаги:")
    for s in task["steps"]:
        print("  %s %s" % (s["op"], " ".join(s["args"])))
    print("запуск: кнопка «Агент: выполнить» или python tools/agent_tools.py run %d" % task["id"])
    return 0


def cmd_add(tid, op, args):
    task = _load_task(tid)
    if not task:
        print("[!] нет задачи №%s" % tid)
        return 1
    if op not in OPS:
        print("[!] операция вне белого списка: %s (доступно: %s)" % (op, ", ".join(OPS)))
        return 1
    task["steps"].append({"op": op, "args": args})
    task["status"] = "draft"
    _save_task(task)
    print("задача №%s: добавлен шаг %s %s" % (tid, op, " ".join(args)))
    return 0


def cmd_list():
    _ws_exists()
    ids = []
    try:
        for name in os.listdir(TASKS_DIR):
            if name.startswith("task_") and name.endswith(".json"):
                ids.append(name[5:-5])
    except OSError:
        pass
    print("=== АГЕНТ: ЗАДАЧИ ===")
    if not ids:
        print("(пусто — создайте: python tools/agent_tools.py plan \"описание\")")
        return 0
    for tid in sorted(ids, key=_num_id):
        task = _load_task(tid)
        if not task:
            continue
        print("№%-3s [%s] %s | шагов: %d" % (
            task["id"], task.get("status", "?"), task.get("desc", "")[:60],
            len(task.get("steps", []))))
    return 0


def cmd_run(tid, yes=False):
    task = _load_task(tid)
    if not task:
        print("[!] нет задачи №%s (список: python tools/agent_tools.py list)" % tid)
        return 1
    if task.get("status") == "done":
        print("задача №%s уже выполнена" % tid)
        return 0
    _ws_exists()
    print("=== АГЕНТ: ЗАДАЧА №%s %s ===" % (tid, "(СУХОЙ ПРОГОН)" if not yes else "(ВЫПОЛНЕНИЕ)"))
    print("описание: %s" % task.get("desc", ""))
    failed = False
    for step in task.get("steps", []):
        op, args = step["op"], step.get("args", [])
        print("\n> %s %s" % (op, " ".join(args)))
        if not yes:
            print("  [план] действие будет применено только после подтверждения")
            continue
        try:
            result = do_step(op, args)
        except Exception as e:
            result = "ошибка: %s" % e
        if result.startswith(("нет", "имя вне", "ошибка", "операция вне", "приёмник", "копирование", "mkdir требует", "move требует", "copy требует")):
            failed = True
        _log(task["id"], op, args, result)
        task.setdefault("log", []).append({"op": op, "args": args, "result": result})
        print("  %s" % result)
    task["status"] = "blocked" if failed else ("done" if yes else "ready")
    _save_task(task)
    print("статус задачи: %s" % task["status"])
    if not yes:
        print("\nНичего не изменено. Для выполнения: подтверждение в пульте "
              "или python tools/agent_tools.py run %s --yes" % tid)
    else:
        print("\nГотово. Журнал: core/agent_log.jsonl")
    return 0


def main():
    ap = argparse.ArgumentParser(description="Инструменты агента RUD PLATFORM")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("plan", help="создать задачу")
    p.add_argument("desc")
    p = sub.add_parser("add", help="добавить шаг к задаче")
    p.add_argument("task_id")
    p.add_argument("op", choices=OPS)
    p.add_argument("args", nargs="*")
    sub.add_parser("list", help="список задач")
    p = sub.add_parser("run", help="сухой прогон или выполнение")
    p.add_argument("task_id")
    p.add_argument("--yes", action="store_true")
    args = ap.parse_args()
    if args.cmd == "plan":
        sys.exit(cmd_plan(args.desc))
    elif args.cmd == "add":
        sys.exit(cmd_add(args.task_id, args.op, args.args))
    elif args.cmd == "list":
        sys.exit(cmd_list())
    elif args.cmd == "run":
        sys.exit(cmd_run(args.task_id, args.yes))
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
