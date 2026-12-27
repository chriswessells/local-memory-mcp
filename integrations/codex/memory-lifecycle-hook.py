"""Supply advisory memory context for an opted-in Codex project startup."""

import argparse
import json
import os
import sys
from pathlib import Path

MAX_INPUT_BYTES = 16_384
START_EVENT = "SessionStart"
ADVISORY = (
    "Local memory lifecycle. Follow the standing memory policy. Recall only "
    "when relevant and after verifying the configured memory server, active "
    "store, actor, and exact project namespace. Skip memory if scope is "
    "uncertain or the user opts out. Continue ordinary work if memory is "
    "unavailable."
)


class SilentArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate event key")
        result[key] = value
    return result


def reject_constant(_value):
    raise ValueError("Invalid JSON constant")


def matches_project(project_root, cwd):
    if not isinstance(cwd, str):
        return False
    root = Path(project_root)
    working_directory = Path(cwd)
    if not root.is_absolute() or not working_directory.is_absolute():
        return False
    resolved_root = root.resolve(strict=True)
    return (
        resolved_root.is_dir()
        and working_directory.resolve(strict=True) == resolved_root
    )


def main():
    parser = SilentArgumentParser(add_help=False, allow_abbrev=False)
    parser.add_argument("--project-root", action="append", required=True)
    parser.add_argument("--enabled", action="count", default=0)
    try:
        args = parser.parse_args()
        if args.enabled != 1 or len(args.project_root) != 1:
            return
        raw = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
        if len(raw) > MAX_INPUT_BYTES:
            return
        event = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=unique_object,
            parse_constant=reject_constant,
        )
        if (
            not isinstance(event, dict)
            or event.get("hook_event_name") != START_EVENT
            or event.get("source") != "startup"
            or not matches_project(args.project_root[0], event.get("cwd"))
        ):
            return
        response = {
            "hookSpecificOutput": {
                "hookEventName": START_EVENT,
                "additionalContext": ADVISORY,
            },
        }
        line = json.dumps(response, separators=(",", ":")) + "\n"
        os.write(sys.stdout.fileno(), line.encode("ascii"))
    except (OSError, RuntimeError, ValueError):
        # An unavailable or invalid hook input leaves normal work available.
        return


if __name__ == "__main__":
    main()
