"""Build the Lean oracle and differentially test AGT's unmodified SDKs at pinned commit 9a34cb4."""

import argparse
import json
import platform
import subprocess
import sys
from pathlib import Path

import pydantic
import yaml

from runners import python_sdk
from runners.baselines import load_cases, load_public_advisory_cases
from runners.generated import CASE_COUNT, SEED, generate_cases
from runners.tools import (
    ORACLE,
    PIN,
    ROOT,
    TOOLCHAIN,
    batch,
    build_lean,
    check_checkout,
    check_typescript,
    dotnet_runner,
    run,
)

DEFAULT_AGT = ROOT.parent / "agt-diff-audit/upstream-agt"
MIN_PYTHON = (3, 11)
EVIDENCE = ROOT / "evidence"
REPORT = EVIDENCE / "conformance_report.json"


def compare(engine: str, expected: list, results: list) -> None:
    if not isinstance(results, list) or len(results) != len(expected):
        raise ValueError(f"{engine} returned an incomplete or oversized batch")
    for wanted, actual in zip(expected, results, strict=True):
        if actual != wanted or type(actual["allowed"]) is not bool:
            raise ValueError(f"{engine} mismatch for {wanted['id']}: {actual!r} vs {wanted!r}")


def _run_engines(agt: Path, dotnet: list | None, sdk_cases: list, oracle_cases: list) -> dict:
    results = {
        "lean": batch([ORACLE], oracle_cases),
        "python": python_sdk.evaluate(agt, sdk_cases),
        "typescript": batch(["node", ROOT / "runners/ts_runner.js", agt], sdk_cases),
    }
    if dotnet:
        results["dotnet"] = batch(dotnet, sdk_cases)
    return results


def verify(agt: Path, require_dotnet: bool) -> dict:
    check_checkout(agt)
    base_sdk, base_oracle, base_expected = load_cases()
    gen_sdk, gen_oracle = generate_cases(seed=SEED, count=CASE_COUNT)
    adv_sdk, adv_oracle = load_public_advisory_cases()

    build_lean()
    try:
        js_count = check_typescript(agt)
        dotnet = dotnet_runner(agt, require_dotnet)

        # 1. Fixed YAML baselines (14 cases)
        base_results = _run_engines(agt, dotnet, base_sdk, base_oracle)
        for engine, rows in base_results.items():
            compare(engine, base_expected, rows)

        # 2. Seeded property-based baseline suite (128 cases across strategy x scope x priority)
        gen_results = _run_engines(agt, dotnet, gen_sdk, gen_oracle)
        gen_expected = gen_results["lean"]
        for engine, rows in gen_results.items():
            compare(engine, gen_expected, rows)

        # 3. Live fail-closed advisory parity check (warn / log)
        adv_results = _run_engines(agt, dotnet, adv_sdk, adv_oracle)
        advisory_rows = []
        for idx, case in enumerate(adv_sdk):
            lean_row = adv_results["lean"][idx]
            py_row = adv_results["python"][idx]
            ts_row = adv_results["typescript"][idx]
            if lean_row["allowed"] is not True or ts_row["allowed"] is not True:
                raise ValueError(f"Expected advisory permit in Lean/TS for {case['id']}")
            if py_row["action"] != lean_row["action"] or py_row["matched_rule"] != lean_row["matched_rule"]:
                raise ValueError(f"Unexpected Python advisory rule match for {case['id']}: {py_row!r}")
            if py_row["allowed"] is not False:
                raise ValueError(
                    f"Expected live fail-closed Python advisory discrepancy for {case['id']}; "
                    f"got {py_row!r} (upstream may have fixed policy.py:1183)"
                )
            entry = {
                "id": case["id"],
                "action": lean_row["action"],
                "matched_rule": lean_row["matched_rule"],
                "lean_allowed": lean_row["allowed"],
                "python_allowed": py_row["allowed"],
                "typescript_allowed": ts_row["allowed"],
                "disagreement": py_row["allowed"] != lean_row["allowed"],
            }
            if "dotnet" in adv_results:
                dn_row = adv_results["dotnet"][idx]
                if dn_row["allowed"] is not True:
                    raise ValueError(f"Expected .NET advisory permit for {case['id']}: {dn_row!r}")
                entry["dotnet_allowed"] = dn_row["allowed"]
            advisory_rows.append(entry)
    finally:
        check_checkout(agt)

    return {
        "upstream": {
            "commit": PIN,
            "clean_before_and_after": True,
            "verified_js_files": js_count,
            "python_entrypoint": "agentmesh.governance.policy.PolicyEngine",
            "typescript_entrypoint": "@microsoft/agent-governance-sdk@5.0.0 PolicyEngine",
            "dotnet_entrypoint": "AgentGovernance.Policy.PolicyEngine",
        },
        "environment": {
            "lean": TOOLCHAIN,
            "python": platform.python_version(),
            "pydantic": pydantic.__version__,
            "PyYAML": yaml.__version__,
            "node": run("node", "--version"),
            "dotnet": run("dotnet", "--version") if dotnet else "SKIPPED (no .NET SDK)",
        },
        "live_fixed_baselines": {
            "engines": list(base_results),
            "passed": len(base_expected),
            "total": len(base_sdk),
        },
        "live_property_suite": {
            "seed": SEED,
            "engines": list(gen_results),
            "passed": len(gen_expected),
            "total": len(gen_sdk),
        },
        "live_public_divergences": {
            "scope": "fail-closed advisory actions only (warn/log)",
            "cases": advisory_rows,
        },
    }


def summary(report: dict) -> None:
    fixed = report["live_fixed_baselines"]
    prop = report["live_property_suite"]
    adv = report["live_public_divergences"]["cases"]
    print(f"AGT {PIN[:7]}          {report['upstream']['verified_js_files']} JS files verified")
    print(f"Fixed baselines      {fixed['passed']}/{fixed['total']}      {', '.join(fixed['engines'])}")
    print(f"Seeded suite ({prop['seed']}) {prop['passed']}/{prop['total']}    {', '.join(prop['engines'])}")
    print(f".NET                 {report['environment']['dotnet']}")
    print("Live fail-closed advisory discrepancy (warn/log):")
    for row in adv:
        dn = f" dotnet={row['dotnet_allowed']}" if "dotnet_allowed" in row else ""
        print(
            f"  {row['id']:<16} action={row['action']:<4} "
            f"lean={row['lean_allowed']} ts={row['typescript_allowed']}{dn} python={row['python_allowed']}"
        )
    print(REPORT.relative_to(ROOT).as_posix())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agt-root", type=Path, default=DEFAULT_AGT, help="pinned, built checkout")
    parser.add_argument("--require-dotnet", action="store_true", help="fail if no SDK is installed")
    args = parser.parse_args()
    if sys.version_info < MIN_PYTHON:
        raise RuntimeError("Python 3.11 or newer is required")
    agt = args.agt_root.resolve(strict=True)

    report = verify(agt, args.require_dotnet)
    temporary = REPORT.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n"
    )
    temporary.replace(REPORT)
    summary(report)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError, yaml.YAMLError) as exc:
        print(f"FAILED: {exc}\nNo new evidence report was written.", file=sys.stderr)
        sys.exit(1)
