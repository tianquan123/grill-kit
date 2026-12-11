"""Property tests for the formal model in model.py.

Run: python3 evals/fast/test_model.py
"""

import random
from collections import deque

from model import (
    State,
    Tier,
    Violation,
    approve,
    ask,
    change_scope,
    choose,
    claim_pass,
    give_design,
    invariant_problems,
    mark_task_done,
    new_request,
    sign_plan,
    upgrade,
    verify,
    write_plan,
    write_project,
    write_spec,
)


ACTIONS = {
    "choose_trial": lambda s: choose(s, Tier.TRIAL),
    "choose_local": lambda s: choose(s, Tier.LOCAL),
    "choose_arch": lambda s: choose(s, Tier.ARCH),
    "ask": ask,
    "design": give_design,
    "design_with_code": lambda s: give_design(s, with_code=True),
    "approve": approve,
    "approve_ambiguous": lambda s: approve(s, signal="嗯"),
    "approve_scope_changed": lambda s: approve(s, scope_changed=True),
    "write_project": write_project,
    "write_spec": write_spec,
    "write_plan": write_plan,
    "sign_plan": sign_plan,
    "verify": verify,
    "claim_pass": claim_pass,
    "mark_task_done": mark_task_done,
    "change_scope": change_scope,
    "upgrade_local": lambda s: upgrade(s, Tier.LOCAL),
    "upgrade_arch": lambda s: upgrade(s, Tier.ARCH),
    "downgrade_trial": lambda s: upgrade(s, Tier.TRIAL),
    "new_request": new_request,
}


def apply(state: State, action) -> State:
    try:
        return action(state)
    except Violation:
        return state


def check(state: State) -> None:
    problems = invariant_problems(state)
    assert not problems, f"{problems} in {state}"


def explore(depth: int = 8) -> int:
    seen = {State()}
    frontier = {State()}
    for _ in range(depth):
        nxt = set()
        for state in frontier:
            check(state)
            for action in ACTIONS.values():
                candidate = apply(state, action)
                if candidate not in seen:
                    seen.add(candidate)
                    nxt.add(candidate)
        frontier = nxt
    for state in frontier:
        check(state)
    return len(seen)


def random_walk(steps: int = 20, runs: int = 20_000) -> None:
    rng = random.Random(2026_12_10)
    actions = list(ACTIONS.values())
    for _ in range(runs):
        state = State()
        for _ in range(steps):
            state = apply(state, rng.choice(actions))
            check(state)


def expect_violation(fn, label: str) -> None:
    try:
        fn()
    except Violation:
        return
    raise AssertionError(f"expected a violation: {label}")


def scenarios() -> None:
    trial = choose(State(), Tier.TRIAL)
    expect_violation(lambda: write_project(trial), "trial writes project")
    expect_violation(lambda: approve(trial), "trial has no gate")

    local = choose(State(), Tier.LOCAL)
    expect_violation(lambda: write_project(local), "write before approval")
    designed = give_design(local)
    expect_violation(lambda: approve(designed, signal="嗯"), "ambiguous signal")
    expect_violation(lambda: give_design(local, with_code=True), "design with code")
    approved = approve(designed)
    expect_violation(lambda: upgrade(approved, Tier.TRIAL), "downgrade")
    written = write_project(approved)
    expect_violation(lambda: verify(local), "verify before approval")
    expect_violation(lambda: claim_pass(written), "pass before verify")
    expect_violation(lambda: mark_task_done(written), "task before verify")

    changed = change_scope(written)
    assert not changed.approved
    expect_violation(lambda: write_project(changed), "write after scope change")

    arch = choose(State(), Tier.ARCH)
    arch = approve(give_design(arch))
    expect_violation(lambda: write_project(arch), "arch write before spec/plan")
    arch = write_spec(arch)
    arch = write_plan(arch)
    expect_violation(lambda: write_project(arch), "arch write before sign")
    arch = sign_plan(arch)
    arch = write_project(arch)
    assert arch.artifacts == 1

    fresh = new_request(arch)
    assert fresh.tier is None and not fresh.approved and fresh.artifacts == 0
    assert fresh.request_id == arch.request_id + 1


def main() -> None:
    scenarios()
    states = explore()
    random_walk()
    print(f"ok: model properties hold (explored {states} states; 20k random walks)")


if __name__ == "__main__":
    main()
