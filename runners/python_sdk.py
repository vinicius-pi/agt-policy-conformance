"""Run the Python baselines against source files in the selected checkout."""

import sys
from pathlib import Path


def evaluate(agt_root: Path, cases: list[dict]) -> list[dict]:
    # Keep the read-only input checkout free of Python bytecode caches.
    sys.dont_write_bytecode = True
    root = agt_root / "agent-governance-python"
    packages = ("agent-os", "agent-hypervisor", "agent-mesh")
    sys.path[:0] = [str(root / name / "src") for name in packages]

    from agentmesh.governance import policy

    source = root / "agent-mesh/src/agentmesh/governance/policy.py"
    if not source.samefile(policy.__file__):
        raise RuntimeError("Python loaded an unexpected policy module")

    results = []
    for case in cases:
        engine = policy.PolicyEngine(conflict_strategy=case["strategy"])
        for document in case["policies"]:
            engine.load_yaml(document)
        context = {"action": {"type": case["request"]}}
        result = engine.evaluate("did:agentmesh:sample", context)
        results.append(
            {
                "id": case["id"],
                "action": result.action,
                "allowed": result.allowed,
                "matched_rule": result.matched_rule,
            }
        )
    return results
