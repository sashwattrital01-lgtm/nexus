"""Shared alternative weightings for validation and peer research."""

from typing import Any


def _perturb_weights(config: dict[str, Any], **overrides: float) -> dict[str, Any]:
    """Return a config copy with one weight changed and the rest renormalized.

    Alternative weightings must still sum to 1.0, otherwise the score scale
    shrinks and the comparison is not like-for-like.
    """
    import copy

    new = copy.deepcopy(config)
    weights = new["scoring"]["weights"]
    weights.pop("patent_output", None)

    for key, new_weight in overrides.items():
        others = {k: v for k, v in weights.items() if k != key}
        remainder = 1.0 - new_weight
        others_total = sum(others.values())
        weights[key] = new_weight
        for other_key, value in others.items():
            weights[other_key] = value / others_total * remainder
    return new


def _equal_weights(config: dict[str, Any]) -> dict[str, Any]:
    import copy

    new = copy.deepcopy(config)
    weights = new["scoring"]["weights"]
    for key in weights:
        weights[key] = 1.0 / len(weights)
    return new


def weight_scenarios(config: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        "equal_weights": _equal_weights(config),
        "disclosure_heavy": _perturb_weights(config, disclosure_depth=0.55),
        "investment_heavy": _perturb_weights(config, investment_intensity=0.40),
        "mdna_heavy": _perturb_weights(config, mdna_emphasis=0.30),
        "governance_heavy": _perturb_weights(config, governance_mention=0.25),
    }
