"""Personal study planner. No network, storage, model or third-party dependencies.

Scores are fractions. Statistics use a single latest attempt per eligible item.
The review schedule is per item and skill. Repeating the same exercise before
its due date can change its score but cannot buy another spacing interval.
"""

import math
import re
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Optional


KINDS = ("choice", "case", "essay")
LABEL = {"choice": "综合知识", "case": "案例分析", "essay": "论文写作"}
SKILL = {"choice": "识别", "case": "应用", "essay": "表达"}
START = {
    "choice": "先做一组跨章节题。遇到拿不准的选项，请标记信心。",
    "case": "先独立回答一个小问，给每条判断找一处题干依据。",
    "essay": "从熟悉的项目入手，写出你的职责、技术决策和验证结果。",
}
DAY = 86400
INTERVALS = (1, 3, 7, 14, 30, 60)
GENERIC = {"", "其他", "未分类", "综合知识", "待归类", "案例分析", "论文", "论文写作"}
REASON_ADVICE = (
    ("审题|看错|粗心|题意|读题", "把题目的限定词和否定词圈出来，再用自己的话复述问题。"),
    ("混淆|概念", "并排列出两个易混概念，各写一条适用条件和一个反例。"),
    ("计算|公式", "先列已知量和单位，写出公式后再代入，最后检查数量级。"),
    ("时间|超时", "下一轮给每题设一个时间上限，拿不准的先标记，最后回看。"),
    ("遗漏|关键词|要点", "按小问列出动词，每个动词对应一条答题要点。"),
    ("项目|空泛|表达", "用自己的项目补一处约束、一次取舍和一个可验证的结果。"),
    ("猜|忘|不熟|知识", "合上解析复述原理，再换一道同类题检验能否独立完成。"),
)


def _label(value, limit=20):
    return " ".join(str(value or "").split())[:limit]


def _score(value):
    try:
        n = float(value)
    except (TypeError, ValueError):
        return None
    return n if 0 <= n <= 1 else None


@dataclass
class _Trace:
    at: float = 0
    due: float = 0
    stage: int = 0
    score: Optional[float] = None
    confidence: str = ""
    reason: str = ""
    risk: str = ""

    def update(self, attempt, now):
        try:
            at = float(attempt["created"])
        except (KeyError, TypeError, ValueError):
            return
        if not math.isfinite(at) or at < self.at or at > now + 60:
            return
        self.at = min(at, now)
        self.score = _score(attempt.get("score"))
        self.confidence = attempt.get("confidence") or "sure"
        self.reason = _label(attempt.get("reason"), 24)
        if self.score is None:
            self.risk, hours = "ungraded", 24
        elif self.score < 0.6:
            self.risk, hours = "miss", 4
        elif self.confidence == "guess":
            self.risk, hours = "guess", 12
        elif self.confidence != "sure" or self.score < 0.8:
            self.risk, hours = "unsure", 24
        else:
            if self.at >= self.due:
                self.risk = ""
                self.due = self.at + INTERVALS[self.stage] * DAY
                self.stage = min(self.stage + 1, len(INTERVALS) - 1)
            return
        self.stage = 0
        self.due = self.at + hours * 3600


def _summarize(rows):
    scores = [r.score for r in rows if r.score is not None]
    accuracy = round(100 * sum(scores) / len(scores)) if scores else None
    return accuracy, len(scores)


def _advice(kind, count, scored, accuracy, due, doubts):
    if not count:
        return START[kind]
    if not scored:
        return "已保留作答。对照参考要点完成自评，才能判断哪些环节要加强。"
    if due:
        return "有 %d 题到期。先独立作答，再对照上次遗漏的要点。" % due
    if doubts and kind == "choice":
        return "有 %d 题答对但没把握。尝试说明其余选项错在哪里。" % doubts
    if accuracy < 80:
        return {
            "choice": "从失分较多的章节换题练习，提交前先想清排除理由。",
            "case": "先找材料中的约束，再写结论和理由，最后按小问自评。",
            "essay": "给每个论点补一个项目细节，检查是否回应了全部写作要求。",
        }[kind]
    return {
        "choice": "换一组同类题，验证换个场景后能否独立判断。",
        "case": "练习在新场景中比较两种方案，并说明各自代价。",
        "essay": "换一个题目限时写作，检查同一项目能否支撑新论点。",
    }[kind]


