"""Prepare baseline and live public advisory documents for the SDKs and typed Lean interface."""

import csv
import re
from pathlib import Path

import yaml

DIRECTORY = Path(__file__).resolve().parents[1] / "fixtures"
STRATEGIES = {"priority_first_match", "allow_overrides", "deny_overrides", "most_specific_wins"}
SCOPES = {"global", "tenant", "organization", "agent"}
DEFAULT_ACTIONS = {"allow", "deny"}
RULE_ACTIONS = {"allow", "deny", "warn", "log"}
ADVISORY_FILES = ("advisory-warn", "advisory-log")


class StrictLoader(yaml.SafeLoader):
    """Reject duplicate fields before they can change the meaning of a fixture."""

    def construct_mapping(self, node, deep=False):
        mapping = super().construct_mapping(node, deep=deep)
        if len(mapping) != len(node.value):
            raise ValueError("Duplicate YAML key")
        return mapping


def normalize(document: str, name: str, *, allow_advisory: bool = False) -> dict:
    """Translate only the baseline syntax. Lean performs the actual matching and resolution."""
    if len(document.splitlines()) > 25:
        raise ValueError(f"Too many lines in {name}")
    p = yaml.load(document, Loader=StrictLoader)
    if set(p) != {"apiVersion", "name", "agents", "scope", "default_action", "rules"}:
        raise ValueError(f"Unexpected policy fields in {name}")
    if p["apiVersion"] != "governance.toolkit/v1" or p["name"] != name or p["agents"] != ["*"]:
        raise ValueError(f"Invalid metadata in {name}")
    if p["scope"] not in SCOPES or p["default_action"] not in DEFAULT_ACTIONS:
        raise ValueError(f"Unexpected scope or default in {name}")

    allowed_rule_actions = RULE_ACTIONS if allow_advisory else DEFAULT_ACTIONS
    rules = []
    for r in p["rules"]:
        if set(r) != {"name", "condition", "action", "ruleAction", "priority"}:
            raise ValueError(f"Unexpected rule fields in {name}")
        if r["action"] not in allowed_rule_actions or r["action"] != r["ruleAction"]:
            raise ValueError(f"Inconsistent action fields in {name}")
        condition = re.fullmatch(r"action\.type == '([a-z]+)'", r["condition"])
        if not condition or type(r["priority"]) is not int:
            raise ValueError(f"Unsupported condition or priority in {name}")
        rules.append(
            {
                "name": r["name"],
                "action": r["action"],
                "priority": r["priority"],
                "when_type": condition[1],
            }
        )
    return {"scope": p["scope"], "default_action": p["default_action"], "rules": rules}


def load_cases(directory: Path = DIRECTORY) -> tuple[list, list, list]:
    """Return SDK input, oracle input and independently specified expected baseline decisions."""
    yaml_files = {
        p.stem: p.read_text(encoding="utf-8")
        for p in directory.glob("*.yaml")
        if p.stem not in ADVISORY_FILES
    }
    normalized = {name: normalize(text, name) for name, text in yaml_files.items()}
    sdk, oracle, expected = [], [], []
    used = set()
    with (directory / "baselines.csv").open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            case = {k: row[k] for k in ("id", "strategy", "request")}
            names = row["policies"].split("+")
            used.update(names)
            if row["action"] not in DEFAULT_ACTIONS or not set(names) <= yaml_files.keys():
                raise ValueError(f"Invalid baseline {case['id']}")
            sdk.append({**case, "policies": [yaml_files[name] for name in names]})
            oracle.append({**case, "policies": [normalized[name] for name in names]})
            expected.append(
                {
                    "id": case["id"],
                    "action": row["action"],
                    "allowed": row["action"] == "allow",
                    "matched_rule": row["matched_rule"] or None,
                }
            )

    if len(sdk) != 14 or len({c["id"] for c in sdk}) != len(sdk):
        raise ValueError("Expected fourteen unique baselines")
    if {c["strategy"] for c in sdk} != STRATEGIES or used != yaml_files.keys():
        raise ValueError("Incomplete strategy or policy coverage")
    if {p["scope"] for p in normalized.values()} != SCOPES:
        raise ValueError("Incomplete scope coverage")
    return sdk, oracle, expected


def load_public_advisory_cases(directory: Path = DIRECTORY) -> tuple[list, list]:
    """Return strictly fail-closed advisory cases (warn/log) for live cross-SDK replay."""
    sdk, oracle = [], []
    for stem, rule_name, action in (
        ("advisory-warn", "warn-api", "warn"),
        ("advisory-log", "log-api", "log"),
    ):
        text = (directory / f"{stem}.yaml").read_text(encoding="utf-8")
        norm = normalize(text, stem, allow_advisory=True)
        case_id = stem.replace("-", "_")
        sdk.append(
            {
                "id": case_id,
                "strategy": "priority_first_match",
                "request": "read",
                "policies": [text],
            }
        )
        oracle.append(
            {
                "id": case_id,
                "strategy": "priority_first_match",
                "request": "read",
                "policies": [norm],
            }
        )
    return sdk, oracle
