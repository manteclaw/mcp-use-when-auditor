#!/usr/bin/env python3
"""Self-tests for use-when-audit.py (stdlib unittest, no network)."""
import importlib.util
import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

spec = importlib.util.spec_from_file_location(
    "use_when_audit", os.path.join(ROOT, "use-when-audit.py"))
audit_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit_mod)

FIX = os.path.join(ROOT, "fixtures")
CLI = os.path.join(ROOT, "use-when-audit.py")


def run_cli(*args):
    return subprocess.run([sys.executable, CLI, *args],
                          capture_output=True, text=True, timeout=60)


class TestAuditCore(unittest.TestCase):
    def test_full_coverage(self):
        items = audit_mod.tools_from_mcp_result(
            audit_mod.load_json_file(os.path.join(FIX, "tools-full.json")))
        covered, missing = audit_mod.audit(items)
        self.assertEqual(len(items), 3)
        self.assertEqual(missing, [])
        self.assertEqual(audit_mod.coverage_pct(covered, len(items)), 100.0)

    def test_missing_are_named(self):
        items = audit_mod.tools_from_mcp_result(
            audit_mod.load_json_file(os.path.join(FIX, "tools-missing.json")))
        covered, missing = audit_mod.audit(items)
        self.assertEqual(sorted(missing), ["empty_desc_tool", "mystery_tool"])
        self.assertEqual(len(covered), 1)

    def test_marker_is_case_insensitive_and_configurable(self):
        items = [{"name": "t", "description": "Data. USE WHEN testing."}]
        self.assertEqual(audit_mod.audit(items)[1], [])
        items2 = [{"name": "t", "description": "Data. Pick this for speed."}]
        self.assertEqual(audit_mod.audit(items2, marker="pick this for")[1], [])

    def test_catalog_mode(self):
        items = audit_mod.endpoints_from_catalog(
            audit_mod.load_json_file(os.path.join(FIX, "catalog-mixed.json")))
        covered, missing = audit_mod.audit(items)
        self.assertEqual([i for i in missing], ["/status"])
        self.assertEqual(len(covered), 1)

    def test_server_source_parse(self):
        items = audit_mod.tools_from_server_source(
            os.path.join(FIX, "server_fixture.py"))
        names = {i["name"] for i in items}
        self.assertEqual(names, {"alpha_lookup", "beta_report", "gamma_check"})
        covered, missing = audit_mod.audit(items)
        self.assertEqual(missing, ["beta_report"])
        self.assertEqual(sorted(covered), ["alpha_lookup", "gamma_check"])


class TestCliExitCodes(unittest.TestCase):
    def test_full_fixture_passes(self):
        r = run_cli("--file", os.path.join(FIX, "tools-full.json"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("3/3", r.stdout)

    def test_missing_fixture_fails_and_names_tools(self):
        r = run_cli("--file", os.path.join(FIX, "tools-missing.json"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("mystery_tool", r.stdout)
        self.assertIn("empty_desc_tool", r.stdout)
        self.assertIn("FAIL", r.stdout)

    def test_threshold_can_relax(self):
        r = run_cli("--file", os.path.join(FIX, "tools-missing.json"),
                    "--threshold", "30")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_json_report(self):
        r = run_cli("--file", os.path.join(FIX, "tools-full.json"), "--json")
        report = json.loads(r.stdout)
        self.assertTrue(report["pass"])
        self.assertEqual(report["coverage_pct"], 100.0)

    def test_missing_file_is_exit_2(self):
        r = run_cli("--file", os.path.join(FIX, "does-not-exist.json"))
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
