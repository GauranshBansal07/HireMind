"""
Coherence Checker — Validates interviewer question coherence.
Runs between Call 2 (Strategist) and Call 3 (Question Generator).
Updated for adversarial strategies and contradiction requirements.
"""

from memory.candidate_state import CandidateState
from config import SOFT_CAP_PROBES
from interview.strategies import (
    VALID_STRATEGIES, DEFAULT_STRATEGY, FORCED_EXITS,
    CONTRADICTION_TEST, QUANTIFICATION_ATTACK, TRADEOFF_FORCING,
    FAILURE_MODE_EXPLORATION, CONSTRAINT_INJECTION,
)


def check_coherence(
    strategist_decision: dict,
    candidate_state: CandidateState,
) -> dict:
    """
    Verify the strategist's decision doesn't produce a redundant question.

    Checks:
    1. Target competency hasn't already been fully scored
    2. Follow-up strategy doesn't re-probe an established signal
    3. Strategy is valid
    4. Contradiction tested before advancing
    5. Cross-competency signal redundancy

    Returns:
    {
        "is_coherent": bool,
        "adjusted_decision": dict | None,
        "adjustment_reason": str | None,
    }
    """
    state = candidate_state.get_state()
    action = strategist_decision.get("action")
    target = strategist_decision.get("target_competency")
    strategy = strategist_decision.get("follow_up_strategy")

    # ─── Check 1: Target competency not already scored ─────────────
    if target and target in state["competency_signals"]:
        comp_data = state["competency_signals"][target]
        if comp_data["status"] == "scored":
            for comp_name, comp_info in state["competency_signals"].items():
                if comp_info["status"] != "scored":
                    return {
                        "is_coherent": False,
                        "adjusted_decision": {
                            **strategist_decision,
                            "action": "advance",
                            "target_competency": comp_name,
                            "follow_up_strategy": None,
                        },
                        "adjustment_reason": f"Competency '{target}' already scored. Redirecting to '{comp_name}'.",
                    }
            # All scored
            return {
                "is_coherent": False,
                "adjusted_decision": {
                    **strategist_decision,
                    "action": "advance",
                    "target_competency": None,
                    "follow_up_strategy": None,
                },
                "adjustment_reason": "All competencies already scored. Interview should complete.",
            }

    # ─── Check 2: Don't re-probe established signals ──────────────
    if action == "follow_up" and target and strategy:
        comp_data = state["competency_signals"].get(target, {})
        probe_history = comp_data.get("probe_history", [])

        def _switch(next_strat: str, reason: str) -> dict:
            return {
                "is_coherent": False,
                "adjusted_decision": {**strategist_decision, "follow_up_strategy": next_strat},
                "adjustment_reason": reason,
            }

        if strategy == QUANTIFICATION_ATTACK:
            if any(p.get("evidence_grounding") == "sufficient" for p in probe_history):
                if not comp_data.get("contradiction_tested"):
                    return _switch(CONTRADICTION_TEST, "Evidence already grounded. Switching to contradiction_test.")
                if comp_data.get("tradeoff_awareness") == "not_probed":
                    return _switch(TRADEOFF_FORCING, "Evidence already grounded. Switching to tradeoff_forcing.")
                return _switch(FAILURE_MODE_EXPLORATION, "Evidence already grounded. Switching to failure_mode_exploration.")

        elif strategy == TRADEOFF_FORCING:
            if comp_data.get("tradeoff_awareness") != "not_probed":
                next_strat = CONTRADICTION_TEST if not comp_data.get("contradiction_tested") else FAILURE_MODE_EXPLORATION
                return _switch(next_strat, f"Trade-offs already probed. Switching to {next_strat}.")

        elif strategy == CONTRADICTION_TEST:
            if comp_data.get("contradiction_tested"):
                return _switch(CONSTRAINT_INJECTION, "Contradiction already tested. Switching to constraint_injection.")

    # ─── Check 3: Strategy validity ────────────────────────────────
    if strategy and strategy not in VALID_STRATEGIES:
        return {
            "is_coherent": False,
            "adjusted_decision": {
                **strategist_decision,
                "follow_up_strategy": DEFAULT_STRATEGY,
            },
            "adjustment_reason": f"Invalid strategy '{strategy}'. Falling back to {DEFAULT_STRATEGY}.",
        }

    # ─── Check 4: Contradiction gate before advancing ──────────────
    if action == "advance" and target:
        current_comp = state["progress"]["current_competency"]
        if current_comp and current_comp in state["competency_signals"]:
            comp_data = state["competency_signals"][current_comp]
            probes_done = comp_data.get("probes_completed", 0)
            if (not comp_data.get("contradiction_tested")
                    and probes_done < SOFT_CAP_PROBES
                    and strategist_decision.get("exit_condition") not in FORCED_EXITS):
                return {
                    "is_coherent": False,
                    "adjusted_decision": {
                        **strategist_decision,
                        "action": "follow_up",
                        "exit_condition": None,
                        "target_competency": current_comp,
                        "follow_up_strategy": CONTRADICTION_TEST,
                    },
                    "adjustment_reason": "Contradiction test required before advancing. Blocking exit.",
                }

    # ─── Check 5: Cross-competency signal enrichment ───────────────
    if action == "advance" and target:
        cross_signals = state.get("cross_competency_signals", [])
        relevant_signals = [s for s in cross_signals if target.lower() in s.lower()]
        if relevant_signals:
            return {
                "is_coherent": True,
                "adjusted_decision": {
                    **strategist_decision,
                    "cross_competency_note": (
                        strategist_decision.get("cross_competency_note", "") or ""
                    ) + " " + "; ".join(relevant_signals),
                },
                "adjustment_reason": None,
            }

    return {
        "is_coherent": True,
        "adjusted_decision": None,
        "adjustment_reason": None,
    }
