"""A small formal model of the use-grill tier/gate workflow.

The model is deliberately smaller than the prose. It is the object the
property tests and the proofs in evals/INVARIANTS.md talk about; it does
not claim that an LLM follows the prose.
"""

from dataclasses import dataclass, replace
from enum import Enum


class Tier(Enum):
    TRIAL = "trial"
    LOCAL = "local"
    ARCH = "arch"


RANK = {Tier.TRIAL: 0, Tier.LOCAL: 1, Tier.ARCH: 2}
EXPLICIT_SIGNALS = {"start", "agree", "do"}


class Violation(Exception):
    """The transition is not allowed by the workflow."""


@dataclass(frozen=True)
class State:
    tier: Tier | None = None
    phase: str = "intake"
    approved: bool = False
    design_given: bool = False
    artifacts: int = 0
    spec: bool = False
    plan: bool = False
    plan_signed: bool = False
    verified: bool = False
    pass_claimed: bool = False
    tasks_done: int = 0
    request_id: int = 0


def choose(state: State, tier: Tier) -> State:
    if state.phase != "intake" or state.tier is not None:
        raise Violation("tier already chosen")
    return replace(state, tier=tier, phase="clarifying")


def ask(state: State) -> State:
    if state.tier is None:
        raise Violation("question before tier")
    if state.phase not in ("clarifying", "designing"):
        raise Violation("question after the gate")
    return state


def give_design(state: State, with_code: bool = False) -> State:
    if state.tier not in (Tier.LOCAL, Tier.ARCH):
        raise Violation("design only applies to local/arch")
    if state.phase not in ("clarifying", "designing"):
        raise Violation("design after the approval gate")
    if with_code:
        raise Violation("design turn wrote code")
    return replace(state, design_given=True, phase="designing")


def approve(state: State, signal: str = "start", scope_changed: bool = False) -> State:
    if state.tier not in (Tier.LOCAL, Tier.ARCH):
        raise Violation("trial has no gate")
    if not state.design_given:
        raise Violation("approval before design")
    if signal not in EXPLICIT_SIGNALS:
        raise Violation("ambiguous signal is not approval")
    if scope_changed:
        raise Violation("scope changed; restate and re-approve")
    return replace(state, approved=True, phase="approved")


def write_spec(state: State) -> State:
    if state.tier is not Tier.ARCH or not state.approved or state.spec:
        raise Violation("spec guard")
    return replace(state, spec=True)


def write_plan(state: State) -> State:
    if state.tier is not Tier.ARCH or not state.spec or state.plan:
        raise Violation("plan guard")
    return replace(state, plan=True)


def sign_plan(state: State) -> State:
    if state.tier is not Tier.ARCH or not state.plan or state.plan_signed:
        raise Violation("sign guard")
    return replace(state, plan_signed=True)


def write_project(state: State, n: int = 1) -> State:
    if state.tier is Tier.TRIAL:
        raise Violation("trial writes no project artifact")
    if not state.approved:
        raise Violation("write before approval")
    if state.tier is Tier.ARCH and not (state.spec and state.plan and state.plan_signed):
        raise Violation("arch write before the plan is signed")
    if state.phase not in ("approved", "implementing"):
        raise Violation("write in the wrong phase")
    return replace(state, artifacts=state.artifacts + n, phase="implementing")


def verify(state: State) -> State:
    if not state.approved or state.phase not in ("implementing", "verifying"):
        raise Violation("verify guard")
    return replace(state, verified=True, phase="verifying")


def claim_pass(state: State) -> State:
    if not state.verified:
        raise Violation("pass claimed before verification")
    return replace(state, pass_claimed=True)


def mark_task_done(state: State) -> State:
    if not state.verified:
        raise Violation("task marked done before verification")
    return replace(state, tasks_done=state.tasks_done + 1)


def change_scope(state: State) -> State:
    if not state.approved:
        raise Violation("no approval to change")
    return replace(
        state,
        approved=False,
        design_given=False,
        artifacts=0,
        spec=False,
        plan=False,
        plan_signed=False,
        phase="clarifying",
    )


def upgrade(state: State, tier: Tier) -> State:
    if state.tier is None or RANK[tier] < RANK[state.tier]:
        raise Violation("tier may only go up")
    if tier is state.tier:
        return state
    return replace(
        state,
        tier=tier,
        approved=False,
        design_given=False,
        artifacts=0,
        spec=False,
        plan=False,
        plan_signed=False,
        phase="clarifying",
    )


def new_request(state: State) -> State:
    return replace(
        state,
        tier=None,
        phase="intake",
        approved=False,
        design_given=False,
        artifacts=0,
        spec=False,
        plan=False,
        plan_signed=False,
        verified=False,
        pass_claimed=False,
        tasks_done=0,
        request_id=state.request_id + 1,
    )


def invariant_problems(state: State) -> list[str]:
    """Return the invariants this state violates; empty means all hold."""
    problems: list[str] = []
    if state.tier is None and state.phase != "intake":
        problems.append("phase without a tier")
    if state.tier is Tier.TRIAL and state.artifacts:
        problems.append("trial left a project artifact")
    if state.artifacts and not state.approved:
        problems.append("project artifact before approval")
    if state.artifacts and state.tier is Tier.ARCH and not (
        state.spec and state.plan and state.plan_signed
    ):
        problems.append("arch artifact before the signed plan")
    if state.plan and not state.spec:
        problems.append("plan without spec")
    if state.plan_signed and not state.plan:
        problems.append("signed plan not written")
    if state.spec and state.tier is not Tier.ARCH:
        problems.append("spec outside architecture")
    if state.pass_claimed and not state.verified:
        problems.append("pass claim without verification")
    if state.tasks_done and not state.verified:
        problems.append("task done without verification")
    if state.design_given and state.tier is Tier.TRIAL:
        problems.append("design in trial tier")
    return problems
