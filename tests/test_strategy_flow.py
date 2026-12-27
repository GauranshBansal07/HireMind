"""
Offline tests for the strategy pipeline. No API calls: the LLM is mocked.

Run with:  python -m pytest tests -q
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

from interview import strategist
from interview.strategies import VALID_STRATEGIES
from guardrails.coherence_checker import check_coherence
from memory.candidate_state import CandidateState
from config import MAX_PROBES_PER_COMPETENCY

COMPS = ["System Design", "Python"]


def make_state():
    state = CandidateState()
    state.initialize("fresher", COMPS)
    state.start_competency(COMPS[0])
    return state


def probe(strategy=None, gap="reasoning_absent", reasoning="partial", evidence="partial",
          adaptability="not_applicable", novelty="new_info", dim=None):
    return {
        "question": "q", "response": "r", "follow_up_strategy": strategy,
        "gap_diagnosis": gap, "causal_reasoning": reasoning,
        "evidence_grounding": evidence, "adaptability": adaptability,
        "novelty": novelty, "dimension_probed": dim or f"dim-{id(object())}",
        "struggle_detected": False, "candidate_claims": [],
    }


# The bug: every strategy except contradiction_test was rewritten to
# "probe_reasoning", which the question generator doesn't know.
@pytest.mark.parametrize("strategy", sorted(VALID_STRATEGIES))
def test_every_prompt_strategy_survives_the_coherence_check(strategy):
    state = make_state()
    decision = {"action": "follow_up", "target_competency": COMPS[0], "follow_up_strategy": strategy}
    result = check_coherence(decision, state)
    final = (result["adjusted_decision"] or decision)["follow_up_strategy"]
    assert final == strategy


def test_strategies_named_in_prompts_match_the_code():
    from prompts.system_question_gen import get_question_gen_prompt  # noqa: F401
    import inspect
    import prompts.system_question_gen as qg
    import prompts.system_strategist as st
    for strategy in VALID_STRATEGIES:
        assert strategy in inspect.getsource(qg), f"{strategy} missing from question-gen prompt"
        assert strategy in inspect.getsource(st), f"{strategy} missing from strategist prompt"


def test_unknown_strategy_falls_back_to_a_known_one():
    state = make_state()
    decision = {"action": "follow_up", "target_competency": COMPS[0], "follow_up_strategy": "probe_reasoning"}
    result = check_coherence(decision, state)
    assert result["adjusted_decision"]["follow_up_strategy"] in VALID_STRATEGIES


def test_tradeoff_forcing_is_now_recorded():
    state = make_state()
    state.add_probe(COMPS[0], probe(strategy="tradeoff_forcing", gap="no_gap",
                                    reasoning="sufficient", evidence="sufficient"))
    assert state.get_competency_data(COMPS[0])["tradeoff_awareness"] == "probed_and_present"


def test_score_is_averaged_not_overwritten():
    state = make_state()
    state.add_probe(COMPS[0], probe(reasoning="absent", evidence="absent"))
    state.add_probe(COMPS[0], probe(reasoning="sufficient", evidence="sufficient", adaptability="improved"))
    score = state.get_competency_data(COMPS[0])["understanding_score"]
    # First probe ~0.15, second ~0.95: the mean, not just the last answer.
    assert 0.4 < score < 0.7


def test_strain_exit_is_not_blocked_by_the_contradiction_gate():
    state = make_state()
    decision = {"action": "advance", "target_competency": COMPS[1],
                "follow_up_strategy": None, "exit_condition": "candidate_strain"}
    result = check_coherence(decision, state)
    assert result["adjusted_decision"] is None or result["adjusted_decision"]["action"] == "advance"


def test_hard_cap_ends_a_competency(monkeypatch):
    state = make_state()
    for i in range(MAX_PROBES_PER_COMPETENCY):
        state.add_probe(COMPS[0], probe(reasoning="partial", evidence="partial",
                                        adaptability="same", dim=f"d{i}", gap=f"gap{i % 3}"))  # score 0.5: below the soft cap threshold
    monkeypatch.setattr(strategist, "llm_call_json",
                        lambda *a, **k: {"action": "follow_up", "target_competency": COMPS[0],
                                         "follow_up_strategy": "constraint_injection"})
    result = strategist.decide_next({"gap_diagnosis": "reasoning_absent"}, state, {})
    assert result["action"] == "advance"
    assert result["exit_condition"] == "budget_exhausted"


def test_sessions_use_separate_state_files():
    a, b = CandidateState(), CandidateState()
    assert a.file_path != b.file_path
