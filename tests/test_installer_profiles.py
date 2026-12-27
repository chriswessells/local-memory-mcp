"""Exercise installer profiles against disposable Git projects and local release fixtures."""

import hashlib
import io
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[1]
INSTALLER = REPO / "install.sh"
HELPER = REPO / "scripts/install-client-profile.py"
SOURCE_INSTRUCTIONS = REPO / "integrations/codex/AGENTS.md"
SOURCE_SKILL = REPO / "skills/persistent-memory"
SOURCE_HOOK = REPO / "integrations/codex/memory-lifecycle-hook.py"
SKILL_PATH = Path(".agents/skills/persistent-memory")
PYTHON = Path(sys.executable).resolve()
BASH = shutil.which("bash")
GIT = shutil.which("git")
BINARY_NAME = "local-memory-mcp"
BINARY_BYTES = b"#!/bin/sh\nprintf '%s\\n' 'synthetic release binary'\n"
TOKEN = re.compile(r"^Approval token: ([0-9a-f]{64})\s*$", re.MULTILINE)
CRASH_STATUS = 77

DOWNLOAD_STUB = """#!/bin/sh
set -eu
while [ "$#" -gt 0 ]; do
    case "$1" in
        -o) output=$2; shift ;;
        https://github.com/chriswessells/local-memory-mcp/releases/latest/download/*)
            asset=${1##*/} ;;
    esac
    shift
done
case "$asset" in
    local-memory-mcp-*.tar.gz|SHA256SUMS.txt) ;;
    *) exit 91 ;;
esac
printf '%s\\n' "$asset" >> "$FIXTURE_DOWNLOAD_LOG"
exec cp "$FIXTURE_RELEASE/$asset" "$output"
"""

CRASH_DRIVER = """
from pathlib import Path
import os
import runpy
import sys

helper, event_name, leaf, marker = sys.argv[1:5]

def stop_after(event, path):
    path = Path(path)
    if event == event_name and (leaf == "*" or path.name == leaf):
        Path(marker).write_text(str(path), encoding="utf-8")
        os._exit(77)

installer = runpy.run_path(helper, run_name="fixture_installer")
raise SystemExit(installer["main"](sys.argv[5:], on_event=stop_after))
"""

UNSUPPORTED_PLATFORM_DRIVER = """
import os
import runpy
import sys
from unittest.mock import patch

helper = runpy.run_path(sys.argv[1], run_name="fixture_installer")
with patch.object(os, "uname", return_value=os.uname_result(("FreeBSD", "", "", "", "arm64"))):
    raise SystemExit(helper["main"](sys.argv[2:]))
"""


def snapshot(root):
    """Compare content, type and permissions without following redirected fixtures."""
    entries = {}
    for path in sorted(root.rglob("*")):
        attributes = path.lstat()
        mode = stat.S_IMODE(attributes.st_mode)
        if path.is_symlink():
            value = ("link", mode, os.readlink(path))
        elif path.is_dir():
            value = ("dir", mode)
        else:
            value = ("file", mode, path.read_bytes())
        entries[path.relative_to(root)] = (*value, attributes.st_uid, attributes.st_gid)
    return entries


