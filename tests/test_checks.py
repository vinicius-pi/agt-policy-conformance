"""The reporting gates must fail on stale, ambiguous or incomplete inputs."""

import unittest
from unittest.mock import patch

from run_conformance import compare
from runners.baselines import DIRECTORY, load_cases, load_public_advisory_cases, normalize
from runners.generated import CASE_COUNT, SEED, generate_cases
from runners.tools import ROOT, dotnet_runner


class GateTests(unittest.TestCase):
    def test_comparison_checks_every_field_and_type(self):
        _, _, expected = load_cases()
        for change in [
            {"matched_rule": "other"},
            {"action": "deny"},
            {"allowed": False},
            {"allowed": 1},
            {"id": "other"},
        ]:
            actual = [{**expected[0], **change}, *expected[1:]]
            with self.subTest(change=change), self.assertRaises(ValueError):
                compare("fixture", expected, actual)
        with self.assertRaises(ValueError):
            compare("fixture", expected, expected[:-1])
        with self.assertRaises(ValueError):
            compare("fixture", expected, list(reversed(expected)))

    def test_yaml_rejects_duplicate_or_unsupported_fields(self):
        document = (DIRECTORY / "ordinary.yaml").read_text(encoding="utf-8")
        for extra in ["name: duplicate", "extra: 0"]:
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                normalize(document + extra + "\n", "ordinary")

    def test_seeded_property_generator_is_deterministic_and_complete(self):
        sdk1, oracle1 = generate_cases(SEED, CASE_COUNT)
        sdk2, oracle2 = generate_cases(SEED, CASE_COUNT)
        self.assertEqual(sdk1, sdk2)
        self.assertEqual(oracle1, oracle2)
        self.assertEqual(len(sdk1), CASE_COUNT)
        self.assertEqual({c["strategy"] for c in sdk1}, {
            "priority_first_match", "deny_overrides", "allow_overrides", "most_specific_wins"
        })

    def test_public_advisory_cases_load_strictly(self):
        sdk, oracle = load_public_advisory_cases()
        self.assertEqual([c["id"] for c in sdk], ["advisory_warn", "advisory_log"])
        self.assertEqual([c["id"] for c in oracle], ["advisory_warn", "advisory_log"])

    @patch("runners.tools.shutil.which", return_value=None)
    def test_dotnet_skip_is_explicit_and_cannot_pass_required_mode(self, _which):
        self.assertIsNone(dotnet_runner(ROOT, False))
        with self.assertRaisesRegex(RuntimeError, "SDK is required"):
            dotnet_runner(ROOT, True)
