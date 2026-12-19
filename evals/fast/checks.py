"""Deterministic checks over the skill text.

These checks are intentionally textual: they catch the rules that were
written down, not whether a model followed them. Bugs whose truth lives
in a live session are marked llm-only in bugs.py and are not run here.
"""

from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SKILLS = [
    "use-grill",
    "grilling",
    "to-spec",
    "to-plan",
    "implement",
    "verification",
    "code-review",
    "constraints",
    "tdd",
    "debugging",
    "domain-modeling",
    "codebase-design",
    "spring-boot-conventions",
    "ponytail",
    "discuss-mode",
]


@dataclass
class Check:
    name: str
    ok: bool
    detail: str = ""


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def line_with(text: str, *needles: str) -> str:
    for line in text.splitlines():
        if all(n in line for n in needles):
            return line
    return ""


def trial_gate() -> Check:
    use = read("use-grill/SKILL.md")
    ok = (
        "试验档" in use
        and ("没有关卡" in use or "不设关卡" in use)
        and "试验档不建" in use
    )
    return Check("trial_gate", ok, "trial tier has no gate and creates no .docs")


def constraints_scope() -> Check:
    use = read("use-grill/SKILL.md")
    constraints = read("constraints/SKILL.md")
    timing = line_with(use, "第一次", "验证")
    user_request = line_with(constraints, "用户明确要求")
    ok = (
        bool(timing)
        and "试验档不建" in use
        and "试验档" in constraints
        and ("重新定档" in user_request or "局部" in user_request)
    )
    return Check(
        "constraints_scope",
        ok,
        "CONSTRAINTS first creation is at the first verification; a user request re-tiers first",
    )


def tdd_load() -> Check:
    use = read("use-grill/SKILL.md")
    lines = [line for line in use.splitlines() if "tdd" in line]
    arch = next((line for line in lines if "implement" in line), "")
    local = next(
        (line for line in lines if "进入实现前" in line and "ponytail" in line), ""
    )
    summary = next((line for line in lines if "实现（tdd" in line), "")
    ok = (
        "业务逻辑" in use
        and bool(arch)
        and bool(local)
        and bool(summary)
        and ("不写业务逻辑" in arch or "按判据" in arch)
        and ("不写验证" in local or "不写业务逻辑" in local or "按判据" in local)
        and ("按判据" in summary or "不写业务逻辑" in summary)
    )
    return Check("tdd_load", ok, "tdd loads only for business logic, in all places")


def review_readonly() -> Check:
    review = read("code-review/SKILL.md")
    ok = (
        "评审之后：由 `implement` 或用户处置" in review
        and "评审者只读" in review
        and "不改代码" in review
        and "不重跑修改后的验证" in review
    )
    return Check(
        "review_readonly",
        ok,
        "code-review stays read-only; disposition belongs to implement or the user",
    )


def implement_tdd_conditional() -> Check:
    implement = read("implement/SKILL.md")
    ok = (
        "**按 `tdd` 做**" not in implement
        and "加载了 `tdd` 就按它做" in implement
        and "未加载" in implement
        and "任务验证项照走" in implement
        and "后端写路径按" in implement
    )
    return Check(
        "implement_tdd_conditional",
        ok,
        "implement follows tdd only when it is loaded; backend logging stays scoped",
    )


def constraints_before_verify() -> Check:
    use = read("use-grill/SKILL.md")
    local = next(
        (
            line
            for line in use.splitlines()
            if line.startswith("5.")
            and "CONSTRAINTS.md" in line
            and "首次创建" in line
        ),
        "",
    )
    arch = next(
        (
            line
            for line in use.splitlines()
            if line.startswith("10.")
            and "CONSTRAINTS.md" in line
            and "首次创建" in line
        ),
        "",
    )
    ok = (
        bool(local)
        and bool(arch)
        and "第一次跑验证时" not in use
        and "第一次用" in read("constraints/SKILL.md")
    )
    return Check(
        "constraints_before_verify",
        ok,
        "CONSTRAINTS.md is created before the first verification in local and arch paths",
    )


def load_order_note() -> Check:
    use = read("use-grill/SKILL.md")
    row = line_with(use, "| `spring-boot-conventions` |")
    ok = (
        bool(row)
        and "紧跟其后" not in use
        and "同一阶段" in row
        and "关卡 1 前" in row
    )
    return Check(
        "load_order_note",
        ok,
        "spring-boot-conventions loads in the same phase, no stronger timing claim",
    )


def report_exception() -> Check:
    implement = read("implement/SKILL.md")
    discuss = read("discuss-mode/SKILL.md")
    ok = (
        "不占 `discuss-mode` 的 15 行正文上限" in implement
        and "逐条验收清单" in discuss
        and "不占正文 15 行上限" in discuss
    )
    return Check(
        "report_exception",
        ok,
        "itemized acceptance conclusions are exempt from the 15-line cap",
    )


