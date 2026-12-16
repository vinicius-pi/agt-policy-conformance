"""Deterministic property-based baseline generator across strategies, scopes, actions, and priorities."""

import json
import random

SEED = 20261216
CASE_COUNT = 128
STRATEGIES = ("priority_first_match", "deny_overrides", "allow_overrides", "most_specific_wins")
SCOPES = ("global", "tenant", "organization", "agent")
ACTIONS = ("allow", "deny")
REQUESTS = ("read", "write", "export")
PRIORITIES = (-10, 0, 10, 25, 50, 100)


def _render_yaml(name: str, scope: str, default_action: str, rules: list[dict]) -> str:
    lines = [
        "apiVersion: governance.toolkit/v1",
        f"name: {name}",
        'agents: ["*"]',
        f"scope: {scope}",
        f"default_action: {default_action}",
    ]
    if not rules:
        lines.append("rules: []")
    else:
        lines.append("rules:")
        for rule in rules:
            lines.append(f"  - name: {rule['name']}")
            lines.append(f"    condition: \"action.type == '{rule['when_type']}'\"")
            lines.append(f"    action: {rule['action']}")
            lines.append(f"    ruleAction: {rule['action']}")
            lines.append(f"    priority: {rule['priority']}")
    return "\n".join(lines) + "\n"


def generate_cases(seed: int = SEED, count: int = CASE_COUNT) -> tuple[list[dict], list[dict]]:
    """Generate identical YAML and typed Lean oracle cases for cross-SDK differential checks."""
    rng = random.Random(seed)
    sdk_cases: list[dict] = []
    oracle_cases: list[dict] = []

    for idx in range(count):
        strategy = STRATEGIES[idx % len(STRATEGIES)]
        request = REQUESTS[idx % len(REQUESTS)]
        default_action = ACTIONS[(idx // len(STRATEGIES)) % len(ACTIONS)]
        num_policies = 1 + (idx % 3)

        sdk_policies: list[str] = []
        oracle_policies: list[dict] = []
        rule_counter = 0

        for p_idx in range(num_policies):
            # Vary scopes systematically so every scope rank interacts across policies.
            scope = rng.choice(SCOPES)
            num_rules = rng.randint(0, 4)
            rules: list[dict] = []
            for _ in range(num_rules):
                rule_counter += 1
                rules.append(
                    {
                        "name": f"r{rule_counter}",
                        "action": rng.choice(ACTIONS),
                        "priority": rng.choice(PRIORITIES),
                        "when_type": rng.choice(REQUESTS),
                    }
                )
            policy_name = f"gen-{idx:03d}-p{p_idx}"
            sdk_policies.append(_render_yaml(policy_name, scope, default_action, rules))
            oracle_policies.append(
                {
                    "scope": scope,
                    "default_action": default_action,
                    "rules": rules,
                }
            )

        case_id = f"gen_{idx:03d}_{strategy}"
        sdk_cases.append(
            {
                "id": case_id,
                "strategy": strategy,
                "request": request,
                "policies": sdk_policies,
            }
        )
        oracle_cases.append(
            {
                "id": case_id,
                "strategy": strategy,
                "request": request,
                "policies": oracle_policies,
            }
        )

    return sdk_cases, oracle_cases
