"""Exercise the compiled Lean model in isolation. These tests never invoke an SDK."""

import unittest

from runners.tools import ORACLE, batch, build_lean, run


def policy(action, *, priority=1, name="r", scope="global"):
    rule = {"name": name, "when_type": None, "priority": priority, "action": action}
    return {"scope": scope, "default_action": "deny", "rules": [rule]}


def fallback(action):
    return {"scope": "global", "default_action": action, "rules": []}


def query(case, policies, strategy="deny_overrides"):
    return {"id": case, "request": "sample", "strategy": strategy, "policies": policies}


class ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build_lean()

    def test_action_encoding(self):
        table = {"allow": True, "warn": True, "log": True, "require_approval": False, "deny": False}
        inputs = [query(a, [policy(a)]) for a in table]
        expected = [
            {"id": a, "allowed": permitted, "action": a, "matched_rule": "r"}
            for a, permitted in table.items()
        ]
        self.assertEqual(batch([ORACLE], inputs), expected)

    def test_defaults(self):
        yes, no = fallback("allow"), fallback("deny")
        inputs = [query(str(i), ps) for i, ps in enumerate([[], [yes], [yes, no], [no, yes]])]
        results = batch([ORACLE], inputs)
        self.assertEqual([r["allowed"] for r in results], [False, True, False, False])
        self.assertTrue(all(r["matched_rule"] is None for r in results))

    def test_merged_and_blocking_actions(self):
        child = policy("allow")
        child["parents"] = [policy("deny"), policy("allow")]
        approval = policy("require_approval")
        permit = policy("allow", priority=100)
        results = batch([ORACLE], [query("merge", [child]), query("blocking", [permit, approval])])
        self.assertEqual([r["action"] for r in results], ["deny", "require_approval"])
        self.assertEqual([r["allowed"] for r in results], [False, False])

    def test_rejects_malformed_and_duplicate_cases(self):
        case = query("item", [policy("allow")])
        for bad in [[], [case, case], [{**case, "unknown": 0}], [query("bad", [], "unknown")]]:
            with self.subTest(bad=bad), self.assertRaisesRegex(RuntimeError, "exited 2"):
                batch([ORACLE], bad)
        with self.assertRaisesRegex(RuntimeError, "exited 2"):
            run(ORACLE, stdin="[")