@unittest.skipUnless(sys.platform in ("linux", "darwin"), "installer profiles are POSIX")
class InstallerProfileTests(unittest.TestCase):
    def setUp(self):
        # Advanced rejects shared writable ancestry, even if its immediate state
        # directory is 0700. Place the entire fixture in the checkout instead.
        temporary = tempfile.TemporaryDirectory(prefix=".installer-profile-test-", dir=REPO)
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.project = self.root / "project with spaces"
        self.state = self.root / "private state"
        self.install_dir = self.root / "installed binaries"
        self.bin = self.root / "tools"
        self.release = self.root / "release"
        self.home = self.root / "home"
        self.work = self.root / "work"
        self.memory_home = self.root / "memory-store"
        for directory in (
            self.project, self.state, self.install_dir, self.bin, self.release,
            self.home, self.work, self.memory_home,
        ):
            directory.mkdir(mode=0o700)

        self.binary = self.install_dir / BINARY_NAME
        self.download_log = self.root / "downloads.log"
        self.codex_called = self.root / "codex-executed"
        self.crash_marker = self.root / "crash-path"
        self.env = {
            "PATH": os.pathsep.join((str(self.bin), "/usr/bin", "/bin")),
            "HOME": str(self.home),
            "TMPDIR": str(self.work),
            "INSTALL_DIR": str(self.install_dir),
            "LOCAL_MEMORY_HOME": str(self.memory_home),
            "CODEX_HOME": str(self.home / ".codex"),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "LC_ALL": "C",
            "FIXTURE_RELEASE": str(self.release),
            "FIXTURE_DOWNLOAD_LOG": str(self.download_log),
            "FIXTURE_CODEX_EXECUTED": str(self.codex_called),
        }
        self.assertIsNotNone(BASH, "Bash is required")
        self.assertIsNotNone(GIT, "Git is required")
        subprocess.run(
            [GIT, "init", "--quiet", "--template=", str(self.project)],
            cwd=self.root, env=self.env, check=True, timeout=10, capture_output=True,
        )
        (self.bin / "git").symlink_to(Path(GIT).resolve())
        (self.bin / "python3").symlink_to(PYTHON)
        self.stub("curl", DOWNLOAD_STUB)
        self.stub("wget", "#!/bin/sh\nexit 92\n")
        self.stub(
            "codex",
            "#!/bin/sh\nprintf 'called\\n' > \"$FIXTURE_CODEX_EXECUTED\"\nexit 93\n",
        )
        self.stub(
            "uname",
            '#!/bin/sh\ncase "$1" in -s) echo Linux;; -m) echo x86_64;; *) exit 94;; esac\n',
        )
        self.tarball = self.release / "local-memory-mcp-x86_64-unknown-linux-gnu.tar.gz"
        with tarfile.open(self.tarball, "w:gz") as archive:
            member = tarfile.TarInfo(BINARY_NAME)
            member.mode = 0o755
            member.size = len(BINARY_BYTES)
            archive.addfile(member, io.BytesIO(BINARY_BYTES))
        self.write_checksum(hashlib.sha256(self.tarball.read_bytes()).hexdigest())

    def stub(self, name, content):
        path = self.bin / name
        path.write_text(content, encoding="utf-8")
        path.chmod(0o755)
        return path

    def write_checksum(self, sha):
        (self.release / "SHA256SUMS.txt").write_text(
            f"{sha}  {self.tarball.name}\n", encoding="utf-8",
        )

    def write(self, root, relative, data, mode=0o644):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        path.chmod(mode)
        return path

    def install(self, *args, status=0, env=None, via_stdin=False, umask=-1):
        if via_stdin:
            command = [BASH, "-s", "--", *args]
            stdin = INSTALLER.read_bytes()
        else:
            command = [BASH, str(INSTALLER), *args]
            stdin = None
        return self.run_command(command, status=status, env=env, payload=stdin, umask=umask)

    def run_command(self, command, *, status, env=None, payload=None, umask=-1):
        stdin_args = {"stdin": subprocess.DEVNULL} if payload is None else {"input": payload}
        run = subprocess.run(
            command, cwd=self.root, env=self.env if env is None else env,
            timeout=20, capture_output=True, check=False, umask=umask, **stdin_args,
        )
        result = (run.stdout + run.stderr).decode("utf-8", errors="replace")
        if status is None:
            self.assertNotEqual(run.returncode, 0, result)
        else:
            self.assertEqual(run.returncode, status, result)
        self.assertFalse(self.codex_called.exists(), "installer executed the Codex sentinel")
        return result

    def args(self, profile="standard", action="install", *, client="codex", version="0.180.0"):
        args = [
            "--profile", profile, "--client", client, "--project-root", str(self.project),
            "--state-dir", str(self.state),
        ]
        if action != "install":
            args.insert(0, f"--{action}")
        elif version is not None:
            args.extend(("--codex-version", version))
        return args

    def preview(self, args, *, umask=-1):
        before = snapshot(self.root)
        output = self.install(*args, umask=umask)
        self.assertEqual(snapshot(self.root), before, "preview changed a fixture path")
        match = TOKEN.search(output)
        self.assertIsNotNone(match, output)
        return match.group(1), output

    def apply(self, args, *, umask=-1):
        token, _ = self.preview(args, umask=umask)
        return self.install(*args, "--approve", token, umask=umask)

    def rejects_without_writes(self, args):
        before = snapshot(self.root)
        output = self.install(*args, status=None)
        self.assertEqual(snapshot(self.root), before, output)
        return output

    def assert_installed_skill(self):
        actual = snapshot(self.project / SKILL_PATH)
        expected = snapshot(SOURCE_SKILL)
        self.assertEqual(set(actual), set(expected))
        for path, signature in expected.items():
            self.assertEqual(actual[path][0], signature[0], str(path))
            if signature[0] == "file":
                self.assertEqual(actual[path][2], signature[2], str(path))

    def assert_binary(self, output):
        self.assertEqual(self.binary.read_bytes(), BINARY_BYTES)
        self.assertTrue(os.access(self.binary, os.X_OK))
        self.assertIn(str(self.binary), output)
        self.assertIn("local-memory", output)

    def populate_client(self):
        members = {
            "AGENTS.md": b"# Existing instructions without trailing newline",
            ".agents/skills/other/SKILL.md": b"existing user skill\n",
            ".codex/config.toml": b"approval_policy = 'on-request'\n[mcp_servers.unrelated]\ncommand = '/example'\n",
        }
        for name, bytes_ in members.items():
            self.write(self.project, name, bytes_)
        self.write(self.home, ".codex/config.toml", b"existing trust and approval settings\n")
        self.write(self.home, ".codex/trust.json", b'{"existing":true}\n', mode=0o600)
        self.write(self.memory_home, "memory.db", b"synthetic stored memories\n")
        hooks = {
            "hooks": {
                "SessionStart": [
                    {"matcher": "^resume$", "hooks": [{"type": "command", "command": "trusted-existing"}]},
                ],
                "Stop": [],
            },
            "unrelated": {"keep": [True, 123, "json member"]},
        }
        hook_bytes = (json.dumps(hooks, indent=4) + "\n").encode()
        self.write(self.project, ".codex/hooks.json", hook_bytes, mode=0o640)
        return hooks

    def crash(self, args, event, leaf="*", *, umask=-1):
        token, _ = self.preview(args, umask=umask)
        command = [
            str(PYTHON), "-I", "-c", CRASH_DRIVER, str(HELPER), event,
            leaf, str(self.crash_marker), *args, "--approve", token,
        ]
        self.run_command(command, status=CRASH_STATUS, umask=umask)
        return Path(self.crash_marker.read_text(encoding="utf-8"))

    def test_basic_unattended_checkoutless_stream_and_explicit_profile(self):
        # AC-1. An unusable Python/Git/Codex would leave a sentinel if invoked.
        for name in ("python3", "git"):
            (self.bin / name).unlink()
            self.stub(name, '#!/bin/sh\nprintf \'called\\n\' > "$FIXTURE_CODEX_EXECUTED"\nexit 93\n')
        self.populate_client()
        protected = {path: snapshot(path) for path in (self.project, self.home, self.state, self.memory_home)}
        for args in ((), ("--profile", "basic")):
            with self.subTest(args=args):
                output = self.install(*args, via_stdin=True)
                self.assert_binary(output)
                for path, before in protected.items():
                    self.assertEqual(snapshot(path), before)
                self.binary.unlink()
        self.assertEqual(
            self.download_log.read_text(encoding="utf-8").splitlines(),
            [self.tarball.name, "SHA256SUMS.txt"] * 2,
        )

    def test_bad_release_checksum_stops_before_any_install(self):
        # AC-1, AC-5. Cover both direct Basic and approved managed staging.
        self.write_checksum("0" * 64)
        protected = {path: snapshot(path) for path in (self.project, self.home, self.state, self.install_dir)}
        self.assertIn("checksum", self.install(status=None).lower())
        args = self.args()
        token, _ = self.preview(args)
        self.assertIn("checksum", self.install(*args, "--approve", token, status=None).lower())
        for path, before in protected.items():
            self.assertEqual(snapshot(path), before)

    def test_help_and_standard_install_target_effective_root_instructions(self):
        # AC-2, AC-5. Both candidates exist and only the effective override changes.
        self.populate_client()
        override = self.write(self.project, "AGENTS.override.md", b"# Effective project instructions", mode=0o640)
        standard = self.args()
        before = snapshot(self.root)
        help_text = self.install("--help").lower()
        for term in ("basic", "standard", "advanced", "recommend"):
            self.assertIn(term, help_text)
        self.assertEqual(snapshot(self.root), before)

        token, preview = self.preview(standard)
        for expected in (str(self.project), str(self.state), str(override), str(self.binary)):
            self.assertIn(expected, preview)
        self.assertIn("standard", preview.lower())
        self.assertIn("codex", preview.lower())
        self.assertNotIn("Effective project instructions", preview)
        output = self.install(*standard, "--approve", token)
        self.assert_binary(output)
        self.assert_installed_skill()
        self.assertTrue(override.read_bytes().startswith(b"# Effective project instructions"))
        self.assertIn(SOURCE_INSTRUCTIONS.read_bytes().rstrip(), override.read_bytes())
        self.assertEqual(stat.S_IMODE(override.stat().st_mode), 0o640)
        before_project = snapshot_from_prefix(before, self.project.relative_to(self.root))
        baseline = snapshot(self.project)
        self.assertEqual(
            {key: baseline[key] for key in before_project if key != Path("AGENTS.override.md")},
            {key: value for key, value in before_project.items() if key != Path("AGENTS.override.md")},
        )
        for path in (self.home, self.memory_home):
            self.assertEqual(snapshot(path), snapshot_from_prefix(before, path.relative_to(self.root)))

    def test_advanced_adds_one_reviewable_scoped_hook_and_removes_only_owned_files(self):
        # AC-3, AC-5, AC-6. Verify the actual command without running it.
        original_hooks = self.populate_client()
        hook_path = self.project / ".codex/hooks.json"
        hook_attributes = hook_path.stat()
        project_before = snapshot(self.project)
        home_before = snapshot(self.home)
        state_before = snapshot(self.state)
        memory_before = snapshot(self.memory_home)
        args = self.args("advanced")
        token, preview = self.preview(args)
        self.assertIn(str(hook_path), preview)
        self.assertIn("memory-lifecycle-hook.py", preview)
        self.assert_binary(self.install(*args, "--approve", token))
        self.assert_installed_skill()

        installed_hook_attributes = hook_path.stat()
        self.assertEqual(
            (installed_hook_attributes.st_uid, installed_hook_attributes.st_gid),
            (hook_attributes.st_uid, hook_attributes.st_gid),
        )
        hooks = json.loads(hook_path.read_bytes())
        self.assertEqual(hooks["unrelated"], original_hooks["unrelated"])
        self.assertEqual(hooks["hooks"]["Stop"], original_hooks["hooks"]["Stop"])
        initial_startup = original_hooks["hooks"]["SessionStart"]
        startup = hooks["hooks"]["SessionStart"]
        self.assertEqual(startup[:-1], initial_startup)
        self.assertEqual(startup[-1]["matcher"], "^startup$")
        self.assertEqual(len(startup[-1]["hooks"]), 1)
        hook = startup[-1]["hooks"][0]
        self.assertEqual(hook["type"], "command")
        self.assertEqual(hook["timeout"], 2)
        command = shlex.split(hook["command"])
        self.assertEqual(command[:2], [str(PYTHON), "-I"])
        adapter = Path(command[2])
        self.assertTrue(adapter.is_relative_to(self.state), command)
        self.assertEqual(adapter.read_bytes(), SOURCE_HOOK.read_bytes())
        self.assertEqual(command[3:], ["--project-root", str(self.project), "--enabled"])
        self.assertEqual(snapshot(self.home), home_before)
        self.assertEqual(snapshot(self.memory_home), memory_before)

        active = snapshot(self.root)
        self.apply(args)
        self.assertEqual(snapshot(self.root), active, "repeat advanced install should do no writes")
        self.assertRegex(self.rejects_without_writes(self.args()), "(?i)remove")
        self.apply(self.args("advanced", "remove"))
        self.assertEqual(snapshot(self.project), project_before)
        self.assertEqual(snapshot(self.state), state_before)
        self.assertEqual(snapshot(self.home), home_before)
        self.assertEqual(snapshot(self.memory_home), memory_before)
        self.assertEqual(self.binary.read_bytes(), BINARY_BYTES)

    def test_preview_cancellation_wrong_token_and_changed_project_preserve_files(self):
        # AC-4. Read-only preview is cancellation; stale authorizations cannot be replayed.
        path = self.write(self.project, "AGENTS.md", b"version one\n")
        args = self.args()
        first_token, preview = self.preview(args)
        self.assertIn(str(path), preview)
        self.assertIn(str(self.state), preview)
        self.assertFalse(self.download_log.exists())
        self.rejects_without_writes([*args, "--approve", "0" * 64])
        alternate = self.root / "other project"
        alternate.mkdir()
        subprocess.run(
            [GIT, "init", "--quiet", "--template=", str(alternate)],
            cwd=self.root, env=self.env, check=True, timeout=10, capture_output=True,
        )
        other_args = [str(alternate) if value == str(self.project) else value for value in args]
        self.rejects_without_writes([*other_args, "--approve", first_token])
        path.write_bytes(b"version two\n")
        self.rejects_without_writes([*args, "--approve", first_token])
        second_token, _ = self.preview(args)
        self.assertNotEqual(first_token, second_token)
        self.assertFalse(self.download_log.exists())

    def test_binary_destination_changes_invalidate_approval(self):
        # AC-4, AC-5. Compare leaf preconditions and reject redirected or directory leaves.
        args = self.args()
        token, _ = self.preview(args)
        self.binary.write_bytes(b"existing but not approved\n")
        self.rejects_without_writes([*args, "--approve", token])
        self.binary.unlink()
        user_dir = self.root / "unrelated directory"
        user_dir.mkdir()
        for shape in ("directory", "symlink"):
            with self.subTest(shape=shape):
                if shape == "directory":
                    self.binary.mkdir()
                else:
                    self.binary.symlink_to(user_dir, target_is_directory=True)
                output = self.rejects_without_writes([*args, "--approve", token])
                self.assertIn(str(self.binary), output)
                self.assertFalse(self.download_log.exists())
                if shape == "directory":
                    self.binary.rmdir()
                else:
                    self.binary.unlink()

    def test_conflicting_project_configuration_fails_before_client_writes(self):
        # AC-5. Test existing ownership, redirected target and invalid Advanced JSON.
        self.populate_client()
        self.write(self.project, SKILL_PATH / "SKILL.md", b"unowned sentinel\n")
        self.assertIn("persistent-memory", self.rejects_without_writes(self.args()))
        shutil.rmtree(self.project / SKILL_PATH)
        instructions = self.project / "AGENTS.md"
        instructions.rename(self.root / "existing instructions")
        instructions.symlink_to(self.root / "existing instructions")
        self.assertIn("AGENTS.md", self.rejects_without_writes(self.args()))
        instructions.unlink()
        (self.root / "existing instructions").rename(instructions)
        hook_path = self.project / ".codex/hooks.json"
        for invalid in (b"{broken", b'{"hooks":{},"hooks":{}}'):
            with self.subTest(invalid=invalid):
                hook_path.write_bytes(invalid)
                self.assertIn("hooks.json", self.rejects_without_writes(self.args("advanced")))
        self.assertFalse(self.download_log.exists())

    def test_oversized_generated_hooks_are_rejected_before_binary_download(self):
        # AC-5, AC-7. The existing valid compact input fits the snapshot limit.
        # Expansion from formatted output cannot produce an unreadable journal.
        limit = 1024 * 1024
        hooks = {"hooks": {"SessionStart": []}, "unrelated": {"values": [0] * 160_000}}
        compact = json.dumps(hooks, separators=(",", ":")).encode()
        self.assertLess(len(compact), limit)
        self.assertGreater(len(json.dumps(hooks, indent=2).encode()), limit)
        path = self.write(self.project, ".codex/hooks.json", compact)
        output = self.rejects_without_writes(self.args("advanced"))
        self.assertIn(str(path), output)
        self.assertRegex(output, "(?i)(large|size|limit)")
        self.assertFalse(self.download_log.exists())

    @unittest.skipUnless(sys.platform == "darwin", "macOS extended ACL fixture")
    def test_existing_access_control_list_is_preserved_on_rejected_replacement(self):
        # AC-5. Numeric mode alone cannot represent macOS ACL restrictions.
        path = self.write(self.project, "AGENTS.md", b"restricted local instructions\n")
        changed = subprocess.run(
            ["/bin/chmod", "+a", "everyone deny write", str(path)],
            check=False, capture_output=True, timeout=10,
        )
        if changed.returncode != 0 and b"not supported" in changed.stderr.lower():
            self.skipTest("fixture filesystem does not support macOS ACLs")
        self.assertEqual(changed.returncode, 0, changed.stderr)
        command = ["/bin/ls", "-le", str(path)]
        before = subprocess.check_output(command, timeout=10)
        self.assertIn(b" deny write", before)
        output = self.rejects_without_writes(self.args())
        self.assertIn(str(path), output)
        self.assertIn("acl", output.lower())
        self.assertEqual(subprocess.check_output(command, timeout=10), before)
        self.assertFalse(self.download_log.exists())

    def test_replacement_and_removal_preserve_existing_instruction_group(self):
        # AC-4, AC-5, AC-6. Mode 0640 grants read to the specific existing group.
        # The authorized copy must preserve that group through both replacements.
        source = b"shared project instructions\n"
        path = self.write(self.project, "AGENTS.md", source, mode=0o640)
        original = path.stat()
        groups = set(os.getgroups()) - {original.st_gid, os.getegid()}
        args = self.args()
        stale_token, _ = self.preview(args)
        for group in sorted(groups):
            try:
                os.chown(path, -1, group)
            except PermissionError:
                continue
            break
        else:
            self.skipTest("fixture user cannot assign a different supplementary group")

        self.assertEqual(path.stat().st_gid, group)
        self.rejects_without_writes([*args, "--approve", stale_token])
        self.assertFalse(self.download_log.exists())
        self.apply(args)
        self.assertIn(SOURCE_INSTRUCTIONS.read_bytes().rstrip(), path.read_bytes())
        expected = (original.st_uid, group, 0o640)
        installed = path.stat()
        self.assertEqual((installed.st_uid, installed.st_gid, stat.S_IMODE(installed.st_mode)), expected)

        self.apply(self.args(action="remove"))
        self.assertEqual(path.read_bytes(), source)
        restored = path.stat()
        self.assertEqual((restored.st_uid, restored.st_gid, stat.S_IMODE(restored.st_mode)), expected)

    def test_advanced_refuses_executable_path_below_writable_ancestor(self):
        # AC-3, AC-5. The private leaf cannot make a writable parent trustworthy.
        shared = self.state.parent / "shared"
        shared.mkdir()
        shared.chmod(0o775)
        self.state.rename(shared / "private")
        self.state = shared / "private"
        output = self.rejects_without_writes(self.args("advanced"))
        self.assertRegex(output, "(?i)(trust|writ|permission)")
        self.assertFalse(self.download_log.exists())

    def test_standard_repeat_and_removal_work_after_codex_is_gone(self):
        # AC-6. Reapply is idempotent and removal no longer requires the executable.
        before = snapshot(self.project)
        args = self.args()
        self.apply(args)
        installed = snapshot(self.root)
        self.apply(args)
        self.assertEqual(snapshot(self.root), installed)

        (self.bin / "codex").unlink()
        remove = self.args(action="remove")
        token, _ = self.preview(remove)
        self.rejects_without_writes([*remove, "--approve", "0" * 64])
        self.install(*remove, "--approve", token)
        self.assertEqual(snapshot(self.project), before)
        self.assertEqual(self.binary.read_bytes(), BINARY_BYTES)
        after = snapshot(self.root)
        self.apply(remove)
        self.assertEqual(snapshot(self.root), after)

    def test_removal_preserves_user_edits_and_reports_conflicting_path(self):
        # AC-6. An edited managed file must remain untouched along with siblings.
        self.apply(self.args())
        path = self.project / SKILL_PATH / "references/examples.md"
        path.write_bytes(path.read_bytes() + b"\nuser notes\n")
        output = self.rejects_without_writes(self.args(action="remove"))
        self.assertIn(str(path), output)

    def test_reapply_detects_new_override_without_preventing_removal(self):
        # AC-6. A newly effective file shadows an unchanged managed AGENTS.md.
        self.apply(self.args())
        path = self.write(self.project, "AGENTS.override.md", b"new user override\n")
        output = self.rejects_without_writes(self.args())
        self.assertIn(str(path), output)
        self.apply(self.args(action="remove"))
        self.assertEqual(path.read_bytes(), b"new user override\n")
        self.assertFalse((self.project / "AGENTS.md").exists())

    def test_interrupted_apply_resumes_even_after_codex_is_gone(self):
        # AC-7. At least one client mutation is durable before process exit.
        changed = self.crash(self.args(), "after_change")
        self.assertTrue(changed.is_relative_to(self.project), changed)
        self.assertTrue(changed.exists())
        self.assertIn("--recover", self.rejects_without_writes(self.args()))
        (self.bin / "codex").unlink()
        self.apply(self.args(action="recover"))
        self.assert_installed_skill()
        self.assertIn(
            SOURCE_INSTRUCTIONS.read_bytes().rstrip(),
            (self.project / "AGENTS.md").read_bytes(),
        )
        self.apply(self.args(action="remove"))
        self.assertFalse((self.project / "AGENTS.md").exists())

    def test_interrupted_removal_resumes_even_after_codex_is_gone(self):
        # AC-7. Forward recovery leaves a consistent removed profile and existing files.
        self.populate_client()
        before = snapshot(self.project)
        self.apply(self.args())
        (self.bin / "codex").unlink()
        changed = self.crash(self.args(action="remove"), "after_change")
        self.assertTrue(changed.is_relative_to(self.project), changed)
        self.apply(self.args(action="recover"))
        self.assertEqual(snapshot(self.project), before)
        self.assertEqual(snapshot(self.state), {})
        self.assertEqual(self.binary.read_bytes(), BINARY_BYTES)

    def assert_directory_recovery(self, event, *, published):
        path = self.crash(self.args(), event, SKILL_PATH.name, umask=0o022)
        self.assertEqual(path, self.project / SKILL_PATH)
        self.assertEqual(path.exists(), published)
        self.assertFalse((path / "references").exists())
        self.apply(self.args(action="recover"), umask=0o077)
        self.assert_installed_skill()
        for directory in (path, path / "references"):
            self.assertEqual(stat.S_IMODE(directory.stat().st_mode), 0o755, str(directory))
        self.apply(self.args(action="remove"))
        self.assertFalse(path.exists(), "recovered skill directory lost installer ownership")
        self.apply(self.args(), umask=0o022)
        self.assert_installed_skill()

    def test_recover_directory_after_inode_registration_before_publication(self):
        # AC-7. Use the recorded mode even when the recovery process is stricter.
        self.assert_directory_recovery("directory_staged", published=False)

    def test_recover_directory_at_publication_keeps_removal_and_reinstall_safe(self):
        # AC-6, AC-7. Preserve recorded ownership across the publication boundary.
        self.assert_directory_recovery("directory_published", published=True)

    def test_recovery_reports_intervening_user_edit_without_touching_it(self):
        # AC-7. A change after the completed write cannot become installer-owned.
        path = self.crash(self.args(), "after_change", "AGENTS.md")
        self.assertEqual(path, self.project / "AGENTS.md")
        path.write_bytes(b"intervening user edit\n")
        output = self.rejects_without_writes(self.args(action="recover"))
        self.assertIn(str(path), output)
        self.assertRegex(output, "(?i)(conflict|edit|manual)")

    def test_recovery_finishes_an_identity_bound_partial_scratch_write(self):
        # AC-7. This crash lands during a write, before any atomic rename.
        scratch = self.crash(self.args(), "scratch_written")
        self.assertTrue(scratch.is_relative_to(self.project), scratch)
        self.assertTrue(scratch.is_file())
        self.assertGreater(scratch.stat().st_size, 0)
        self.assertFalse((self.project / "AGENTS.md").exists())
        self.apply(self.args(action="recover"))
        self.assertFalse(scratch.exists())
        self.assert_installed_skill()

    def test_recovery_preserves_substituted_scratch_file(self):
        # AC-7. An unknown inode with the same reserved name does not confer ownership.
        scratch = self.crash(self.args(), "scratch_written")
        replaced = scratch.parent / "user-replacement"
        replaced.write_bytes(b"intervening user file\n")
        replaced.replace(scratch)
        identity = scratch.stat().st_ino
        recover = self.args(action="recover")
        token, output = self.preview(recover)
        self.assertIn(str(scratch), output)
        self.assertRegex(output, "(?i)preserv")
        self.install(*recover, "--approve", token)
        self.assertEqual(scratch.stat().st_ino, identity)
        self.assertEqual(scratch.read_bytes(), b"intervening user file\n")
        self.assert_installed_skill()

    def test_invalid_profiles_options_and_missing_prerequisites_do_not_apply(self):
        # AC-4, AC-8. Failure cannot fall through to the server-only installer.
        checks = (
            (["--profile", "custom"], "(?i)profile"),
            (self.args(client="kiro"), "(?i)kiro"),
            (self.args(client="claude-code"), "(?i)claude"),
            (self.args(version="0.1.0"), "(?i)(0\\.1\\.0|version)"),
            (self.args(version=None), "(?i)codex-version"),
            ([*self.args(), "--profile", "standard"], "(?i)(duplica|repeat|profile)"),
            ([*self.args(), "positional"], "(?i)(argument|usage|positional)"),
            (["--profile"], "(?i)profile"),
            (["--remove", "--recover", *self.args(version=None)], "(?i)(remove|recover)"),
        )
        for args, diagnostic in checks:
            with self.subTest(args=args):
                self.assertRegex(self.rejects_without_writes(args), diagnostic)
        (self.bin / "codex").unlink()
        self.assertRegex(self.rejects_without_writes(self.args()), "(?i)codex")
        self.stub("uname", '#!/bin/sh\ncase "$1" in -s) echo FreeBSD;; -m) echo arm64;; esac\n')
        self.assertRegex(self.rejects_without_writes([]), "(?i)(unsupported|freebsd)")
        self.assertFalse(self.download_log.exists())

    def test_managed_unsupported_platform_reports_manual_setup_without_writes(self):
        # AC-8. The profile helper has an independent platform preflight.
        before = snapshot(self.root)
        output = self.run_command(
            [str(PYTHON), "-I", "-c", UNSUPPORTED_PLATFORM_DRIVER, str(HELPER), *self.args()],
            status=None,
        )
        self.assertRegex(output, "(?i)(unsupported|freebsd)")
        self.assertRegex(output, "(?i)(manual|installer-profiles)")
        self.assertEqual(snapshot(self.root), before)

    def test_managed_streamed_installer_requires_local_checkout(self):
        # AC-8. Streaming may install Basic, but it must not fetch a managed helper.
        before = snapshot(self.root)
        output = self.install(*self.args(), status=None, via_stdin=True)
        self.assertRegex(output, "(?i)(checkout|source)")
        self.assertEqual(snapshot(self.root), before)

    def test_docs_explain_profile_support_and_link_to_client_verification(self):
        # AC-8, AC-9. Verify the discoverable guide and relative link targets.
        path = REPO / "docs/installer-profiles.md"
        guide = path.read_text(encoding="utf-8")
        self.assertIn("(docs/installer-profiles.md)", (REPO / "README.md").read_text(encoding="utf-8"))
        for term in (
            "basic", "standard", "advanced", "recommend", "codex", "kiro", "claude code",
            "windows", "0.180.0", "--recover", "--remove", "/hooks",
            "client-memory-verification.md", "memory-lifecycle-hooks.md",
        ):
            with self.subTest(term=term):
                self.assertIn(term, guide.lower())
        for link in re.findall(r"\]\(([^()]+)\)", guide):
            relative, _, _ = link.partition("#")
            if relative and "://" not in relative:
                self.assertTrue((path.parent / relative).exists(), link)


def snapshot_from_prefix(entries, prefix):
    return {
        path.relative_to(prefix): value for path, value in entries.items()
        if path != prefix and path.is_relative_to(prefix)
    }


if __name__ == "__main__":
    unittest.main()
