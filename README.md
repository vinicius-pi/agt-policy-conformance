# Do Microsoft's agent policy engines agree?

Microsoft's [Agent Governance Toolkit][upstream] (AGT) decides what an AI agent may do. It has a policy engine in Python, one in TypeScript and one in .NET, and all three read the same YAML files. This repository checks whether they give the same answers. It compares each of them with a fourth engine, a short reference written in Lean 4 with proofs about how it picks the winning rule.

**On ordinary policies they agree.** All three return the same action, the same permission and the same matching rule as the Lean engine on 14 hand-written policies and 128 generated ones.

**On `warn` and `log` they do not.** When the winning rule says `warn` or `log`, TypeScript and .NET let the action go ahead and Python blocks it.

| The winning rule says | Lean | TypeScript | .NET | Python |
| --- | --- | --- | --- | --- |
| [`warn`](fixtures/advisory-warn.yaml) | allowed | allowed | allowed | **blocked** |
| [`log`](fixtures/advisory-log.yaml) | allowed | allowed | allowed | **blocked** |

So a policy that only warns in one SDK starts blocking when it moves to the Python one. The lines responsible are in [Python][py-adv], [TypeScript][ts-adv] and [.NET][cs-adv]. The difference is on the safe side, since Python refuses more and not less.

All of this is about AGT at commit `9a34cb4` of 15 December 2026, version 5.0.0 of each package. [CI](.github/workflows/ci.yml) runs the comparison with all three engines on every push. The report kept in [`evidence/`](evidence/conformance_report.json) comes from a machine without .NET.

## What is compared

The [hand-written policies](fixtures/baselines.csv) cover the four ways AGT resolves conflicts between rules, its four scopes, priorities, ties and defaults, each with the answer it should give.

The [generated policies](runners/generated.py) come from a fixed seed, `20261216`. There are 32 for each way of resolving conflicts. One, two or three policies apply at once, each with up to four rules, and the rules differ in scope, action and priority.

The generated policies stay inside the part of the format that all the engines share. They do not use `extends:`, leave out `agents:`, mix different default actions, give `action` and `ruleAction` different values, or use conditions other than equality. The numbers above say nothing about policies that do. The newer Agent Control Specification in AGT's [`policy-engine/`][acs] has its own format and is not tested here.

## Run it

You need a checkout of AGT at the pinned commit with its TypeScript package built, plus Lean 4.35.0, Python 3.11 with Pydantic 2.14.0 and PyYAML 6.0.3, and Node 24. With a .NET 8 SDK the third engine runs too.

```sh
git clone https://github.com/microsoft/agent-governance-toolkit upstream-agt
git -C upstream-agt checkout 9a34cb44b9c0cc6d73d0bf2f2f7ff1112678df1c
(cd upstream-agt/agent-governance-typescript && npm ci && npm run build)
python run_conformance.py --agt-root ./upstream-agt
```

The script refuses to run on another commit or a modified checkout, and it rebuilds the JavaScript to make sure that what it tests is what the source says. It calls [`PolicyEngine` in `agentmesh`][mesh] for Python, `PolicyEngine.loadYaml` in [`@microsoft/agent-governance-sdk`][ts] for TypeScript and `AgentGovernance.Policy.PolicyEngine` for .NET.

## The Lean engine

[`Core.lean`](lean/PolicySpec/Core.lean) is the engine and [`Theorems.lean`](lean/PolicySpec/Theorems.lean) has the proofs about it. They cover how a rule is chosen once a policy has been parsed. Reading YAML and the SDKs themselves are covered only by the tests. To check the proofs:

```sh
cd lean && lake build
```

There are no dependencies, and the build fails if a proof is missing or uses an axiom other than `propext` and `Quot.sound`.

## About

Vinícius M. Pimenta directed this work and wrote it with AI coding assistants. It is not affiliated with Microsoft. Please report security problems in AGT to Microsoft, as its `SECURITY.md` asks, and not here. [Apache 2.0](LICENSE).

[upstream]: https://github.com/microsoft/agent-governance-toolkit/commit/9a34cb44b9c0cc6d73d0bf2f2f7ff1112678df1c
[mesh]: https://github.com/microsoft/agent-governance-toolkit/blob/9a34cb44b9c0cc6d73d0bf2f2f7ff1112678df1c/agent-governance-python/agent-mesh/pyproject.toml#L6-L14
[ts]: https://github.com/microsoft/agent-governance-toolkit/blob/9a34cb44b9c0cc6d73d0bf2f2f7ff1112678df1c/agent-governance-typescript/package.json#L2-L6
[acs]: https://github.com/microsoft/agent-governance-toolkit/blob/9a34cb44b9c0cc6d73d0bf2f2f7ff1112678df1c/policy-engine/README.md#L31-L45
[py-adv]: https://github.com/microsoft/agent-governance-toolkit/blob/9a34cb44b9c0cc6d73d0bf2f2f7ff1112678df1c/agent-governance-python/agent-mesh/src/agentmesh/governance/policy.py#L1183
[ts-adv]: https://github.com/microsoft/agent-governance-toolkit/blob/9a34cb44b9c0cc6d73d0bf2f2f7ff1112678df1c/agent-governance-typescript/src/policy.ts#L548-L550
[cs-adv]: https://github.com/microsoft/agent-governance-toolkit/blob/9a34cb44b9c0cc6d73d0bf2f2f7ff1112678df1c/agent-governance-dotnet/src/AgentGovernance/Policy/PolicyDecision.cs#L118
