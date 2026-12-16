# AGT policy conformance

This suite compares a Lean 4 reference model with the policy engines in Microsoft's
[Agent Governance Toolkit at `9a34cb4`][upstream]. It checks how the SDKs select a rule
and report a decision for a shared subset of `governance.toolkit/v1` YAML.

## Entry points at the pinned revision

The checkout is pinned to `9a34cb44b9c0cc6d73d0bf2f2f7ff1112678df1c` (15 December 2026).

| SDK | Package version | Entry point |
| --- | --- | --- |
| Python | [`agentmesh-platform` 5.0.0][mesh] | `agentmesh.governance.policy.PolicyEngine` |
| TypeScript | [`@microsoft/agent-governance-sdk` 5.0.0][ts] | `PolicyEngine.loadYaml` and `evaluatePolicy` |
| .NET | `Microsoft.AgentGovernance` 5.0.0 | `AgentGovernance.Policy.PolicyEngine` |

Python's `pyproject.toml` spells the distribution name `agentmesh_platform`. That distribution
is deprecated. The harness imports the checkout's `agentmesh` source, which the
[`agent-governance-toolkit-core` wheel includes][core].
For .NET, [`AgentGovernance.csproj`][cs] inherits its version from [`Directory.Build.props`][props].

The Agent Control Specification (ACS) integration in [`policy-engine/`][acs] uses a separate
manifest format keyed by `agent_control_specification_version`. This suite does not test ACS.

## Baseline results

The [local report](evidence/conformance_report.json) compares Lean, Python and TypeScript.
Agreement requires the same action, permission flag and matched rule.

| Suite | What it checks | Agreement |
| --- | --- | ---: |
| [Fixed YAML](fixtures/baselines.csv) | Four strategies, four scopes, priorities, ties and defaults against explicit expectations | 14/14 |
| [Seeded cases](runners/generated.py) | SDK decisions against the compiled Lean oracle with seed `20261216` | 128/128 |

The generator excludes the following inputs to isolate rule selection on the shared subset.

- No `extends:` inheritance. Each generated policy is self-contained, so no parent resolution is needed.
- No mixed `default_action` values within a case. All policies share one fallback when no rule matches.
- No omitted `agents:` selector. Each policy sets `agents: ["*"]` so it applies to the same agent.
- No missing or mismatched `action` and `ruleAction` fields. Each rule gives both fields the same outcome so the SDKs receive an explicit decision.
- No non-equality expressions. Conditions compare `action.type` to a string so Lean and the SDKs evaluate the same predicate.

Each strategy appears in 32 cases. The generator pairs `read` with one policy, `write`
with two and `export` with three. Each policy has zero to four rules. The generator samples
four scopes, the actions `allow` and `deny`, and priorities −10, 0, 10, 25, 50 and 100.
The result covers this sample only.

## Advisory actions

Both live checks reproduced a fail-closed difference in Python. The table shows the
`allowed` flag returned for each fixture.

| Fixture | Lean | Python | TypeScript |
| --- | --- | --- | --- |
| [`warn`](fixtures/advisory-warn.yaml) | `true` | `false` | `true` |
| [`log`](fixtures/advisory-log.yaml) | `true` | `false` | `true` |

[Python][py-adv] permits the winning action only when it is `allow`.
[TypeScript][ts-adv] also permits `warn` and `log`. The [.NET source][cs-adv] lists both
as permitted. The local run skipped .NET because no SDK was installed.

This public suite checks the shared baseline subset and fail-closed advisory actions (`warn`/`log`) only; security-relevant issues are handled privately under Microsoft's `SECURITY.md`.

## Run locally

Use a clean checkout of the pinned revision with the TypeScript dependencies and `dist/`
already built. The recorded run used Git, Lean 4.35.0 with Lake, Python 3.11.9,
Pydantic 2.14.0, PyYAML 6.0.3 and Node 24.19.0. From this repository's root, run

```sh
python run_conformance.py --agt-root ./upstream-agt
```

Replace `./upstream-agt` with your checkout path. Omitting the option uses
`../agt-diff-audit/upstream-agt`. The harness checks the revision and working tree,
verifies the Python import path and compares the built JavaScript with a fresh temporary build.
It installs no dependencies. With a .NET 8 SDK and cached packages, it also runs the C# adapter.
[CI](.github/workflows/ci.yml) provisions dependencies and passes `--require-dotnet`.

## Lean model and verification

[Core.lean](lean/PolicySpec/Core.lean) defines the evaluator.
[Theorems.lean](lean/PolicySpec/Theorems.lean) proves properties of that model.
The proofs cover typed inputs. YAML parsing and SDK behavior are checked separately by tests.
Lake uses no external Lean packages and treats warnings as errors.
The [inventory](lean/PolicySpec/Inventory.lean) enforces the axiom limit `{propext, Quot.sound}`.

Run `python -m unittest discover -s tests -v` from the repository root.
From `lean/`, run `lake build && lake env lean Inventory.lean` to inspect the proofs.

AI assistance was used to write the Lean model, proofs, test adapters and documentation.

[upstream]: https://github.com/microsoft/agent-governance-toolkit/commit/9a34cb44b9c0cc6d73d0bf2f2f7ff1112678df1c
[mesh]: https://github.com/microsoft/agent-governance-toolkit/blob/9a34cb44b9c0cc6d73d0bf2f2f7ff1112678df1c/agent-governance-python/agent-mesh/pyproject.toml#L6-L14
[core]: https://github.com/microsoft/agent-governance-toolkit/blob/9a34cb44b9c0cc6d73d0bf2f2f7ff1112678df1c/agent-governance-python/agent-governance-toolkit-core/pyproject.toml#L187
[ts]: https://github.com/microsoft/agent-governance-toolkit/blob/9a34cb44b9c0cc6d73d0bf2f2f7ff1112678df1c/agent-governance-typescript/package.json#L2-L6
[cs]: https://github.com/microsoft/agent-governance-toolkit/blob/9a34cb44b9c0cc6d73d0bf2f2f7ff1112678df1c/agent-governance-dotnet/src/AgentGovernance/AgentGovernance.csproj#L4-L8
[props]: https://github.com/microsoft/agent-governance-toolkit/blob/9a34cb44b9c0cc6d73d0bf2f2f7ff1112678df1c/agent-governance-dotnet/Directory.Build.props#L3
[acs]: https://github.com/microsoft/agent-governance-toolkit/blob/9a34cb44b9c0cc6d73d0bf2f2f7ff1112678df1c/policy-engine/README.md#L31-L45
[py-adv]: https://github.com/microsoft/agent-governance-toolkit/blob/9a34cb44b9c0cc6d73d0bf2f2f7ff1112678df1c/agent-governance-python/agent-mesh/src/agentmesh/governance/policy.py#L1183
[ts-adv]: https://github.com/microsoft/agent-governance-toolkit/blob/9a34cb44b9c0cc6d73d0bf2f2f7ff1112678df1c/agent-governance-typescript/src/policy.ts#L548-L550
[cs-adv]: https://github.com/microsoft/agent-governance-toolkit/blob/9a34cb44b9c0cc6d73d0bf2f2f7ff1112678df1c/agent-governance-dotnet/src/AgentGovernance/Policy/PolicyDecision.cs#L118