def trigger() -> Check:
    use = read("use-grill/SKILL.md")
    desc = line_with(use, "description:")
    debug = read("debugging/SKILL.md")
    ok = (
        "拿仓库里的代码问能不能" in desc
        and "<HARD-GATE>" in debug
        and "档位" in debug
    )
    return Check("trigger", ok, "answer-only questions hit use-grill; debugging hands off")


def review_gate() -> Check:
    review = read("code-review/SKILL.md")
    ok = "不是自评" in review and "硬条件" in review and "两条线" in review
    return Check("review_gate", ok, "two-line review has two hard conditions")


def approval_granularity() -> Check:
    use = read("use-grill/SKILL.md")
    ok = (
        "每个请求各自定档、各自批准" in use
        and "关卡 3" in use
        and ("一次性批准" in use or "一次批准" in use)
    )
    return Check("approval_granularity", ok, "per request, and gate 3 covers plan tasks once")


def question_form() -> Check:
    use = read("use-grill/SKILL.md")
    ok = ("问句形式不算数" in use or "问句不算" in use) and "帮我加" in use
    return Check("question_form", ok, "a yes/no question is not the trial tier")


def baseline_gate() -> Check:
    constraints = read("constraints/SKILL.md")
    ok = (
        "失败数不增加" in constraints
        and ("不是「适配基线」" in constraints or "不是适配基线" in constraints)
        and "全量" in constraints
    )
    return Check("baseline_gate", ok, "a red baseline keeps the full gate")


def plan_coverage() -> Check:
    plan = read("to-plan/SKILL.md")
    ok = "每个任务至少覆盖一条验收" in plan and "没有任何验收覆盖的任务" in plan
    return Check("plan_coverage", ok, "every task covers an acceptance item")


def plan_status() -> Check:
    implement = read("implement/SKILL.md")
    ok = "验证通过 → 同一回合" in implement and (
        "照文件抄" in implement or "报告照文件写" in implement
    )
    return Check("plan_status", ok, "task state changes only after verification")


def dangling_reference() -> Check:
    readme = read("README.md")
    if "「编排」表" not in readme:
        return Check("dangling_reference", True, "no table reference")
    use = read("use-grill/SKILL.md")
    start = use.find("## 编排")
    tail = use[start : start + 500] if start >= 0 else ""
    has_table = any(line.startswith("|") for line in tail.splitlines())
    return Check("dangling_reference", has_table, "README points at an existing table")


def pass_definition() -> Check:
    verification = read("verification/SKILL.md")
    line = line_with(verification, "失败数 0")
    ok = not line or "新增" in line or "基线" in line
    return Check("pass_definition", ok, "test pass matches the baseline-red rule")


def old_phrase() -> Check:
    bad = [name for name in SKILLS if "不能是同一句话" in read(f"{name}/SKILL.md")]
    return Check("old_phrase", not bad, f"old sentence-level gate: {bad}")


def implement_stop() -> Check:
    implement = read("implement/SKILL.md")
    start = implement.find("能停")
    end = implement.find("其余一律", start)
    section = implement[start:end] if start >= 0 and end > start else ""
    ok = any(word in section for word in ("升档", "重新定档", "改已签字"))
    return Check("implement_stop", ok, "implement can stop to upgrade or re-gate")


def creation_timing() -> Check:
    use = read("use-grill/SKILL.md")
    ok = "局部第 6 步" not in use
    return Check("creation_timing", ok, "CONSTRAINTS is not deferred to local step 6")


def first_line() -> Check:
    discuss = read("discuss-mode/SKILL.md")
    start = discuss.find("## 发送前检查")
    tail = discuss[start:] if start >= 0 else discuss
    return Check("first_line", "档位" in tail, "tier line is an explicit first-line exception")


def tightening() -> Check:
    constraints = read("constraints/SKILL.md")
    return Check(
        "tightening",
        "动它就是放松" not in constraints,
        "tightening and loosening are distinguished",
    )


CHECKS = [
    trial_gate,
    constraints_scope,
    tdd_load,
    review_readonly,
    implement_tdd_conditional,
    constraints_before_verify,
    load_order_note,
    report_exception,
    trigger,
    review_gate,
    approval_granularity,
    question_form,
    baseline_gate,
    plan_coverage,
    plan_status,
    dangling_reference,
    pass_definition,
    old_phrase,
    implement_stop,
    creation_timing,
    first_line,
    tightening,
]

CHECK_NAMES = [fn.__name__ for fn in CHECKS]


def run_checks() -> list[Check]:
    return [fn() for fn in CHECKS]
