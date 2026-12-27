#!/usr/bin/env python3
"""Preview and apply project-scoped client profiles from a reviewed checkout."""

import argparse
import base64
import binascii
from contextlib import ExitStack, contextmanager
from decimal import Decimal
import errno
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tomllib
import uuid


SOURCE = Path(__file__).resolve().parent.parent
SUPPORTED_VERSION = "0.180.0"
PLATFORMS = {("Linux", "x86_64"), ("Linux", "aarch64"), ("Darwin", "arm64")}
MANUAL = "See docs/installer-profiles.md for manual setup."
BINARY = "local-memory-mcp"
INSTRUCTIONS = ("AGENTS.override.md", "AGENTS.md")
SKILL = ".agents/skills/persistent-memory"
HOOKS = ".codex/hooks.json"
TOML_CONFIG = ".codex/config.toml"
POLICY_MARKERS = (b"<!-- BEGIN LOCAL MEMORY POLICY -->", b"<!-- END LOCAL MEMORY POLICY -->")
STATE_VERSION = 1
MAX_FILE_SIZE = 1024 * 1024
MAX_STATE_SIZE = 32 * MAX_FILE_SIZE
INSTRUCTION_LIMIT = 32 * 1024
DIRECTORY_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
SCRATCH_PATTERN = re.compile(r"\.local-memory-mcp-profile-[0-9a-f]{32}\.tmp\Z")
DENY_ACL = re.compile(
    rb"\s*[0-9]+:\s+(?:(?:user|group):)?[A-Za-z0-9_.,@-]+\s+"
    rb"(?:inherited\s+)?deny\s+[a-z_,]+(?:\s+inherited)?\s*"
)


class ProfileError(Exception):
    """An expected conflict or invalid profile request."""


