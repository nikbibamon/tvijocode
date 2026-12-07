"""Offline tests for the oc-fast non-root worktree launcher."""
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import pwd
import stat
import tempfile
import unittest
from unittest import mock


MODULE = Path(__file__).with_name("oc-fast.py")
SPEC = importlib.util.spec_from_file_location("ocfast_module", MODULE)
ocfast = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(ocfast)


class OCFASTTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.worktrees = root / "worktrees"
        self.worktrees.mkdir()
        self.project = self.worktrees / "example-project"
        self.project.mkdir()
        (self.project / ".git").mkdir()
        self.config = root / "config"
        self.config.mkdir(mode=0o700)
        (self.config / "opencode.json").write_text("{}")
        self.fake = root / "fake-opencode"
        self.fake.write_text("#!/bin/sh\nprintf 'FAKE_PASS\\n'\n", encoding="utf-8")
        self.fake.chmod(0o755)
        self.router = root / "pick_model.py"
        self.router.write_text("print('deepinfra-glm53f/glm53f')\n", encoding="utf-8")
        self.env = {
            "OCFAST_EXPECTED_USER": pwd.getpwuid(os.geteuid()).pw_name,
            "OCFAST_WORKTREE_ROOT": str(self.worktrees),
            "OCFAST_CONFIG_DIR": str(self.config),
            "OCFAST_EXEC": str(self.fake),
            "OCFAST_ROUTE_SCRIPT": str(self.router),
        }

    def run_local(self, args):
        with mock.patch.dict(os.environ, self.env):
            b = io.StringIO()
            with contextlib.redirect_stdout(b):
                status = ocfast.main(args)
            return status, b.getvalue()

    def test_aliases_and_explicit_models(self):
        self.assertEqual(ocfast.MODELS["glm53f"], "deepinfra-glm53f/glm53f")
        self.assertEqual(ocfast.MODELS["orf"], "openrouter/ds41f-or-floor")
        with self.assertRaises(SystemExit):
            ocfast.route_model("not-a-model", route_script=self.router)
        self.assertEqual(ocfast.route_model("auto", route_script=self.router),
                         "deepinfra-glm53f/glm53f")

    def test_reject_project_traversal_and_links(self):
        with self.assertRaises(SystemExit):
            ocfast.worktree("../other", self.worktrees)
        fake = self.worktrees / "link-test"
        fake.symlink_to(self.project, target_is_directory=True)
        with self.assertRaises(SystemExit):
            ocfast.worktree("link-test", self.worktrees)

    def test_refuse_root_identity(self):
        with mock.patch.object(ocfast.os, "geteuid", return_value=0):
            with self.assertRaises(SystemExit):
                ocfast.ensure_identity("root")

    @unittest.skipIf(os.geteuid() == 0, "non-root CI required for executable smoke")
    def test_dry_run_never_calls_model(self):
        rc, out = self.run_local(["example-project", "run", "--model", "ds41f",
                                  "--task", "No paid calls", "--dry-run"])
        self.assertEqual(rc, 0)
        d = json.loads(out)
        self.assertEqual(d["status"], "dry_run")
        self.assertEqual(d["model"], "deepinfra-ds41f/ds41f")
        self.assertNotIn("No paid calls", out)

    @unittest.skipIf(os.geteuid() == 0, "non-root CI required for executable smoke")
    def test_offline_mock_run_produces_bounded_private_receipt(self):
        rc, out = self.run_local(["example-project", "run", "--model", "glm53f",
                                  "--task", "Secret-test-prompt"])
        self.assertEqual(rc, 0)
        result = json.loads(out)
        receipt = Path(result["receipt"])
        data = json.loads(receipt.read_text())
        self.assertEqual(data["status"], "done")
        self.assertIsNone(data["cost_usd"])
        self.assertEqual(data["cost_status"], "unknown")
        self.assertNotIn("Secret-test-prompt", receipt.read_text())
        self.assertEqual(stat.S_IMODE(receipt.stat().st_mode), 0o600)
        out_file = receipt.parent / data["stdout_file"]
        self.assertEqual(out_file.read_text(), "FAKE_PASS\n")
        self.assertEqual(stat.S_IMODE(out_file.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE((self.project / ".ocfast" / "cache").stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE((self.project / ".ocfast" / "tmp").stat().st_mode), 0o700)
        self.assertTrue((self.project / ".ocfast" / "cache" / "npm").is_dir())
        self.assertTrue((self.project / ".ocfast" / "cache" / "pip").is_dir())

    @unittest.skipIf(os.geteuid() == 0, "non-root CI required for executable smoke")
    def test_missing_project_config_cannot_run(self):
        (self.config / "opencode.json").unlink()
        with self.assertRaises(SystemExit):
            self.run_local(["example-project", "run", "--model", "ds41f",
                            "--task", "test", "--dry-run"])

    def test_short_debug_logs_cap_retained_bytes(self):
        temp = Path(self.tmp.name) / "big-local-log"
        with open(temp, "xb+") as stream:
            stream.write(b"A" * 22000 + b"TAIL")
            ocfast.trim_log(stream, 8192)
        content = temp.read_bytes()
        self.assertEqual(len(content), 8192)
        self.assertTrue(content.endswith(b"TAIL"))

    def test_permission_profile_allows_local_work_and_denies_escape(self):
        profile = json.loads(Path(__file__).with_name("autonomous-permissions.fragment.json").read_text())
        rules = profile["permissions"]
        self.assertIn({"action": "edit", "resource": "*", "effect": "allow"}, rules)
        self.assertIn({"action": "shell", "resource": "*", "effect": "allow"}, rules)
        self.assertIn({"action": "external_directory", "resource": "*", "effect": "deny"}, rules)
        self.assertEqual(profile["model"], "{env:OPENCODE_MODEL}")
        self.assertEqual(profile["agents"]["build"]["steps"], 10)
        self.assertIn({"action": "subagent", "resource": "*",
                       "effect": "deny"}, rules)
        policies = profile["policies"]
        self.assertIn({"action": "tool.use", "resource": "question:*",
                       "effect": "deny"}, policies)
        self.assertIn({"action": "tool.use", "resource": "external_directory:*",
                       "effect": "deny"}, policies)


if __name__ == "__main__":
    unittest.main()
