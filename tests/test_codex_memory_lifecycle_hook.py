"""Deterministic tests for the opt-in Codex command hook."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


HOOK = (
    Path(__file__).resolve().parents[1]
    / "integrations/codex/memory-lifecycle-hook.py"
)
MAX_INPUT = 16_384
AUDIT_DRIVER = """
import os
import runpy
import sys

hook, protected, violation = sys.argv[1:4]
sys.argv = [hook, *sys.argv[4:]]

def audit(event, args):
    forbidden = event.startswith(("socket.", "subprocess.")) or event in {
        "os.exec", "os.fork", "os.posix_spawn", "os.system", "os.mkdir",
        "os.remove", "os.rename", "os.rmdir", "os.link", "os.symlink",
    }
    if event == "open":
        path, mode, flags = args
        if isinstance(path, (str, bytes)):
            forbidden = forbidden or os.path.commonpath(
                [protected, os.path.abspath(os.fsdecode(path))]
            ) == protected
        forbidden = forbidden or bool(flags & (
            os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
        ))
    if forbidden:
        # Record the attempt before exiting, including calls the hook could catch.
        sys.__stderr__.write(violation + event)
        raise PermissionError(event)

sys.addaudithook(audit)
runpy.run_path(hook, run_name="__main__")
"""


class CodexMemoryLifecycleHookTests(unittest.TestCase):
    def setUp(self):
        fixture = tempfile.TemporaryDirectory(prefix="codex-memory-hook-")
        self.addCleanup(fixture.cleanup)
        self.root = Path(fixture.name).resolve()
        self.project = self.root / "project"
        self.project.mkdir()
        self.private = self.root / "private"
        self.private.mkdir()
        self.transcript = self.private / "transcript.jsonl"
        self.transcript.write_text("synthetic transcript sentinel", encoding="utf-8")
        self.store = self.private / "unavailable-server-store"
        self.env = {
            **os.environ,
            "LOCAL_MEMORY_HOME": str(self.store),
        }
        self.env["PATH"] = str(self.root / "no-executables")

    def event(self, **fields):
        return {
            "hook_event_name": "SessionStart",
            "source": "startup",
            "cwd": str(self.project),
            **fields,
        }

    def invoke(self, payload, *, enabled=True, root=None, driver=None):
        if isinstance(payload, dict):
            payload = json.dumps(payload).encode("utf-8")
        startup = [str(HOOK)] if driver is None else driver
        args = [str(Path(sys.executable).resolve()), "-I", *startup]
        args.extend(["--project-root", str(self.project if root is None else root)])
        if enabled:
            args.append("--enabled")
        result = subprocess.run(
            args,
            input=payload,
            capture_output=True,
            check=False,
            cwd=self.project,
            env=self.env,
            timeout=5,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, b"")
        return result.stdout

    def assert_advisory(self, reply):
        self.assertEqual(len(reply.splitlines()), 1)
        response = json.loads(reply)
        self.assertEqual(set(response), {"hookSpecificOutput"})
        output = response["hookSpecificOutput"]
        self.assertEqual(set(output), {"hookEventName", "additionalContext"})
        self.assertEqual(output["hookEventName"], "SessionStart")
        advice = output["additionalContext"]
        self.assertTrue(advice.startswith("Local memory lifecycle"))
        self.assertLess(len(advice.encode("utf-8")), 512)
        for term in ("store", "actor", "namespace", "unavailable"):
            self.assertIn(term, advice.lower())
        self.assertRegex(advice.lower(), r"opts? out")
        return advice

    def test_enabled_startup_emits_only_fixed_advisory(self):
        baseline = self.invoke(self.event())
        self.assert_advisory(baseline)
        event = self.event(
            transcript_path=str(self.transcript),
            prompt="synthetic prompt sentinel",
            credentials="synthetic token sentinel",
            tool_input={"argument": "synthetic argument sentinel"},
        )
        self.assertEqual(self.invoke(event), baseline)

    def test_missing_enable_flag_suppresses_advisory(self):
        self.assertEqual(self.invoke(self.event(), enabled=False), b"")

    def test_missing_or_invalid_events_fail_open(self):
        missing_cwd = self.event()
        del missing_cwd["cwd"]
        payloads = (
            b"",
            b"\xff",
            b"{}{}",
            b"[]",
            json.dumps(self.event())[:-1].encode() + b',"source":"startup"}',
            json.dumps(self.event(ignored=float("inf"))).encode("utf-8"),
            self.event(hook_event_name="Stop"),
            self.event(source="resume"),
            self.event(source="compact"),
            self.event(cwd=42),
            self.event(cwd="."),
            self.event(cwd="\x00"),
            missing_cwd,
        )
        for payload in payloads:
            with self.subTest(payload=payload):
                self.assertEqual(self.invoke(payload), b"")

    def test_input_size_boundary(self):
        event = json.dumps(self.event()).encode("utf-8")
        at_limit = event.ljust(MAX_INPUT, b" ")
        self.assert_advisory(self.invoke(at_limit))
        self.assertEqual(self.invoke(at_limit + b" "), b"")

    def test_exact_physical_scope_excludes_other_projects(self):
        nearby = self.root / "project-other"
        nested = self.project / "nested"
        sibling = self.root / "sibling"
        for folder in (nearby, nested, sibling):
            folder.mkdir()
        for path in (nearby, nested, sibling, self.transcript, self.store):
            with self.subTest(path=path.name):
                self.assertEqual(self.invoke(self.event(cwd=str(path))), b"")
        for root in (Path("."), self.store, self.transcript):
            with self.subTest(root=root.name):
                self.assertEqual(self.invoke(self.event(), root=root), b"")

        alias = self.root / "alias"
        alias.symlink_to(self.project, target_is_directory=True)
        self.assert_advisory(self.invoke(self.event(cwd=str(alias))))
        self.assert_advisory(self.invoke(self.event(), root=alias))
        alias.unlink()
        alias.symlink_to(sibling, target_is_directory=True)
        self.assertEqual(self.invoke(self.event(cwd=str(alias))), b"")
        alias.unlink()
        alias.symlink_to(alias, target_is_directory=True)
        self.assertEqual(self.invoke(self.event(cwd=str(alias))), b"")

    def test_startup_isolated_from_pythonpath(self):
        package = self.private / "json.py"
        package.write_text("raise RuntimeError('unexpected import')\n", encoding="utf-8")
        self.env["PYTHONPATH"] = str(self.private)
        self.assert_advisory(self.invoke(self.event()))

    def test_repeat_without_server_has_no_io_side_effects(self):
        before = sorted((path.relative_to(self.root), path.stat().st_size)
                        for path in self.root.rglob("*"))
        event = self.event(transcript_path=str(self.transcript))
        driver = ["-c", AUDIT_DRIVER, str(HOOK), str(self.private), "forbidden audit event: "]
        first = self.invoke(event, driver=driver)
        self.assert_advisory(first)
        self.assertEqual(self.invoke(event, driver=driver), first)
        after = sorted((path.relative_to(self.root), path.stat().st_size)
                       for path in self.root.rglob("*"))
        self.assertEqual(after, before)
        self.assertEqual(self.transcript.read_text(encoding="utf-8"),
                         "synthetic transcript sentinel")
        self.assertFalse(self.store.exists())


if __name__ == "__main__":
    unittest.main()
