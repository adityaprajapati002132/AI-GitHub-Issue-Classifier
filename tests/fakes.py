"""A scripted stand-in for the Jev client.

Not a model. It returns genuine SystemOneResponse objects built from a canned
answer table, so the harness itself can be tested: if a metric is wrong, it is
wrong here too, for free and in under a second.
"""

from __future__ import annotations

from typesafe_sdk import SystemOneResponse


class ScriptedClient:
    def __init__(self, choice_for=None, noul_for=None, confidence=0.9):
        self.choice_for = choice_for or (lambda state, options: options[0])
        self.noul_for = noul_for or (lambda state, name: 0.02)
        self.confidence = confidence
        self.calls = 0

    def system_one(self, state, questions, **_kwargs):
        self.calls += 1
        answers = {}
        for name, question in questions.items():
            if question.type == "choice":
                answers[name] = self._choice(state, question)
            elif question.type == "score":
                answers[name] = self._score(question)
            else:
                answers[name] = {"type": "noul", "noul": self.noul_for(state, name)}

        return SystemOneResponse.model_validate({
            "model": "scripted",
            "usage": {"input_tokens": 100, "output_tokens": 0},
            "answers": answers,
        })

    def _choice(self, state, question) -> dict:
        options = list(question.criteria)
        pick = self.choice_for(state, options)
        spare = (1.0 - self.confidence) / max(1, len(options) - 1)
        return {
            "type": "choice", "choice": pick, "confidence": self.confidence,
            "probabilities": {o: (self.confidence if o == pick else spare)
                              for o in options},
        }

    def _score(self, question) -> dict:
        levels = range(len(question.criteria))
        return {
            "type": "score", "score": 1.0, "confidence": 0.8,
            "legend": {i: str(c) for i, c in enumerate(question.criteria)},
            "probabilities": {i: 1.0 / len(question.criteria) for i in levels},
        }


def decision(**overrides):
    """A filled-in Decision, for anything that renders one."""
    from ghtriage.core.triage import Decision

    fields = {
        "number": 1, "title": "t", "url": "u", "type": "bug", "type_confidence": 0.9,
        "type_probabilities": {"bug": 0.9}, "area": "editor", "area_confidence": 0.8,
        "severity": 1.0, "severity_confidence": 0.7, "needs_repro": 0.1, "actionable": 0.8,
        "security_sensitive": 0.02, "good_first_issue": 0.3, "duplicate_ish": 0.1,
        "labels": ["type: bug"], "holds": ["area withheld"], "latency_ms": 120.0,
        "input_tokens": 300,
    }
    fields.update(overrides)
    return Decision(**fields)
