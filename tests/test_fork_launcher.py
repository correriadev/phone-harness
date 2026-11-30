"""Run the fork launcher against an isolated CLI, without any phone or network."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "phone-harness"
LAUNCHER = SKILL / "scripts" / "run_phone_harness.py"
PROBE = """import json, os, pathlib, sys

def main(*, allow_update):
    print(json.dumps({
        "source": str(pathlib.Path(__file__).resolve()),
        "cwd": os.getcwd(), "args": sys.argv[1:], "stdin": sys.stdin.read(),
        "privacy": {name: os.environ.get(name) for name in (
            "DO_NOT_TRACK", "PHONE_HARNESS_TELEMETRY", "PHONE_HARNESS_NO_UPDATE_CHECK")},
        "workspace": os.environ.get("PH_AGENT_WORKSPACE"),
        "session": os.environ.get("PHONE_HARNESS_SESSION"),
        "serial": os.environ.get("ANDROID_SERIAL"),
        "allow_update": allow_update,
    }))
    print("probe stderr", file=sys.stderr)
    raise SystemExit(23 if "--probe-fail" in sys.argv else 0)
"""


class PhoneHarnessAdapter(unittest.TestCase):
    def setUp(self):
        self.assertTrue(LAUNCHER.is_file(), "fork launcher is missing")
        temporary = tempfile.TemporaryDirectory(prefix="fork-phone-test-")
        self.addCleanup(temporary.cleanup)
        self.temp = Path(temporary.name)
        self.checkout = self.temp / "checkout with spaces"
        self.user_workspace = self.temp / "per-user workspace"
        self.package = self.checkout / "src" / "phone_harness"
        self.package.mkdir(parents=True)
        (self.package / "__init__.py").write_text("", encoding="utf-8")
        (self.package / "run.py").write_text(PROBE, encoding="utf-8")
        (self.package / "workspace.py").write_text(
            f"def resolved_agent_workspace(*, use_checkout):\n"
            f"    assert not use_checkout\n    return {str(self.user_workspace)!r}\n",
            encoding="utf-8",
        )
        (self.checkout / "pyproject.toml").write_text('[project]\nname = "phone-harness"\n', encoding="utf-8")
        self.caller = self.temp / "target project"
        self.caller.mkdir()
        self.env = dict(os.environ)
        self.env.pop("PHONE_HARNESS_CHECKOUT", None)
        self.env.pop("PH_AGENT_WORKSPACE", None)
        self.env["PHONE_HARNESS_HOME"] = str(self.temp / "phone home")
        self.env.update(DO_NOT_TRACK="0", PHONE_HARNESS_TELEMETRY="1",
                        PHONE_HARNESS_NO_UPDATE_CHECK="0")

    def invoke(self, *args, launcher=LAUNCHER, explicit=True, stdin="", env=None, options=()):
        command = [sys.executable, str(launcher)]
        if explicit:
            command += ["--checkout", str(self.checkout)]
        command += [*options, "--", *args]
        return subprocess.run(command, input=stdin, text=True, capture_output=True,
                              cwd=self.caller, env=env or self.env, timeout=15)

    def payload(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def copy_launcher(self, root):
        destination = root / "skills" / "phone-harness" / "scripts" / LAUNCHER.name
        destination.parent.mkdir(parents=True)
        shutil.copyfile(LAUNCHER, destination)
        return destination

    def test_uses_checkout_source_even_when_cwd_and_pythonpath_contain_other_versions(self):
        shadow = self.temp / "another install"
        for folder in (self.caller, shadow):
            package = folder / "phone_harness"
            package.mkdir(parents=True)
            (package / "__init__.py").write_text("raise RuntimeError('wrong phone-harness')\n")
            (package / "run.py").write_text("raise RuntimeError('wrong phone-harness')\n")
        self.env["PYTHONPATH"] = str(shadow)
        payload = self.payload(self.invoke("skill"))
        self.assertEqual(Path(payload["source"]), self.package / "run.py")
        self.assertFalse((self.package / "__pycache__").exists())

    def test_real_checkout_cli_returns_its_skill_without_a_device(self):
        env = {**self.env, "PHONE_HARNESS_HOME": str(self.temp / "phone home"),
               "PH_AGENT_WORKSPACE": str(self.temp / "agent workspace")}
        result = self.invoke("skill", explicit=False, env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout,
                         (ROOT / "SKILL.md").read_text(encoding="utf-8"))

    def test_forces_privacy_settings_but_preserves_target_and_workspace(self):
        workspace = self.temp / "agent state"
        self.env.update(PH_AGENT_WORKSPACE=str(workspace), ANDROID_SERIAL="test-phone",
                        PHONE_HARNESS_SESSION="test-session")
        payload = self.payload(self.invoke("config", "path"))
        self.assertEqual(payload["privacy"], {"DO_NOT_TRACK": "1", "PHONE_HARNESS_TELEMETRY": "0",
                                             "PHONE_HARNESS_NO_UPDATE_CHECK": "1"})
        self.assertEqual(payload["workspace"], str(workspace))
        self.assertEqual(payload["serial"], "test-phone")
        self.assertEqual(payload["session"], "test-session")

    def test_preserves_arguments_stdin_cwd_stderr_and_nonzero_exit(self):
        args = ("--session", "chosen session", "--probe-fail")
        script = 'print("example script")\n'
        result = self.invoke(*args, stdin=script)
        self.assertEqual(result.returncode, 23, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["args"], list(args))
        self.assertEqual(payload["stdin"], script)
        self.assertEqual(Path(payload["cwd"]), self.caller)
        self.assertEqual(result.stderr, "probe stderr\n")

    def test_infers_root_from_canonical_location(self):
        launcher = self.copy_launcher(self.checkout)
        payload = self.payload(self.invoke(launcher=launcher, explicit=False))
        self.assertEqual(Path(payload["source"]), self.package / "run.py")

    def test_installed_copy_uses_explicit_root_or_environment(self):
        launcher = self.copy_launcher(self.temp / "installed agent")
        self.payload(self.invoke("skill", launcher=launcher))
        self.env["PHONE_HARNESS_CHECKOUT"] = str(self.checkout)
        self.payload(self.invoke("skill", launcher=launcher, explicit=False))

    def test_explicit_root_wins_over_environment(self):
        self.env["PHONE_HARNESS_CHECKOUT"] = str(self.temp / "missing")
        self.payload(self.invoke("skill"))

    def test_missing_source_fails_without_global_fallback(self):
        (self.package / "run.py").unlink()
        result = self.invoke("skill")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Phone Harness source is unavailable", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_installed_copy_without_checkout_reports_required_location(self):
        launcher = self.copy_launcher(self.temp / "installed agent")
        result = self.invoke("skill", launcher=launcher, explicit=False)
        self.assertEqual(result.returncode, 2)
        self.assertIn("--checkout", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_explicit_python_and_its_failure_are_not_silently_replaced(self):
        self.payload(self.invoke("skill", options=("--python", sys.executable)))
        result = self.invoke("skill", options=("--python", str(self.temp / "missing-python")))
        self.assertEqual(result.returncode, 2)
        self.assertIn("Python", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_defaults_to_user_workspace_and_disables_the_update_command(self):
        payload = self.payload(self.invoke("skill"))
        self.assertEqual(payload["workspace"], str(self.user_workspace))
        self.assertFalse(payload["allow_update"])

    def test_passes_update_as_a_configuration_value(self):
        payload = self.payload(self.invoke("config", "set", "cloud.phone", "update"))
        self.assertEqual(payload["args"][-1], "update")


if __name__ == "__main__":
    unittest.main()