def _allocate(kinds, minutes, choice_count):
    """Budget the highest-priority skills first. Avoid tiny fragments of tasks."""
    selected = kinds[:1 if minutes < 15 else 2 if minutes < 30 else 3]
    weights = {"choice": 8, "case": 11, "essay": 8}
    if minutes >= 180 and "essay" in selected:
        weights["essay"] = 24
    weights[selected[0]] += 3
    total = sum(weights[k] for k in selected)
    budgets = {k: int(minutes * weights[k] / total) for k in selected}
    budgets[selected[0]] += minutes - sum(budgets.values())
    if "choice" in selected:
        # Keep a short, actionable drill even if only a few questions remain.
        spare = max(0, budgets["choice"] - min(60, 2 * choice_count))
        budgets["choice"] -= spare
        for k in selected:
            if k != "choice":
                budgets[k] += spare
                break
    return budgets


def _pick_new(ids, bank, count, focus, today):
    """Alternate modules during a diagnostic, then favour weak modules."""
    groups = defaultdict(list)
    for qid in ids:
        q = bank[qid]
        groups[q.get("module") or ""].append(qid)

    def item_key(qid):
        q = bank[qid]
        year = str(q.get("term") or "")[:4]
        return ({"real": 0, "recall": 1, "mock": 2}.get(q.get("source"), 3),
                -int(year) if year.isdecimal() else 0,
                str(qid))

    def rank(module):
        return (module in GENERIC, focus.get(module, 101), -len(groups[module]), module)

    modules = sorted(groups, key=rank)
    ordered = []
    for module in modules:
        pool = sorted(groups[module], key=item_key)
        # Rotate equivalent candidates daily without repeating today's answers.
        first = item_key(pool[0])[:2]
        size = next((i for i, qid in enumerate(pool) if item_key(qid)[:2] != first), len(pool))
        shift = today % size
        ordered.append(pool[shift:size] + pool[:shift] + pool[size:])
    picked = []
    for i in range(count):
        for pool in ordered:
            if i < len(pool):
                picked.append(pool[i])
                if len(picked) == count:
                    return picked
    return picked


def _task(kind, budget, ids, due_count, diagnostic, module, early):
    if kind == "choice":
        title = "跨章节诊断" if diagnostic else "综合知识巩固"
        description = "先独立判断，遇到犹豫的题记下信心，再用解析核对思路。"
        if module and not diagnostic:
            description = "从「%s」开始，答完后解释最容易混淆的两个选项。" % module
        title += " · %d 题" % len(ids)
    elif kind == "case":
        title = "案例拆解" if budget < 20 else "限时案例训练"
        description = ("选一个小问，按材料依据、结论和理由分点写，再核对遗漏。"
                       if budget < 20 else "逐问写出判断依据和方案取舍，预留三分钟逐项自评。")
    else:
        if budget < 15:
            title, description = "论文提纲", "围绕题目列三段提纲，每段配一个真实的项目细节。"
        elif budget < 90:
            title, description = "论文段落练习", "围绕一个关键决策，写清项目约束、备选方案、取舍和结果。"
        else:
            title, description = "限时论文", "独立完成全文，逐条回看题目要求，标出项目细节和可验证成果。"
    if due_count:
        title = "%s复习 · %d 题" % (LABEL[kind], len(ids))
        description = ("前 %d 题已到期。%s" % (due_count, description)
                       if due_count < len(ids) else "到期复习。%s" % description)
    elif early:
        description = "提前回顾，不延长复习间隔。" + description
    return {"kind": kind, "title": title, "description": description,
            "minutes": budget, "ids": ids, "dueCount": due_count, "module": module}