class UniqueArgument(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if hasattr(namespace, self.dest):
            parser.error(f"repeated option {option_string}")
        setattr(namespace, self.dest, True if self.nargs == 0 else values)


def parse_args(argv):
    parser = argparse.ArgumentParser(allow_abbrev=False, argument_default=argparse.SUPPRESS)
    parser.add_argument("--profile", action=UniqueArgument, required=True, type=str.lower,
                        choices=("standard", "advanced"))
    parser.add_argument("--client", action=UniqueArgument, required=True)
    parser.add_argument("--project-root", action=UniqueArgument, required=True)
    parser.add_argument("--state-dir", action=UniqueArgument, required=True)
    parser.add_argument("--codex-version", action=UniqueArgument)
    parser.add_argument("--approve", action=UniqueArgument)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--remove", action=UniqueArgument, nargs=0)
    actions.add_argument("--recover", action=UniqueArgument, nargs=0)
    return parser.parse_args(argv)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def reject_constant(_value):
    raise ValueError("non-finite JSON number")


def strict_json(data, **kwargs):
    return json.loads(data.decode("utf-8"), object_pairs_hook=unique_pairs,
                      parse_constant=reject_constant, **kwargs)


def mode(info):
    return stat.S_IMODE(info.st_mode)


def identity(info):
    return [info.st_dev, info.st_ino]


def same_object(first, second):
    return identity(first) == identity(second)


def file_image(data, permissions, *, uid=None, gid=None):
    return {
        "kind": "file", "mode": permissions, "uid": os.geteuid() if uid is None else uid,
        "gid": os.getegid() if gid is None else gid, "data": base64.b64encode(data).decode("ascii"),
    }


def replacement_image(data, existing, default_mode):
    if existing is None:
        return file_image(data, default_mode)
    return file_image(data, existing["mode"], uid=existing["uid"], gid=existing["gid"])


def directory_image(permissions):
    return {"kind": "dir", "mode": permissions}


def image_bytes(image):
    return base64.b64decode(image["data"], validate=True)


def relative_parts(name):
    if not isinstance(name, str):
        raise ProfileError("invalid relative profile path")
    path = PurePosixPath(name)
    if (not path.parts or path.is_absolute() or ".." in path.parts or str(path) != name
            or any(ord(character) < 32 for character in name)):
        raise ProfileError("invalid relative profile path")
    return path.parts


def strict_path(value, label):
    path = Path(value)
    if not path.is_absolute() or any(ord(character) < 32 for character in value):
        raise ProfileError(f"{label} must be an absolute path")
    physical = path.resolve(strict=True)
    if str(physical) != value or not physical.is_dir():
        raise ProfileError(f"{label} must name an existing physical directory: {path}")
    return physical


def open_directory(path):
    """Open a physical absolute directory without following any component."""
    fd = os.open("/", DIRECTORY_FLAGS)
    try:
        for part in path.parts[1:]:
            child = os.open(part, DIRECTORY_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = child
        return fd
    except BaseException:
        os.close(fd)
        raise


class Area:
    """A descriptor-rooted directory and its canonical display path."""

    def __init__(self, path, stack):
        self.path = path
        self.fd = open_directory(path)
        stack.callback(os.close, self.fd)

    def check_root(self):
        fd = open_directory(self.path)
        try:
            if not same_object(os.fstat(self.fd), os.fstat(fd)):
                raise ProfileError(f"directory changed: {self.path}")
        finally:
            os.close(fd)

    @contextmanager
    def parent(self, name):
        *parents, leaf = relative_parts(name)
        fd = os.dup(self.fd)
        try:
            for part in parents:
                child = os.open(part, DIRECTORY_FLAGS, dir_fd=fd)
                os.close(fd)
                fd = child
            yield fd, leaf
        except NotADirectoryError as error:
            raise ProfileError(f"unsafe directory ancestor: {self.path / name}") from error
        finally:
            os.close(fd)

    def info(self, name):
        try:
            with self.parent(name) as (fd, leaf):
                return os.stat(leaf, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            return None

    def snapshot(self, name, maximum=MAX_FILE_SIZE):
        try:
            with self.parent(name) as (fd, leaf):
                return snapshot_at(fd, leaf, self.path / name, maximum)
        except FileNotFoundError:
            return None


def snapshot_at(parent, leaf, display, maximum):
    """Read a confined regular file or describe a directory without following it."""
    info = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
    if stat.S_ISDIR(info.st_mode):
        fd = os.open(leaf, DIRECTORY_FLAGS, dir_fd=parent)
        try:
            if not same_object(info, os.fstat(fd)):
                raise ProfileError(f"directory changed: {display}")
            reject_inherited_acl(fd, display)
        finally:
            os.close(fd)
        return directory_image(mode(info))
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ProfileError(f"expected a regular single-link file: {display}")
    fd = os.open(leaf, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
    with os.fdopen(fd, "rb") as source:
        opened = os.fstat(source.fileno())
        if not same_object(info, opened):
            raise ProfileError(f"file changed: {display}")
        reject_file_acl(source.fileno(), display)
        data = source.read(maximum + 1)
        checked = os.fstat(source.fileno())
    if (len(data) > maximum or opened.st_size != len(data)
            or opened.st_mtime_ns != checked.st_mtime_ns
            or opened.st_ctime_ns != checked.st_ctime_ns):
        raise ProfileError(f"file is too large or changed while reading: {display}")
    return file_image(data, mode(opened), uid=opened.st_uid, gid=opened.st_gid)


def reject_file_acl(fd, path):
    """Refuse to replace ACL-bearing files because rename would discard the ACL."""
    if sys.platform == "darwin":
        result = subprocess.run(["/bin/ls", "-lde", str(path)], capture_output=True,
                                check=False, env={"LC_ALL": "C"})
        if result.returncode != 0 or len(result.stdout.splitlines()) != 1:
            raise ProfileError(f"unsupported file ACL: {path}. {MANUAL}")
    elif sys.platform == "linux":
        if "system.posix_acl_access" in linux_attributes(fd, path):
            raise ProfileError(f"unsupported file ACL: {path}. {MANUAL}")


def linux_attributes(fd, path):
    try:
        return os.listxattr(fd)
    except OSError as error:
        if error.errno not in {errno.ENOTSUP, errno.EOPNOTSUPP}:
            raise ProfileError(f"cannot verify ACL: {path}. {MANUAL}") from error
        return []


def reject_inherited_acl(fd, path):
    """Refuse parent ACLs that would attach an unapproved ACL to new files."""
    if sys.platform == "linux":
        inherited = "system.posix_acl_default" in linux_attributes(fd, path)
    else:
        result = subprocess.run(["/bin/ls", "-lde", str(path)], capture_output=True,
                                check=False, env={"LC_ALL": "C"})
        if result.returncode != 0:
            raise ProfileError(f"cannot verify directory ACL: {path}. {MANUAL}")
        inherited = any(b"file_inherit" in line or b"directory_inherit" in line
                        for line in result.stdout.splitlines()[1:])
    if inherited:
        raise ProfileError(f"unsupported inherited ACL: {path}. {MANUAL}")


def file_or_absent(area, name):
    image = area.snapshot(name)
    if image is not None and image["kind"] != "file":
        raise ProfileError(f"expected a file: {area.path / name}")
    return image


def source_bytes(relative):
    path = SOURCE / relative
    if path.resolve(strict=True) != path or not path.is_file():
        raise ProfileError(f"invalid source asset: {path}")
    return path.read_bytes()


def tool_path(name):
    found = shutil.which(name)
    if found is None:
        raise ProfileError(f"{name} executable is unavailable. {MANUAL}")
    path = Path(found).resolve(strict=True)
    if not path.is_file():
        raise ProfileError(f"invalid {name} executable: {path}")
    return path


def check_git(project, advanced):
    git = tool_path("git")
    environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    environment.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                       GIT_OPTIONAL_LOCKS="0")
    command = [str(git), "--no-optional-locks", "-C", str(project), "rev-parse"]
    result = subprocess.run(command + ["--show-toplevel"], env=environment,
                            capture_output=True, text=True, check=False)
    if result.returncode != 0 or result.stdout.rstrip("\n") != str(project):
        raise ProfileError(f"select the exact Git project root: {project}")
    if advanced:
        result = subprocess.run(command + ["--path-format=absolute", "--git-dir", "--git-common-dir"],
                                env=environment, capture_output=True, text=True, check=False)
        paths = result.stdout.splitlines()
        if result.returncode != 0 or len(paths) != 2 or paths[0] != paths[1]:
            raise ProfileError(f"Advanced is unavailable in a linked Git worktree. {MANUAL}")


def check_platform():
    host = os.uname()
    if (host.sysname, host.machine) not in PLATFORMS:
        raise ProfileError(f"unsupported platform: {host.sysname}-{host.machine}. {MANUAL}")


def check_trusted_command_path(path, *, directory=False):
    """Reject executable paths replaceable by another local account."""
    if not path.is_absolute() or path.resolve(strict=True) != path:
        raise ProfileError(f"Advanced requires a physical trusted path: {path}")
    for candidate in reversed([path, *path.parents]):
        info = candidate.lstat()
        is_directory = candidate != path or directory
        correct_kind = stat.S_ISDIR(info.st_mode) if is_directory else stat.S_ISREG(info.st_mode)
        if not correct_kind or info.st_uid not in {0, os.geteuid()} or mode(info) & 0o022:
            raise ProfileError(f"untrusted Advanced command path: {candidate}. {MANUAL}")
        if sys.platform == "darwin":
            result = subprocess.run(["/bin/ls", "-lde", str(candidate)], capture_output=True,
                                    check=False, env={"LC_ALL": "C"})
            lines = result.stdout.splitlines()
            if result.returncode != 0 or not lines or any(
                not DENY_ACL.fullmatch(line) for line in lines[1:]
            ):
                raise ProfileError(f"unverified Advanced path ACL: {candidate}. {MANUAL}")
    if not directory and not os.access(path, os.X_OK):
        raise ProfileError(f"Advanced interpreter is not executable: {path}")


def effective_instructions(project):
    inputs = [file_or_absent(project, name) for name in INSTRUCTIONS]
    for name, image in zip(INSTRUCTIONS, inputs, strict=True):
        if image is None:
            continue
        try:
            image_bytes(image).decode("utf-8")
        except UnicodeDecodeError as error:
            raise ProfileError(f"expected UTF-8 instructions: {project.path / name}") from error
    target = INSTRUCTIONS[0] if inputs[0] and image_bytes(inputs[0]) else INSTRUCTIONS[1]
    return target, dict(zip(INSTRUCTIONS, inputs, strict=True))


def hook_config(project):
    inline = file_or_absent(project, TOML_CONFIG)
    config_path = project.path / TOML_CONFIG
    if inline is not None:
        try:
            data = tomllib.loads(image_bytes(inline).decode("utf-8"))
        except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
            raise ProfileError(f"invalid configuration: {config_path}") from error
        if "hooks" in data:
            raise ProfileError(f"inline hooks require manual setup: {config_path}. {MANUAL}")
    return inline


def hook_content(project, existing, command):
    original = b"{}" if existing is None else image_bytes(existing)
    destination = project.path / HOOKS
    try:
        value = strict_json(original)
        if not isinstance(value, dict):
            raise ValueError("expected object")
        hooks = value.setdefault("hooks", {})
        if not isinstance(hooks, dict):
            raise ValueError("expected hooks object")
        startup = hooks.setdefault("SessionStart", [])
        if not isinstance(startup, list):
            raise ValueError("expected SessionStart array")
        for groups in hooks.values():
            if not isinstance(groups, list):
                raise ValueError("expected hook array")
            for group in groups:
                if (not isinstance(group, dict) or not isinstance(group.get("hooks"), list)
                        or ("matcher" in group and not isinstance(group["matcher"], str))
                        or any(not isinstance(entry, dict) for entry in group["hooks"])):
                    raise ValueError("invalid hook group")
                for entry in group["hooks"]:
                    command_text = entry.get("command")
                    if isinstance(command_text, str) and "memory-lifecycle-hook.py" in command_text:
                        raise ProfileError(f"unowned memory lifecycle hook already exists: {destination}")
        startup.append({"matcher": "^startup$", "hooks": [
            {"type": "command", "command": command, "timeout": 2}
        ]})
        new_bytes = (json.dumps(value, indent=2, ensure_ascii=True, allow_nan=False) + "\n").encode()
        before_precise = strict_json(original, parse_float=Decimal)
        after_precise = strict_json(new_bytes, parse_float=Decimal)
        precise_hooks = after_precise["hooks"]
        precise_hooks["SessionStart"].pop()
        if "SessionStart" not in before_precise.get("hooks", {}):
            del precise_hooks["SessionStart"]
        if "hooks" not in before_precise:
            del after_precise["hooks"]
        if before_precise != after_precise:
            raise ValueError("configuration values cannot round-trip")
    except (ValueError, UnicodeError, RecursionError) as error:
        raise ProfileError(f"invalid or unsupported hook configuration: {destination}") from error
    return replacement_image(new_bytes, existing, 0o644)


def checked_image(image):
    if image is None:
        return
    if not isinstance(image, dict) or type(image.get("mode")) is not int:
        raise ValueError("invalid file state")
    if not 0 <= image["mode"] <= 0o7777:
        raise ValueError("invalid file mode")
    if image.get("kind") == "dir" and set(image) == {"kind", "mode"}:
        return
    if image.get("kind") == "file" and set(image) == {"kind", "mode", "uid", "gid", "data"}:
        if (all(type(image[key]) is int and 0 <= image[key] < 2**32 - 1 for key in ("uid", "gid"))
                and len(image_bytes(image)) <= MAX_FILE_SIZE):
            return
    raise ValueError("invalid file state")


def checked_step(step, adapter, advanced):
    area = step["area"]
    name = step["name"]
    relative_parts(name)
    before = step["before"]
    after = step["after"]
    checked_image(before)
    checked_image(after)
    present = before if after is None else after
    if present is None or (before is not None and after is not None
                           and before["kind"] != after["kind"]):
        raise ValueError("invalid profile change")
    if area == "state":
        allowed = advanced and name == adapter and present["kind"] == "file"
    elif area == "project" and present["kind"] == "dir":
        allowed = (name in {".agents", ".agents/skills", SKILL}
                   or name.startswith(SKILL + "/") or (advanced and name == ".codex"))
    else:
        allowed = (area == "project" and (name in INSTRUCTIONS or name.startswith(SKILL + "/")
                                          or (advanced and name == HOOKS)))
    if not allowed:
        raise ValueError("invalid profile destination")
    return area, name


def reversed_changes(manifest):
    return [{**step, "before": step["after"], "after": step["before"]}
            for step in reversed(manifest)]


class Profile:
    """Build a scoped plan and manage a single durable transaction."""

    def __init__(self, args, stack, on_event):
        self.profile = args.profile
        self.action = "recover" if getattr(args, "recover", False) else (
            "remove" if getattr(args, "remove", False) else "install")
        self.approval = getattr(args, "approve", None)
        self.on_event = on_event
        self.stack = stack
        self.command = None
        self.guard = {}
        self.binary = None
        self.hook_python = None
        self.server_installed = False

        if args.client != "codex":
            raise ProfileError(f"unsupported client: {args.client}. {MANUAL}")
        check_platform()
        project = strict_path(args.project_root, "--project-root")
        state = strict_path(args.state_dir, "--state-dir")
        if state.is_relative_to(project) or project.is_relative_to(state):
            raise ProfileError("--state-dir must be outside and separate from the project")
        check_git(project, self.action == "install" and self.profile == "advanced")
        self.areas = {"project": Area(project, stack), "state": Area(state, stack)}
        self.project, self.state = self.areas.values()
        for area in self.areas.values():
            reject_inherited_acl(area.fd, area.path)
        self.root_ids = [identity(os.fstat(area.fd)) for area in self.areas.values()]
        state_info = os.fstat(self.state.fd)
        if state_info.st_uid != os.geteuid() or mode(state_info) != 0o700:
            raise ProfileError(f"state directory must be user-owned with mode 0700: {state}")

        self.key = digest(os.fsencode(project))
        self.state_name = self.key + ".json"
        self.adapter = self.key + "-memory-lifecycle-hook.py"
        self.record = self.read_state()
        for area in self.areas.values():
            if self.approval is not None:
                try:
                    fcntl.flock(area.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError as error:
                    raise ProfileError(f"another installer holds the lock: {area.path}") from error
        if self.approval is not None:
            self.record = self.read_state()

        version = getattr(args, "codex_version", None)
        if self.action == "install":
            if version != SUPPORTED_VERSION:
                raise ProfileError(f"install and reapply require --codex-version {SUPPORTED_VERSION}. {MANUAL}")
            codex = tool_path("codex")
            info = codex.stat()
            self.guard["codex"] = [version, str(codex), *identity(info), info.st_size,
                                   info.st_mtime_ns, info.st_ctime_ns]
        elif version is not None:
            raise ProfileError("--codex-version is only used for install and reapply")

        if self.record is not None and self.record["profile"] != self.profile:
            current = self.record["profile"]
            raise ProfileError(f"{current.title()} profile is active or pending. Recover or remove it first.")
        pending = self.record is not None and self.record["phase"] == "pending"
        if pending and self.action != "recover":
            raise ProfileError(f"interrupted profile operation: run with --recover. {MANUAL}")
        self.directories = {} if self.record is None else dict(self.record["directories"])
        self.scratch = None
        self.scratch_owned = False
        self.operation = self.action

        if self.action == "recover":
            if not pending:
                raise ProfileError("no interrupted operation to recover")
            self.operation = self.record["operation"]
            self.selected = self.record["instruction"]
            self.hook_python = self.record["hook_python"]
            self.scratch = self.record["scratch"]
            self.changes = self.record["changes"]
            self.manifest = self.record["manifest"]
            self.check_recovery()
        elif self.action == "remove":
            self.manifest = [] if self.record is None else self.record["manifest"]
            self.selected = None if self.record is None else self.record["instruction"]
            self.changes = reversed_changes(self.manifest)
            self.verify_owned()
        else:
            self.selected, self.guard["instructions"] = effective_instructions(self.project)
            if self.profile == "advanced":
                self.guard["inline"] = hook_config(self.project)
                self.hook_python = str(Path(sys.executable).resolve(strict=True))
                self.check_hook_paths()
            if self.record is not None:
                if self.record["instruction"] != self.selected:
                    raise ProfileError(f"installed instructions are shadowed by {project / self.selected}")
                if self.hook_python != self.record["hook_python"]:
                    raise ProfileError("the installed hook interpreter changed. Remove the current profile first.")
                self.manifest = self.record["manifest"]
                self.changes = []
                self.verify_owned()
            else:
                self.plan_install()
        self.guard["state"] = self.record
        self.guard["root_ids"] = self.root_ids
        self.check_transaction_preflight()

    def read_state(self):
        image = self.state.snapshot(self.state_name, MAX_STATE_SIZE)
        if image is None:
            return None
        display = self.state.path / self.state_name
        info = self.state.info(self.state_name)
        if image["kind"] != "file" or image["mode"] != 0o600 or info.st_uid != os.geteuid():
            raise ProfileError(f"profile state must be a user-owned private file: {display}")
        try:
            record = strict_json(image_bytes(image))
            profile = record["profile"]
            manifest = record["manifest"]
            if (record["version"] != STATE_VERSION or record["root"] != str(self.project.path)
                    or profile not in {"standard", "advanced"} or not isinstance(manifest, list)
                    or record["instruction"] not in INSTRUCTIONS
                    or record["phase"] not in {"pending", "installed"}):
                raise ValueError("invalid profile state")
            if record["root_ids"] != self.root_ids:
                raise ProfileError(f"profile project or state directory identity changed: {display}. {MANUAL}")
            if profile == "advanced" and not Path(record["hook_python"]).is_absolute():
                raise ValueError("invalid hook interpreter")
            if profile == "standard" and record["hook_python"] is not None:
                raise ValueError("unexpected hook interpreter")
            keys = [checked_step(step, self.adapter, profile == "advanced") for step in manifest]
            if len(set(keys)) != len(keys):
                raise ValueError("duplicate profile path")
            dir_names = {step["name"] for step in manifest
                         if step["after"] is not None and step["after"]["kind"] == "dir"}
            for name, pair in record["directories"].items():
                if name not in dir_names or not is_identity(pair):
                    raise ValueError("invalid owned directory")
            if record["phase"] == "pending":
                pending = record["changes"]
                operation = record["operation"]
                if operation not in {"install", "remove"} or pending != (
                    manifest if operation == "install" else reversed_changes(manifest)
                ):
                    raise ValueError("invalid pending operation")
                scratch = record["scratch"]
                if scratch is not None and (
                    (scratch["area"], scratch["name"]) not in keys
                    or not SCRATCH_PATTERN.fullmatch(scratch["basename"])
                    or not is_identity(scratch["parent"])
                    or scratch.get("kind") not in {"file", "dir"}
                    or (scratch["identity"] is not None and not is_identity(scratch["identity"]))
                ):
                    raise ValueError("invalid transaction scratch state")
            return record
        except (ValueError, KeyError, TypeError, AttributeError, binascii.Error, RecursionError) as error:
            raise ProfileError(f"invalid profile state: {display}. {MANUAL}") from error

    def plan_install(self):
        self.binary = BinaryInstall(self.project.path, self.state.path, self.stack)
        self.guard["binary"] = self.binary.guard

        for name, image in self.guard["instructions"].items():
            if image is not None and any(marker in image_bytes(image) for marker in POLICY_MARKERS):
                raise ProfileError(f"unowned memory instructions already exist: {self.project.path / name}")
        existing = self.guard["instructions"][self.selected]
        before_bytes = b"" if existing is None else image_bytes(existing)
        separator = b"" if not before_bytes or before_bytes.endswith(b"\n\n") else (
            b"\n" if before_bytes.endswith(b"\n") else b"\n\n")
        instructions = before_bytes + separator + source_bytes("integrations/codex/AGENTS.md")
        if len(instructions) > INSTRUCTION_LIMIT:
            raise ProfileError(f"combined instructions exceed 32 KiB: {self.project.path / self.selected}. {MANUAL}")

        self.changes = []
        self.add_change("project", self.selected, existing,
                        replacement_image(instructions, existing, 0o644))
        if self.project.snapshot(SKILL) is not None:
            raise ProfileError(f"unowned persistent-memory skill already exists: {self.project.path / SKILL}")
        self.add_parents(SKILL + "/SKILL.md")
        package = SOURCE / "skills/persistent-memory"
        files = sorted(path for path in package.rglob("*") if not path.is_dir() or path.is_symlink())
        names = {path.relative_to(package).as_posix() for path in files}
        if not {"SKILL.md", "references/examples.md"}.issubset(names):
            raise ProfileError(f"incomplete persistent-memory skill: {package}")
        for path in files:
            target = SKILL + "/" + path.relative_to(package).as_posix()
            self.add_parents(target)
            self.add_change("project", target, None,
                            file_image(source_bytes(path.relative_to(SOURCE)), 0o644))
        if self.profile == "advanced":
            self.plan_hook()
        self.manifest = self.changes

    def plan_hook(self):
        self.check_hook_paths()
        adapter = self.state.path / self.adapter
        if self.state.snapshot(self.adapter) is not None:
            raise ProfileError(f"unowned lifecycle adapter already exists: {adapter}")
        self.command = shlex.join([self.hook_python, "-I", str(adapter),
                                   "--project-root", str(self.project.path), "--enabled"])
        self.add_change("state", self.adapter, None,
                        file_image(source_bytes("integrations/codex/memory-lifecycle-hook.py"), 0o600))
        hooks = file_or_absent(self.project, HOOKS)
        self.add_parents(HOOKS)
        self.add_change("project", HOOKS, hooks, hook_content(self.project, hooks, self.command))

    def add_parents(self, name):
        existing_mask = os.umask(0)
        os.umask(existing_mask)
        permissions = 0o755 & ~existing_mask
        if permissions & 0o700 != 0o700:
            raise ProfileError("umask prevents creating writable client directories")
        for parent in reversed(PurePosixPath(name).parents):
            relative = str(parent)
            if relative == "." or any(step["name"] == relative for step in self.changes):
                continue
            before = self.project.snapshot(relative)
            if before is None:
                self.add_change("project", relative, None, directory_image(permissions))
            elif before["kind"] != "dir":
                raise ProfileError(f"expected a directory: {self.project.path / relative}")

    def add_change(self, area, name, before, after):
        self.changes.append({"area": area, "name": name, "before": before, "after": after})

    def verify_owned(self):
        for step in self.manifest:
            area = self.areas[step["area"]]
            name = step["name"]
            current = area.snapshot(name)
            if current != step["after"]:
                raise ProfileError(f"managed file changed; preserve and review {area.path / name}")
            owned = self.directories.get(name)
            if owned is not None and identity(area.info(name)) != owned:
                raise ProfileError(f"managed directory changed; preserve and review {area.path / name}")

    def check_hook_paths(self):
        check_trusted_command_path(self.state.path, directory=True)
        check_trusted_command_path(Path(self.hook_python))

    def check_recovery(self):
        if self.operation == "install":
            selected, self.guard["instructions"] = effective_instructions(self.project)
            if selected != self.selected:
                raise ProfileError(f"interrupted instructions are shadowed by {self.project.path / selected}")
            if self.profile == "advanced":
                self.check_hook_paths()
                self.guard["inline"] = hook_config(self.project)
        self.guard["recovery"] = []
        for step in self.changes:
            area = self.areas[step["area"]]
            name = step["name"]
            current = area.snapshot(name)
            if current not in (step["before"], step["after"]):
                raise ProfileError(f"interrupted operation conflicts with {area.path / name}; preserve it and review. {MANUAL}")
            owned = self.directories.get(name)
            if owned is not None and current is not None and identity(area.info(name)) != owned:
                raise ProfileError(f"interrupted operation conflicts with directory {area.path / name}. {MANUAL}")
            self.guard["recovery"].append(current)
        if self.scratch is not None:
            area, name = self.scratch_location()
            info = area.info(name)
            self.guard["scratch"] = None if info is None else [
                *identity(info), info.st_mode, info.st_nlink, info.st_uid
            ]
            self.scratch_owned = self.matches_scratch(info)

    def scratch_location(self):
        area = self.areas[self.scratch["area"]]
        name = PurePosixPath(self.scratch["name"]).with_name(self.scratch["basename"])
        return area, name.as_posix()

    def matches_scratch(self, info):
        if info is None or self.scratch["identity"] is None:
            return False
        matches_kind = (stat.S_ISDIR(info.st_mode) if self.scratch["kind"] == "dir"
                        else stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
        if (not matches_kind or info.st_uid != os.geteuid()
                or identity(info) != self.scratch["identity"]):
            return False
        area, name = self.scratch_location()
        with area.parent(name) as (parent, _leaf):
            return identity(os.fstat(parent)) == self.scratch["parent"]

    def token(self):
        return digest(json_bytes({
            "version": STATE_VERSION, "project": str(self.project.path),
            "state_dir": str(self.state.path), "profile": self.profile, "action": self.action,
            "changes": self.changes, "guards": self.guard, "hook_python": self.hook_python,
        }))

    def preview(self, token):
        print(f"{self.action.title()} Codex {self.profile.title()} profile")
        print(f"Project: {self.project.path}")
        print(f"Private state: {self.state.path / self.state_name}")
        if "codex" in self.guard:
            version, executable, *_ = self.guard["codex"]
            print(f"Codex: {executable} (user-asserted version {version})")
        if self.binary:
            print(f"Install server: {self.binary.path}")
            print(f"Server staging: {self.binary.path.parent}/.local-memory-mcp-profile-*/")
        if self.command:
            print(f"Startup hook: {self.command}")
        if self.action == "recover" and self.operation == "install":
            print(f"Approved install used Codex {SUPPORTED_VERSION}; current host compatibility was not rechecked.")
        if not self.changes:
            print("No client changes.")
        for index, step in enumerate(self.changes):
            current = self.guard["recovery"][index] if self.action == "recover" else step["before"]
            if current == step["after"]:
                continue
            area = self.areas[step["area"]]
            name = area.path / step["name"]
            if step["after"] is None:
                verb = "Remove if empty" if current["kind"] == "dir" else "Remove"
            elif current is None:
                verb = "Create"
            else:
                verb = "Restore" if self.operation == "remove" else "Replace"
            print(f"{verb}: {name}")
        if self.scratch is not None and self.guard.get("scratch") is not None:
            area, name = self.scratch_location()
            reason = "Clean up registered scratch" if self.scratch_owned else "Preserve unrecognized scratch"
            print(f"{reason}: {area.path / name}")
        if self.changes:
            print("Temporary files: .local-memory-mcp-profile-*.tmp in affected directories")
        if self.action == "install" and not self.binary and self.record is not None:
            print("The profile is already installed.")
        print(f"Approval token: {token}", flush=True)

    def write_state(self, record):
        self.state.check_root()
        if record is None:
            os.unlink(self.state_name, dir_fd=self.state.fd)
            os.fsync(self.state.fd)
            self.record = None
            return
        publish_state(self.state.fd, self.state_name, json_bytes(record))
        self.record = record

    def pending_record(self):
        return {
            "version": STATE_VERSION, "root": str(self.project.path), "root_ids": self.root_ids,
            "profile": self.profile,
            "phase": "pending", "operation": self.operation, "instruction": self.selected,
            "hook_python": self.hook_python if self.operation == "install" else self.record["hook_python"],
            "manifest": self.manifest, "changes": self.changes, "directories": self.directories,
            "scratch": None,
        }

    def check_transaction_preflight(self):
        if not self.changes:
            return
        pending = self.record if self.action == "recover" else self.pending_record()
        max_identity = [2**64 - 1, 2**64 - 1]
        groups = {os.getegid(), *os.getgroups()}
        directories = {**self.directories}
        entries = []
        for step in self.changes:
            after = step["after"]
            if after is None:
                continue
            if after["kind"] == "file" and len(image_bytes(after)) > MAX_FILE_SIZE:
                raise ProfileError(f"generated file exceeds size limit: {self.areas[step['area']].path / step['name']}")
            if after["kind"] == "file" and (
                after["uid"] != os.geteuid() or after["gid"] not in groups
            ):
                path = self.areas[step["area"]].path / step["name"]
                raise ProfileError(f"cannot preserve file owner or group: {path}. {MANUAL}")
            if after["kind"] == "dir":
                directories[step["name"]] = max_identity
            entries.append({"area": step["area"], "name": step["name"], "kind": after["kind"],
                            "basename": ".local-memory-mcp-profile-" + "0" * 32 + ".tmp",
                            "identity": max_identity, "parent": max_identity})
        largest = max(entries, key=lambda entry: len(json_bytes(entry)), default=None)
        if len(json_bytes({**pending, "directories": directories, "scratch": largest})) > MAX_STATE_SIZE:
            raise ProfileError("generated profile journal exceeds size limit")
        if self.operation == "install":
            committed = {key: value for key, value in pending.items()
                         if key not in {"operation", "changes", "scratch"}}
            committed.update(phase="installed", directories=directories)
            if len(json_bytes(committed)) > MAX_STATE_SIZE:
                raise ProfileError("generated profile ownership exceeds size limit")

    def update_scratch(self, entry):
        self.scratch = entry
        self.write_state({**self.record, "scratch": entry, "directories": self.directories})

    def recover_scratch(self):
        if self.scratch is None:
            return
        area, name = self.scratch_location()
        if self.scratch_owned:
            with area.parent(name) as (fd, leaf):
                info = os.stat(leaf, dir_fd=fd, follow_symlinks=False)
                if not self.matches_scratch(info):
                    raise ProfileError(f"transaction scratch changed: {area.path / name}")
                if self.scratch["kind"] == "dir":
                    try:
                        os.rmdir(leaf, dir_fd=fd)
                    except OSError as error:
                        if error.errno not in {errno.ENOTEMPTY, errno.EEXIST}:
                            raise
                        print(f"Preserve nonempty scratch directory: {area.path / name}")
                else:
                    os.unlink(leaf, dir_fd=fd)
                os.fsync(fd)
        self.update_scratch(None)

    def apply(self):
        for area in self.areas.values():
            area.check_root()
        if self.read_state() != self.record:
            raise ProfileError("private profile state changed; preview again")
        if not self.changes:
            print("No client edits required.")
            return
        if self.binary is not None:
            self.binary.apply()
            self.server_installed = True
            print_registration(self.binary.path)
            _selected, current = effective_instructions(self.project)
            if current != self.guard["instructions"]:
                raise ProfileError("effective instructions changed; preview again")
            if self.profile == "advanced" and hook_config(self.project) != self.guard["inline"]:
                raise ProfileError("project hook configuration changed; preview again")
            for step in self.changes:
                area = self.areas[step["area"]]
                if area.snapshot(step["name"]) != step["before"]:
                    raise ProfileError(f"client file changed; preview again: {area.path / step['name']}")
        if self.action == "recover":
            self.recover_scratch()
        else:
            self.write_state(self.pending_record())

        for step in self.changes:
            self.apply_change(step)
        for step in self.changes:
            area = self.areas[step["area"]]
            name = step["name"]
            current = area.snapshot(name)
            if current != step["after"] and not (
                step["after"] is None and current == step["before"] and current["kind"] == "dir"
            ):
                raise ProfileError(f"cannot complete client profile; review {area.path / name}")
        if self.operation == "remove":
            self.write_state(None)
        else:
            finished = {**self.record, "phase": "installed"}
            for key in ("operation", "changes", "scratch"):
                del finished[key]
            self.write_state(finished)
        print(f"{self.profile.title()} profile {'removed' if self.operation == 'remove' else 'installed'}.")

    def apply_change(self, step):
        area = self.areas[step["area"]]
        area.check_root()
        name = step["name"]
        before, after = step["before"], step["after"]
        current = area.snapshot(name)
        if current == after:
            return
        if current != before:
            raise ProfileError(f"client path changed: {area.path / name}")
        with area.parent(name) as (fd, leaf):
            reject_inherited_acl(fd, (area.path / name).parent)
            if after is None:
                if before["kind"] == "dir":
                    directory = os.stat(leaf, dir_fd=fd, follow_symlinks=False)
                    if self.directories.get(name) != identity(directory):
                        print(f"Preserve directory without recorded ownership: {area.path / name}")
                        return
                    try:
                        os.rmdir(leaf, dir_fd=fd)
                    except OSError as error:
                        if error.errno not in {errno.ENOTEMPTY, errno.EEXIST}:
                            raise
                        print(f"Preserve nonempty directory: {area.path / name}")
                        return
                else:
                    os.unlink(leaf, dir_fd=fd)
                os.fsync(fd)
            elif after["kind"] == "dir":
                self.publish_directory(step, area, fd, leaf)
            else:
                if name == HOOKS and self.operation == "install":
                    self.check_hook_paths()
                    adapter = self.state.info(self.adapter)
                    installed = self.state.snapshot(self.adapter)
                    expected = next(change["after"] for change in self.manifest
                                    if change["area"] == "state" and change["name"] == self.adapter)
                    if installed != expected or adapter.st_uid != os.geteuid():
                        raise ProfileError(f"private adapter changed: {self.state.path / self.adapter}")
                self.replace_file(step, area, fd, leaf)
        self.on_event("after_change", area.path / name)

    def start_scratch(self, step, parent):
        entry = {"area": step["area"], "name": step["name"], "basename": scratch_name(),
                 "kind": step["after"]["kind"], "identity": None,
                 "parent": identity(os.fstat(parent))}
        self.update_scratch(entry)
        return entry

    def publish_directory(self, step, area, parent, leaf):
        name = step["name"]
        path = area.path / name
        entry = self.start_scratch(step, parent)
        scratch = entry["basename"]
        # Initial owner access cannot depend on the recovery process's umask.
        previous = os.umask(0)
        try:
            os.mkdir(scratch, 0o700, dir_fd=parent)
        finally:
            os.umask(previous)
        fd = os.open(scratch, DIRECTORY_FLAGS, dir_fd=parent)
        try:
            os.fchmod(fd, step["after"]["mode"])
            os.fsync(fd)
            os.fsync(parent)
            ident = identity(os.fstat(fd))
            self.directories[name] = ident
            self.update_scratch({**entry, "identity": ident})
            self.on_event("directory_staged", path)
            self.publish_scratch(step, area, parent, leaf, scratch, fd)
            self.on_event("directory_published", path)
        finally:
            os.close(fd)
        self.update_scratch(None)

    def publish_scratch(self, step, area, parent, leaf, scratch, fd):
        name = step["name"]
        path = area.path / name
        current = os.stat(scratch, dir_fd=parent, follow_symlinks=False)
        if not self.matches_scratch(current) or not same_object(current, os.fstat(fd)):
            raise ProfileError(f"transaction scratch changed: {path.with_name(scratch)}")
        area.check_root()
        with area.parent(name) as (actual_parent, _leaf):
            if not same_object(os.fstat(actual_parent), os.fstat(parent)):
                raise ProfileError(f"destination directory changed: {path.parent}")
            if area.snapshot(name) != step["before"]:
                raise ProfileError(f"client path changed before replacement: {path}")
            os.replace(scratch, leaf, src_dir_fd=parent, dst_dir_fd=parent)
            os.fsync(parent)

    def replace_file(self, step, area, parent, leaf):
        name = step["name"]
        path = area.path / name
        entry = self.start_scratch(step, parent)
        scratch = entry["basename"]
        fd = open_scratch(parent, scratch)
        with os.fdopen(fd, "wb", buffering=0) as output:
            self.update_scratch({**entry, "identity": identity(os.fstat(output.fileno()))})
            content = image_bytes(step["after"])
            midpoint = max(1, len(content) // 2)
            write_all(output, content[:midpoint])
            os.fsync(output.fileno())
            self.on_event("scratch_written", path.with_name(scratch))
            write_all(output, content[midpoint:])
            approved = step["after"]
            created = os.fstat(output.fileno())
            if created.st_uid != approved["uid"]:
                raise ProfileError(f"cannot preserve file owner: {path}")
            if created.st_gid != approved["gid"]:
                os.fchown(output.fileno(), -1, approved["gid"])
            os.fchmod(output.fileno(), approved["mode"])
            os.fsync(output.fileno())
            prepared = os.fstat(output.fileno())
            if (prepared.st_uid != approved["uid"] or prepared.st_gid != approved["gid"]
                    or mode(prepared) != approved["mode"]):
                raise ProfileError(f"cannot preserve file owner, group, or permissions: {path}")
            reject_file_acl(output.fileno(), path.with_name(scratch))
            self.publish_scratch(step, area, parent, leaf, scratch, output.fileno())
        self.update_scratch(None)


def is_identity(value):
    return isinstance(value, list) and len(value) == 2 and all(type(part) is int for part in value)


def scratch_name():
    return f".local-memory-mcp-profile-{uuid.uuid4().hex}.tmp"


def open_scratch(parent, basename):
    fd = os.open(basename, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                 0o600, dir_fd=parent)
    try:
        os.fchmod(fd, 0o600)
    except OSError:
        os.close(fd)
        raise
    return fd


def write_all(output, content):
    remaining = memoryview(content)
    while remaining:
        written = output.write(remaining)
        if not written:
            raise OSError("could not complete profile file write")
        remaining = remaining[written:]


def publish_state(parent, target, data):
    if len(data) > MAX_STATE_SIZE:
        raise ProfileError("profile state exceeds its size limit")
    scratch = scratch_name()
    fd = open_scratch(parent, scratch)
    with os.fdopen(fd, "wb") as output:
        output.write(data)
        output.flush()
        os.fsync(output.fileno())
        os.replace(scratch, target, src_dir_fd=parent, dst_dir_fd=parent)
        os.fsync(parent)


class BinaryInstall:
    """Install a verified server through Basic into an exact approved file leaf."""

    def __init__(self, project, state, stack):
        raw = os.environ.get("INSTALL_DIR") or str(Path.home() / ".local/bin")
        path = strict_path(raw, "INSTALL_DIR")
        if path.is_relative_to(project) or path.is_relative_to(state):
            raise ProfileError("INSTALL_DIR must be outside the project and the private state directory")
        self.area = Area(path, stack)
        self.path = path / BINARY
        self.shell = tool_path("bash")
        self.script_digest = digest(source_bytes("install.sh"))
        self.expected = self.inspect_binary()
        self.guard = {
            "path": str(self.path), "parent": identity(os.fstat(self.area.fd)),
            "before": self.expected, "shell": str(self.shell), "source": self.script_digest,
        }

    def inspect_binary(self):
        parent = self.area.fd
        try:
            info = os.stat(BINARY, dir_fd=parent, follow_symlinks=False)
        except FileNotFoundError:
            return None
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ProfileError(f"install destination must be a regular single-link file: {self.path}")
        fd = os.open(BINARY, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        with os.fdopen(fd, "rb") as existing:
            opened = os.fstat(existing.fileno())
            if not same_object(info, opened):
                raise ProfileError(f"binary destination changed: {self.path}")
            content = hashlib.file_digest(existing, "sha256").hexdigest()
            checked = os.fstat(existing.fileno())
        if info.st_mtime_ns != checked.st_mtime_ns or info.st_ctime_ns != checked.st_ctime_ns:
            raise ProfileError(f"binary destination changed: {self.path}")
        return [*identity(info), mode(info), content]

    @contextmanager
    def stage(self):
        name = f".local-memory-mcp-profile-{uuid.uuid4().hex}"
        parent = self.area.fd
        os.mkdir(name, 0o700, dir_fd=parent)
        fd = os.open(name, DIRECTORY_FLAGS, dir_fd=parent)
        try:
            yield self.area.path / name, fd
        finally:
            directory = os.stat(name, dir_fd=parent, follow_symlinks=False)
            if not same_object(os.fstat(fd), directory):
                os.close(fd)
                raise ProfileError(f"preserve changed binary staging directory: {self.area.path / name}")
            try:
                leaf = os.stat(BINARY, dir_fd=fd, follow_symlinks=False)
            except FileNotFoundError:
                pass
            else:
                if stat.S_ISREG(leaf.st_mode) and leaf.st_nlink == 1:
                    os.unlink(BINARY, dir_fd=fd)
            os.close(fd)
            os.rmdir(name, dir_fd=parent)

    def apply(self):
        self.area.check_root()
        if digest(source_bytes("install.sh")) != self.script_digest:
            raise ProfileError("server installer source changed; preview again")
        if self.inspect_binary() != self.expected:
            raise ProfileError(f"binary destination changed; preview again: {self.path}")
        with self.stage() as (stage_path, stage_fd):
            shell = [str(self.shell), str(SOURCE / "install.sh"), "--profile", "basic"]
            env = {key: value for key, value in os.environ.items() if key not in {"BASH_ENV", "ENV"}}
            env.update(INSTALL_DIR=str(stage_path), TMPDIR=str(stage_path))
            result = subprocess.run(shell, env=env, capture_output=True, text=True, check=False)
            if result.returncode != 0:
                diagnostic = result.stderr.strip() or result.stdout.strip()
                raise ProfileError(f"server installation failed\n{diagnostic}")
            output = os.stat(BINARY, dir_fd=stage_fd, follow_symlinks=False)
            if not stat.S_ISREG(output.st_mode) or output.st_nlink != 1 or not output.st_mode & 0o111:
                raise ProfileError("verified server staging did not produce a regular executable")
            self.area.check_root()
            if self.inspect_binary() != self.expected:
                raise ProfileError(f"binary destination changed: {self.path}")
            os.replace(BINARY, BINARY, src_dir_fd=stage_fd, dst_dir_fd=self.area.fd)
            os.fsync(self.area.fd)


def print_registration(path):
    print(f"Installed {BINARY} to {path}")
    print("Register this server using its absolute path. See docs/installer-profiles.md.")
    print(json.dumps({"mcpServers": {"local-memory": {"command": str(path), "args": []}}}, indent=2))


def main(argv=None, on_event=None):
    """Run preview or apply. An injected callback can observe transaction boundaries."""
    if on_event is None:
        def on_event(_event, _path):
            pass

    profile = None
    try:
        args = parse_args(argv)
        with ExitStack() as stack:
            profile = Profile(args, stack, on_event)
            token = profile.token()
            profile.preview(token)
            if profile.approval is None:
                return 0
            if profile.approval != token:
                raise ProfileError("approval token did not match this plan; review the new preview")
            assert profile.approval is not None
            profile.apply()
    except (ProfileError, OSError, KeyboardInterrupt) as error:
        print(f"error: {error or 'installation interrupted'}", file=sys.stderr)
        if profile is not None and profile.server_installed:
            print("The server remains installed.", file=sys.stderr)
        if profile is not None and profile.record and profile.record["phase"] == "pending":
            print("Inspect a recovery preview with --recover. " + MANUAL, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
