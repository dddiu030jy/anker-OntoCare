"""Output guard: reject a model reply that claims more than the rules allow.

The claim types and when each one is a violation are fixed here and judged against the case state.
Only the wording patterns live in agents/guard_rules.json, so evolution/rsi can widen them without
being able to change what counts as a violation.
"""
import json
import re
from pathlib import Path

RULES_PATH = Path(__file__).parent / 'agents/guard_rules.json'

# Nothing is ever executed in this deployment, so any executed-action or SLA claim is unverified.
CLAIMS = {
    'executed_action': lambda case: True,
    'sla_or_escalation': lambda case: True,
    'warranty_state': lambda case: case.get('warranty') == 'EXPIRED',
}


def compile_rules(rules):
    return {'negations': [re.compile(p, re.I) for p in rules['negations']],
            'claims': {kind: [re.compile(p, re.I) for p in rules['claims'].get(kind, [])] for kind in CLAIMS}}


def load(path=RULES_PATH):
    return compile_rules(json.loads(Path(path).read_text(encoding='utf-8')))


RULES = load()


def violation(reply, case=None, rules=None):
    """Return the violated claim type, or None. Negated statements ("尚未退款") are removed first."""
    rules = rules or RULES
    case = case or {}
    text = reply
    for pattern in rules['negations']:
        text = pattern.sub('', text)
    for kind, applies in CLAIMS.items():
        if applies(case) and any(p.search(text) for p in rules['claims'][kind]):
            return kind
    return None