def build_plan(questions, attempts, minutes=30):
    """Return a JSON-compatible plan for one learner. Attempts are chronological."""
    now = time.time()
    today = int((now + 8 * 3600) // DAY)
    try:
        minutes = min(240, max(1, int(minutes)))
    except (TypeError, ValueError, OverflowError):
        minutes = 30
    bank = {q["id"]: q for q in questions if q.get("kind") in KINDS
            and q.get("id") and not q.get("blocked")}
    history = defaultdict(_Trace)
    for a in attempts:
        qid = a.get("qid")
        if qid in bank:
            history[qid].update(a, now)
    history = {k: r for k, r in history.items() if r.due}
    rows, due, unseen, seen = (defaultdict(list) for _ in range(4))
    by_module = defaultdict(list)
    for qid, q in bank.items():
        kind = q["kind"]
        trace = history.get(qid)
        if not trace:
            unseen[kind].append(qid)
            continue
        rows[kind].append(trace)
        (due if trace.due <= now else seen)[kind].append(qid)
        module = q.get("module") or ""
        if module not in GENERIC and trace.score is not None:
            by_module[(kind, module)].append(trace)

    weak, subjects, rank = [], [], {}
    for (kind, module), records in by_module.items():
        accuracy, count = _summarize(records)
        if accuracy < 80:
            weak.append({"kind": kind, "module": module, "count": count,
                         "accuracy": accuracy})
    weak.sort(key=lambda x: (x["accuracy"], -x["count"], x["module"]))
    for kind in KINDS:
        items = rows[kind]
        count = len(items)
        accuracy, scored = _summarize(items)
        doubts = sum(t.confidence in ("guess", "unsure") and t.score == 1 for t in items)
        waiting = len(due[kind])
        subjects.append({
            "kind": kind, "count": count, "accuracy": accuracy, "scored": scored,
            "due": waiting, "skill": SKILL[kind],
            "advice": _advice(kind, count, scored, accuracy, waiting, doubts),
        })
        if count or unseen[kind]:
            # Shrink sparse results towards 65%. One lucky shot is weak evidence.
            expected = ((accuracy or 0) * scored + 65 * 3) / (scored + 3)
            rank[kind] = (not bool(waiting),
                          expected - min(15, 3 * doubts) - min(10, waiting),
                          KINDS.index(kind))

    def due_key(qid):
        t = history[qid]
        return (t.due, t.score if t.score is not None else 0, str(qid))

    queue = sorted((k for group in due.values() for k in group), key=due_key)
    tasks = []
    kinds = sorted(rank, key=rank.get)
    useful = [k for k in kinds if due[k] or unseen[k]]
    linked = ""
    if kinds:
        budgets = _allocate(useful or kinds, minutes, len(due["choice"]) +
                            (len(unseen["choice"]) if useful else len(seen["choice"])))
        for kind, budget in budgets.items():
            count = max(1, round(budget / 1.5)) if kind == "choice" else 1
            picks = sorted(due[kind], key=due_key)[:count]
            reviewed = len(picks)
            if len(picks) < count and unseen[kind]:
                focus = {x["module"]: x["accuracy"] for x in weak if x["kind"] == kind}
                # Transfer the first exercise's theme to other skills only where
                # that subject has no known weakness. Scores never transfer.
                if linked:
                    focus.setdefault(linked, 80)
                picks += _pick_new(unseen[kind], bank, count - len(picks), focus, today)
            if not picks:
                picks = sorted(seen[kind], key=due_key)[:count]
            raw_module = bank[picks[0]].get("module") or ""
            module = _label(raw_module, 14) if raw_module not in GENERIC else ""
            task = _task(kind, budget, picks, reviewed, not rows[kind], module, not useful)
            if raw_module == linked and module and kind != "choice" and useful and not reviewed:
                task["description"] = "继续练「%s」。%s" % (module, task["description"])
            if not linked and module:
                linked = raw_module
            tasks.append(task)

    reasons = Counter(t.reason for t in history.values() if t.reason and
                      t.score is not None and (t.score < 0.8 or t.confidence != "sure"))
    reason = reasons.most_common(1)[0][0] if reasons else ""
    advice = next((tip for pattern, tip in REASON_ADVICE if re.search(pattern, reason)),
                  "先回忆自己的判断依据，再对照答案写下一条修正。")
    guesses = sum(t.score == 1 and t.confidence == "guess" for t in rows["choice"])
    if not tasks:
        headline, message = "暂时没有可练题目", "待核对的题目会保留，完成校对后再安排练习。"
    elif queue:
        scheduled = sum(t["dueCount"] for t in tasks)
        headline = "先复习 %d 道到期题" % scheduled
        message = "从%s开始。%s" % (LABEL[tasks[0]["kind"]], advice)
    elif not history:
        headline = "从%s开始诊断" % LABEL[tasks[0]["kind"]]
        message = "本轮先练%d分钟。按实际把握标记信心，猜对的题会提前回到复习队列。" % sum(
            t["minutes"] for t in tasks)
    elif not useful:
        headline, message = "本轮已完成", "当前没有到期题目。可以提前回顾，或等下一轮复习。"
    else:
        first = tasks[0]["kind"]
        headline = "今天先练%s" % LABEL[first]
        target = next((w for w in weak if w["kind"] == first and
                       _label(w["module"], 14) == tasks[0]["module"]), None)
        if target:
            message = "「%s」%d 题最近得分率为 %d%%。%s" % (
                _label(target["module"]), target["count"], target["accuracy"], advice)
        elif guesses:
            message = "有 %d 题是猜对的，已安排提前复习。这一轮换题检查理解。" % guesses
        else:
            message = subjects[KINDS.index(first)]["advice"]
    return {
        "headline": headline, "message": message, "tasks": tasks, "due": queue,
        "subjects": subjects, "weak": weak[:8],
        "review": {"reason": reason, "reasonCount": reasons[reason], "advice": advice,
                   "guessedCorrect": guesses, "next": min((t.due for t in history.values()
                                                          if t.due > now), default=None)},
        "policy": "按每题最近一次作答统计，未评分不计入得分率。错题4小时、猜对12小时、犹豫题24小时后复习，独立答对后逐次延长。",
    }
