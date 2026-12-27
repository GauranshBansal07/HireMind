"""
Strategies — the single source of truth for follow-up strategy names.

The strategist prompt, the question-generator prompt, the coherence checker
and the candidate-state tracker must all use exactly these names. Keeping
them in one module stops the lists drifting apart again.
"""

CONSTRAINT_INJECTION = "constraint_injection"
CONTRADICTION_TEST = "contradiction_test"
QUANTIFICATION_ATTACK = "quantification_attack"
FAILURE_MODE_EXPLORATION = "failure_mode_exploration"
TRADEOFF_FORCING = "tradeoff_forcing"
DIMENSION_ROTATION = "dimension_rotation"

VALID_STRATEGIES = {
    CONSTRAINT_INJECTION,
    CONTRADICTION_TEST,
    QUANTIFICATION_ATTACK,
    FAILURE_MODE_EXPLORATION,
    TRADEOFF_FORCING,
    DIMENSION_ROTATION,
}

# Strategies whose answer tells us about trade-off awareness.
TRADEOFF_STRATEGIES = {TRADEOFF_FORCING}

# Strategies that count as having challenged an earlier claim.
CONTRADICTION_STRATEGIES = {CONTRADICTION_TEST}

# Used when the model returns a strategy name we don't recognise.
DEFAULT_STRATEGY = CONSTRAINT_INJECTION

# Exit conditions decided by the strategist's own rules. The coherence
# checker must not block these, or a struggling candidate gets pushed harder.
FORCED_EXITS = {
    "plateau_ceiling",
    "diminishing_returns",
    "candidate_strain",
    "soft_cap_reached",
    "budget_exhausted",
    "api_error",
}
