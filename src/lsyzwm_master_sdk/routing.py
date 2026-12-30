"""Master 与直连 SDK 共用的实例匹配、投递和删除规则。"""
import random
import re

POLICIES = ("skip", "queue", "latest")


def component(value):
    if not isinstance(value, str) or not value.strip() or value in (".", "..") or "/" in value or chr(0) in value:
        raise ValueError("名称和 ID 必须是有效的单个节点名")
    return value


def instances(worker_name, nodes):
    component(worker_name)
    matches = []
    for node in nodes:
        name, _, sid = node.rpartition("-")
        if name == worker_name and re.fullmatch(r"[1-9][0-9]*", sid):
            matches.append(node)
    return sorted(matches, key=lambda node: int(node.rpartition("-")[2]))


def validate_target(worker_name, task_id, worker_sid, task_type="random"):
    component(worker_name)
    component(task_id)
    if worker_sid is not None and (type(worker_sid) is not int or worker_sid < 1):
        raise ValueError("SID 必须是正整数")
    if task_type not in ("random", "broadcast"):
        raise ValueError("分发方式必须为 random 或 broadcast")


def attempt(worker_name, task_id, targets, operation):
    """逐个操作，不回滚已经投递的任务。失败列表包含未能确认结果的实例。"""
    report = dict(worker_name=worker_name, task_id=task_id, total=len(targets), success=[], failed=[], errors={})
    for target in targets:
        sid = int(target.rpartition("-")[2])
        try:
            operation(target)
        except Exception as exc:
            report["failed"].append(sid)
            report["errors"][str(sid)] = str(exc) or type(exc).__name__
        else:
            report["success"].append(sid)
    return report


def dispatch(worker_name, task_id, worker_sid, task_type, online, create):
    validate_target(worker_name, task_id, worker_sid, task_type)
    if worker_sid is not None:
        targets = [f"{worker_name}-{worker_sid}"]
    else:
        targets = online(worker_name)
        if targets and task_type == "random":
            targets = [random.choice(targets)]
    return attempt(worker_name, task_id, targets, create)


def remove_all(worker_name, task_id, queues, exists, delete):
    validate_target(worker_name, task_id, None)
    targets = instances(worker_name, queues)
    # 离线目录也要检查。只访问同名任务路径，无需枚举每个目录中的任务。
    missing = set()

    def remove(target):
        if exists(target):
            delete(target)
        else:
            missing.add(int(target.rpartition("-")[2]))

    report = attempt(worker_name, task_id, targets, remove)
    report["success"] = [sid for sid in report["success"] if sid not in missing]
    report["total"] -= len(missing)
    return report
