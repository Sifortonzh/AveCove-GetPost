def to_markdown(tasks):
    labels = {"101": "政治", "201": "英语一", "306": "西综"}
    states = {"todo": "待办", "doing": "进行中", "done": "已完成"}
    lines = ["# GoPost 任务", ""]
    for state, label in states.items():
        lines.extend([f"## {label}", ""])
        for task in tasks:
            if task["status"] != state:
                continue
            title = " ".join(task["title"].splitlines())
            checked = "x" if state == "done" else " "
            progress = f" · {task['actual']}/{task['target']}{task['unit']}" if task.get("target") else ""
            lines.append(f"- [{checked}] {title}{progress} · {labels[task['subject_code']]} · {task['priority']} · {task['estimated_minutes']} 分钟 · {task['scheduled_for']}")
            if task["description_md"]:
                lines.extend(["", *("  " + line for line in task["description_md"].splitlines()), ""])
        lines.append("")
    return "\n".join(lines)
