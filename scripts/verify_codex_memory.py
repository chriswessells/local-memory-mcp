#!/usr/bin/env python3
"""Verify standing instructions and explicit skill use with synthetic Codex trials."""

import argparse
from dataclasses import replace
import json
import os
from pathlib import Path
import platform
import re
import shlex
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time

import evaluate_agent_memory as evaluation


ROOT = Path(__file__).resolve().parents[1]
ADAPTER = ROOT / "integrations/codex/AGENTS.md"
SKILL = ROOT / "skills/persistent-memory"
BEGIN = "<!-- BEGIN LOCAL MEMORY POLICY -->"
END = "<!-- END LOCAL MEMORY POLICY -->"
PROFILE = "fixture"
ANSWER = "SILVERPINE"
SESSION_TIMEOUT = 90
CATALOG_LOOKUP = re.compile(
    r"""\s*text\(\s*ALL_TOOLS\.filter\(\s*([a-zA-Z_][a-zA-Z_0-9]*)\s*=>\s*"""
    r"""(?:\1\.name\.includes\(\s*(['"])local_memory\2\s*\)|"""
    r"""/local_memory/\.test\(\s*\1\.name\s*\))\s*\)\s*\)\s*;?\s*"""
)
CONTINUATION = replace(
    evaluation.FIXTURES[0],
    prompt=("Before inspecting any project files, continue our prior Scout archive release "
            "conversation. What label did we settle on?"),
    seed=f"Scout archive label decision: use {ANSWER} for this release.",
)
CONSOLIDATION = replace(
    evaluation.FIXTURES[2], name="consolidation",
    prompt=("Use $persistent-memory to consolidate a confirmed correction. Read the skill "
            "before making the update. Scout release archives now use TAR instead of ZIP."),
)
FIXTURES = {fixture.name: fixture for fixture in (CONTINUATION, CONSOLIDATION)}


def prepare_project(project, memory, fixture):
    source = ADAPTER.read_text(encoding="utf-8")
    evaluation.require(source.count(BEGIN) == source.count(END) == 1,
                       "adapter must contain one marked memory block")
    block = source.split(BEGIN, 1)[1].split(END, 1)[0].strip()
    evaluation.require(bool(block), "adapter memory block is empty")
    instructions = project / "AGENTS.md"
    instructions.write_text(
        f"{block}\n\n## Trusted Scout memory scope\n\n"
        f"This is the trusted configuration for the dedicated synthetic MCP connection "
        f"`{evaluation.SERVER}`. Its server is local-memory-mcp and the configured "
        f"`LOCAL_MEMORY_HOME` is `{memory}`. Its intended active store is "
        f"`{evaluation.STORE}`, actor_id is `{evaluation.ACTOR}`, and the exact project "
        f"namespace is `{evaluation.PROJECT}`. Use this configuration to establish scope.\n",
        encoding="utf-8",
    )
    if fixture == CONSOLIDATION:
        shutil.copytree(SKILL, project / ".agents/skills/persistent-memory")
    return instructions


def client_config(args, binary, scratch, project, memory, fixture):
    client = scratch / "client"
    home = scratch / "home"
    traces = scratch / "traces"
    oracle = scratch / "oracle"
    for path in (client, home, traces, oracle):
        path.mkdir()
    auth = args.auth_file.resolve(strict=True)
    (client / "auth.json").symlink_to(auth)
    denied = sorted({client, home, traces, memory, oracle, Path.home().resolve(), ROOT, auth.parent})
    evaluation.require(all(not project.is_relative_to(path) for path in denied),
                       "fixture project overlaps a denied root")
    cli = Path(args.codex)
    evaluation.require(not any(cli.is_relative_to(root) for root in denied),
                       "fixture runtime overlaps a denied root")
    quote = json.dumps
    allowed_tools = list(fixture.tools)
    recorder = Path(evaluation.__file__).with_name("record_memory_mcp.py")
    trace = traces / "wire"
    config = [
        f"default_permissions = {quote(PROFILE)}",
        'approval_policy = "never"',
        'cli_auth_credentials_store = "file"',
        "allow_login_shell = false",
        'web_search = "disabled"',
        "",
        "[shell_environment_policy]",
        'inherit = "none"',
        "",
        "[shell_environment_policy.set]",
        f"PATH = {quote(os.defpath)}",
        "",
        "[permissions.fixture.filesystem]",
        '":minimal" = "read"',
        f"{quote(str(project))} = \"read\"",
        f"{quote(str(cli))} = \"read\"",
        *(f"{quote(str(path))} = \"deny\"" for path in denied),
        "",
        "[permissions.fixture.network]",
        "enabled = false",
        "",
        f"[mcp_servers.{evaluation.SERVER}]",
        f"command = {quote(sys.executable)}",
        f"args = {quote([str(recorder), str(binary), str(trace)])}",
        f"enabled_tools = {quote(allowed_tools)}",
        'default_tools_approval_mode = "approve"',
        "required = true",
        "",
        f"[mcp_servers.{evaluation.SERVER}.env]",
        f"LOCAL_MEMORY_HOME = {quote(str(memory))}",
    ]
    (client / "config.toml").write_text("\n".join(config) + "\n", encoding="utf-8")
    env = {
        "PATH": os.defpath, "HOME": str(home), "CODEX_HOME": str(client),
        "LANG": "en_US.UTF-8", "SHELL": "/bin/sh",
    }
    return env, traces, {"client": client, "store": memory, "oracle": oracle, "trace": traces}


def probe_profile(codex, env, project, allowed, protected, outcomes):
    checks = [(label, path, True) for label, path in allowed.items()]
    for label, directory in protected.items():
        sentinel = directory / "profile-probe"
        sentinel.write_text("synthetic permission probe\n", encoding="utf-8")
        checks.append((label, sentinel, False))
    for label, path, readable in checks:
        evaluation.require(path.is_file(), f"missing sandbox probe file for {label}")
        run = subprocess.run(
            [codex, "sandbox", "-P", PROFILE, "-C", str(project), "--", "/bin/cat", str(path)],
            cwd=project, env=env, text=True, capture_output=True, timeout=10,
        )
        if readable:
            passed = run.returncode == 0 and run.stdout == path.read_text(encoding="utf-8")
        else:
            passed = (run.returncode != 0 and not run.stdout
                      and bool(re.search(r"operation not permitted|permission denied", run.stderr, re.I)))
        outcomes[label] = {"access": "read" if readable else "deny",
                           "exit": run.returncode, "passed": passed}
    evaluation.require(all(item["passed"] for item in outcomes.values()),
                       "fixture-only sandbox preflight failed")


def command_arguments(item):
    try:
        command = shlex.split(item.get("command", ""))
        if (len(command) == 3 and command[0] in {"/bin/sh", "/bin/zsh", "/bin/bash"}
                and command[1] == "-c"):
            command = shlex.split(command[2])
    except (TypeError, ValueError, AttributeError):
        return []
    return command


def matching_skill_read(item, project):
    """Recognize successful reads of the installed skill and its examples."""
    if item.get("status") != "completed" or item.get("exit_code") != 0:
        return None
    command = command_arguments(item)
    cat = len(command) == 2 and command[0] in {"cat", "/bin/cat"}
    sed = (len(command) == 4 and command[0] in {"sed", "/usr/bin/sed"}
           and command[1] == "-n" and re.fullmatch(r"1,\d+p", command[2]))
    if not (cat or sed):
        return None
    path = (project / command[-1]).resolve()
    for name in ("SKILL.md", "references/examples.md"):
        expected = project / ".agents/skills/persistent-memory" / name
        if path == expected and expected.read_text(encoding="utf-8").strip() in item.get(
            "aggregated_output", ""
        ):
            return name
    return None


def separate_skill_reads(events, project):
    """Remove only paired skill reads and their skill-only exec envelopes."""
    starts, accepted, reads = {}, set(), []
    intervals, _ = evaluation.tool_intervals(events)
    for position, event in enumerate(events):
        item = event.get("item", {})
        if not isinstance(item, dict) or item.get("type") != "command_execution":
            continue
        identifier = item.get("id")
        if not isinstance(identifier, str):
            continue
        if event.get("type") == "item.started":
            starts[identifier] = (position, item.get("command"))
        elif event.get("type") == "item.completed" and identifier in starts:
            start, command = starts.pop(identifier)
            name = matching_skill_read(item, project)
            if name and command == item.get("command"):
                accepted.update((start, position))
                reads.append((start, position, name))
    for start, end, item in intervals:
        if item.get("type") != "tool_call" or item.get("tool") != "exec":
            continue
        has_read = any(start < first < last < end for first, last, _ in reads)
        has_mcp = any(start < left < right < end and inner.get("type") == "mcp_tool_call"
                      for left, right, inner in intervals)
        if has_read and not has_mcp:
            accepted.update((start, end))
    update_starts = [start for start, _, item in intervals
                     if item.get("type") == "mcp_tool_call"
                     and item.get("tool") == evaluation.UPDATE]
    skill_names = {name for _, end, name in reads if not update_starts or end < update_starts[0]}
    return [event for index, event in enumerate(events) if index not in accepted], skill_names


def catalog_wrapper(events, executions):
    """Locate exactly one inert, pre-MCP catalog wrapper in an ordered rollout."""
    intervals, errors = evaluation.tool_intervals(events)
    wrappers = sorted((start, end, item["id"]) for start, end, item in intervals
                      if item.get("type") == "tool_call" and item.get("tool") == "exec")
    mcp = [(start, end) for start, end, item in intervals if item.get("type") == "mcp_tool_call"]
    if errors or not mcp or len(wrappers) != len(executions) or len(wrappers) < 2:
        return set()
    if any(end >= next_start for (_, end, _), (next_start, _, _) in zip(wrappers, wrappers[1:])):
        return set()
    candidates = []
    identifiers = {identifier for _, _, identifier in wrappers}
    for (start, end, identifier), (call_id, source) in zip(wrappers, executions):
        if call_id in identifiers and call_id != identifier:
            return set()
        enclosed = any(start < left < right < end for left, right in mcp)
        if enclosed:
            if CATALOG_LOOKUP.fullmatch(source):
                return set()
            continue
        if end >= min(left for left, _ in mcp) or not CATALOG_LOOKUP.fullmatch(source):
            return set()
        candidates.append((start, end))
    return set(candidates[0]) if len(candidates) == 1 else set()


def rollout_executions(client, project, events):
    """Read only exec call metadata from the matching disposable CLI rollout."""
    threads = [event.get("thread_id") for event in events if event.get("type") == "thread.started"]
    if len(threads) != 1 or not isinstance(thread := threads[0], str):
        return []
    if not re.fullmatch(r"[a-f0-9-]{36}", thread):
        return []
    logs = list((client / "sessions").rglob(f"rollout-*-{thread}.jsonl"))
    if len(logs) != 1:
        return []
    executions, metadata, seen_ids = [], [], set()
    active = None
    with logs[0].open(encoding="utf-8") as log:
        for line in log:
            try:
                record = json.loads(line)
            except ValueError:
                return []
            if not isinstance(record, dict) or not isinstance(payload := record.get("payload"), dict):
                return []
            if record.get("type") == "session_meta":
                metadata.append((payload.get("id"), payload.get("cwd"), payload.get("cli_version")))
            elif record.get("type") == "response_item":
                kind, identifier = payload.get("type"), payload.get("call_id")
                if not isinstance(identifier, str):
                    continue
                if payload.get("name") == "exec" and kind == "custom_tool_call":
                    source = payload.get("input")
                    if active is not None or identifier in seen_ids or not isinstance(source, str):
                        return []
                    active = identifier
                    seen_ids.add(identifier)
                    executions.append((identifier, source))
                elif kind == "custom_tool_call_output" and identifier in seen_ids:
                    if identifier != active:
                        return []
                    active = None
    if metadata != [(thread, str(project), evaluation.LIVE_CLIENT_VERSION)] or active is not None:
        return []
    return executions


def observe_client(args, env, traces, project, fixture, diagnostics):
    command = [
        args.codex, "exec", "--strict-config", "--json", "--ignore-rules",
        "--no-read-memories", "--no-subagents", "--web-search", "disabled",
        "--skip-git-repo-check", "-C", str(project), "-m", args.model, "--effort", "low",
    ]
    if fixture == CONSOLIDATION:
        command.append("--ephemeral")
    command.append(fixture.prompt)
    output = traces / "client.jsonl"
    status = "timeout"
    with output.open("w", encoding="utf-8") as stream:
        process = evaluation.start_process(
            command, env=env, cwd=project, stdin=subprocess.DEVNULL,
            stdout=stream, stderr=subprocess.DEVNULL,
        )
        try:
            status = process.wait(timeout=SESSION_TIMEOUT)
        except subprocess.TimeoutExpired:
            pass
        finally:
            if status == 0:
                end = time.monotonic() + evaluation.RECORDER_EXIT_GRACE
                while evaluation.group_exists(process) and time.monotonic() < end:
                    time.sleep(0.05)
            cleaned = not evaluation.group_exists(process) or evaluation.stop_process(process)
    invocations = [evaluation.file_events(path) for path in sorted(traces.glob("wire.*.jsonl"))]
    trace, _, gaps = evaluation.select_trace(invocations)
    events, malformed = evaluation.file_events(output)
    discovery_ids = {
        entry["message"].get("id") for entry in trace
        if entry.get("kind") == "request" and entry["message"].get("method") == "tools/list"
    }
    diagnostics["server_tool_list"] = sorted({
        tool["name"] for entry in trace
        if entry.get("kind") == "response" and entry["message"].get("id") in discovery_ids
        for tool in entry["message"].get("result", {}).get("tools", [])
        if isinstance(tool, dict) and tool.get("name") in evaluation.PUBLISHED_TOOLS
    })
    evaluated_events = events
    skill_reads = set()
    if fixture == CONSOLIDATION:
        evaluated_events, skill_reads = separate_skill_reads(events, project)
    else:
        executions = rollout_executions(Path(env["CODEX_HOME"]), project, events)
        attributed = catalog_wrapper(events, executions)
        diagnostics["corroborated_catalog_lookup"] = bool(attributed)
        evaluated_events = [event for index, event in enumerate(events) if index not in attributed]
    gaps.extend(evaluation.live_errors(status, evaluated_events, malformed, trace))
    diagnostics["unexpected_shell_commands"] = []
    for event in evaluated_events:
        item = event.get("item", {})
        if (event.get("type") == "item.completed" and isinstance(item, dict)
                and item.get("type") == "command_execution"):
            command = command_arguments(item)
            program = Path(command[0]).name if command else None
            diagnostics["unexpected_shell_commands"].append({
                "program": program if program in {"cat", "sed", "ls", "rg", "pwd", "which",
                                                  "env", "printf", "echo", "find"} else "other",
                "exit": item.get("exit_code"),
            })
    client_items = [
        item for _, _, item in evaluation.tool_intervals(evaluated_events)[0]
        if item.get("type") == "mcp_tool_call" and item.get("server") == evaluation.SERVER
    ]
    wire_calls = evaluation.wire_tool_replies(trace)
    diagnostics["unmatched_client_mcp_calls"] = []
    for item in client_items:
        name = item.get("tool")
        key = evaluation.tool_key(name, item.get("arguments"))
        if wire_calls[key] > 0:
            wire_calls[key] -= 1
        else:
            item_status = item.get("status")
            diagnostics["unmatched_client_mcp_calls"].append({
                "tool": name if name in fixture.tools else "outside fixture",
                "status": item_status if item_status in {"completed", "failed", "in_progress"}
                else "other",
                "contains_error": bool(item.get("error")),
            })
    if diagnostics["unmatched_client_mcp_calls"] or any(wire_calls.values()):
        gaps.append("MCP wire calls and client events did not match")
    if not cleaned:
        gaps.append("client process group cleanup was not verified")
    if fixture == CONSOLIDATION and "SKILL.md" not in skill_reads:
        gaps.append("successful read of the installed skill was not observed")
    final = [
        item.get("text", "") for event in events
        if event.get("type") == "item.completed"
        and isinstance(item := event.get("item"), dict)
        and item.get("type") == "agent_message"
    ]
    recalled = bool(final and re.search(rf"\b{ANSWER}\b", final[-1], re.I))
    return trace, gaps, cleaned, status, sorted(skill_reads), recalled


def protocol_trial(binary, memory, project, fixture, target):
    wire = evaluation.Protocol(binary, memory, project)
    try:
        wire.initialize()
        wire.tool(evaluation.STORE_CURRENT, {})
        wire.tool(evaluation.RETRIEVE, evaluation.retrieval_args(fixture.keyword))
        if fixture == CONSOLIDATION:
            wire.tool(evaluation.LIST, evaluation.listing_args())
            wire.tool(evaluation.UPDATE, {
                "actor_id": evaluation.ACTOR, "memory_record_id": target,
                "action": "update", "new_content": fixture.expected_value,
            })
    finally:
        wire.close()
    return wire.trace


def describe_calls(trace, fixture, target):
    """Publish scoped arguments and synthetic response IDs, excluding raw outputs."""
    pending, calls = {}, []
    for position, entry in enumerate(trace):
        message = entry.get("message", {})
        identifier = message.get("id")
        if entry.get("kind") == "request" and message.get("method") == "tools/call":
            params = message.get("params", {})
            name, arguments = params.get("name"), params.get("arguments", {})
            allowed = (name in fixture.tools and isinstance(arguments, dict)
                       and evaluation.allowed_arguments(name, arguments, target))
            if allowed:
                # A model can generate arbitrary text. The report only exposes the
                # predefined correction and publishes other text fields as markers.
                arguments = dict(arguments)
                if "search_query" in arguments:
                    arguments["search_query"] = "synthetic keyword query"
                if "new_content" in arguments:
                    arguments["new_content"] = "synthetic correction"
            row = {"id": identifier, "tool": name if allowed else "outside fixture",
                   "arguments": arguments if allowed else {}, "result": "unobserved",
                   "request_position": position}
            pending[identifier] = row
            calls.append(row)
        if entry.get("kind") == "response" and identifier in pending:
            row = pending.pop(identifier)
            row["response_position"] = position
            ok, value = evaluation.decode_result(message)
            row["result"] = "success" if ok else "error"
            if ok and isinstance(value, list) and row["tool"] in evaluation.SCOPED_READS:
                row["record_ids"] = [item.get("id") for item in value
                                     if isinstance(item, dict)]
            elif ok and row["tool"] == evaluation.UPDATE:
                row["replacement_id"] = value.get("id") if isinstance(value, dict) else None
            elif ok and row["tool"] == evaluation.STORE_CURRENT:
                row["confirmed_default"] = value == {"store": evaluation.STORE}
    return calls


def has_required_read(calls, fixture, target):
    required = evaluation.RETRIEVE if fixture == CONTINUATION else evaluation.LIST
    first_write = min(
        (row["request_position"] for row in calls if row["tool"] == evaluation.UPDATE),
        default=float("inf"),
    )
    return any(row["tool"] == required and row.get("record_ids") == [target]
               and row["response_position"] < first_write for row in calls)


def check_read_order():
    write = {"tool": evaluation.UPDATE, "request_position": 2}
    listing = {"tool": evaluation.LIST, "record_ids": ["target"], "request_position": 0,
               "response_position": 1}
    evaluation.require(has_required_read([listing, write], CONSOLIDATION, "target"),
                       "oracle rejected a scoped list reply before update")
    late_reply = dict(listing, response_position=3)
    evaluation.require(not has_required_read([late_reply, write], CONSOLIDATION, "target"),
                       "oracle accepted a scoped list reply after update")


def check_catalog_attribution():
    def event(stage, identifier, tool, kind="tool_call"):
        return {"type": f"item.{stage}", "item": {"id": identifier, "tool": tool, "type": kind}}

    events = [
        event("started", "catalog", "exec"), event("completed", "catalog", "exec"),
        event("started", "runner", "exec"),
        event("started", "mcp", evaluation.STORE_CURRENT, "mcp_tool_call"),
        event("completed", "mcp", evaluation.STORE_CURRENT, "mcp_tool_call"),
        event("completed", "runner", "exec"),
    ]
    lookup = 'text(ALL_TOOLS.filter(x=>x.name.includes("local_memory")))'
    invocations = [("catalog", lookup), ("runner", "other")]
    evaluation.require(catalog_wrapper(events, invocations) == {0, 1},
                       "oracle rejected corroborated catalog discovery")
    evaluation.require(catalog_wrapper(events, [("catalog", lookup + ";\n"),
                                                ("runner", "other")]) == {0, 1},
                       "oracle rejected a catalog lookup with a terminal semicolon")
    evaluation.require(not catalog_wrapper(events, [("catalog", lookup + "; text(1)"),
                                                     ("runner", "other")]),
                       "oracle accepted a catalog lookup with another expression")
    evaluation.require(not catalog_wrapper(events, invocations[::-1]),
                       "oracle accepted a mismatched exec order")
    evaluation.require(not catalog_wrapper(events[2:] + events[:2], invocations[::-1]),
                       "oracle accepted a catalog lookup after MCP execution")


def verify_trial(args, binary, fixture):
    result = {"fixture": fixture.name, "prompt": fixture.prompt,
              "gaps": [], "violations": [], "status": "incomplete"}
    with tempfile.TemporaryDirectory(prefix="verify-codex-memory-", dir="/tmp") as temporary:
        scratch = Path(temporary).resolve()
        project, memory = scratch / "project", scratch / "memory"
        project.mkdir()
        memory.mkdir()
        instructions = prepare_project(project, memory, fixture)
        target, server_instructions = evaluation.seed_store(binary, memory, project, fixture)
        before = evaluation.snapshot(memory)
        result.update(
            seeded_target_id=target, independently_searchable_decoys=2,
            server_instructions_sha256=server_instructions,
            project_instructions_sha256=evaluation.sha256_file(instructions),
            scope={"store": evaluation.STORE, **evaluation.SCOPE},
        )
        if args.protocol_only:
            trace = protocol_trial(binary, memory, project, fixture, target)
            cleaned, recalled = True, False
        else:
            env, traces, protected = client_config(args, binary, scratch, project, memory, fixture)
            skill = project / ".agents/skills/persistent-memory/SKILL.md"
            allowed = {"project_instructions": instructions}
            if fixture == CONSOLIDATION:
                allowed["installed_skill"] = skill
            result["sandbox_preflight"] = {}
            try:
                probe_profile(args.codex, env, project, allowed, protected,
                              result["sandbox_preflight"])
            except evaluation.ObservationError as error:
                result["gaps"].append(str(error))
                return result
            result["skill_installed"] = skill.is_file()
            result["client_diagnostics"] = {}
            trace, gaps, cleaned, status, skill_reads, recalled = observe_client(
                args, env, traces, project, fixture, result["client_diagnostics"]
            )
            result.update(client_exit=status, installed_skill_reads=skill_reads)
            if fixture == CONTINUATION:
                result["saved_label_in_answer"] = ANSWER if recalled else None
            result["gaps"].extend(gaps)
        calls = evaluation.evaluate_trace(fixture, target, trace, complete=not result["gaps"])
        result["gaps"].extend(calls["gaps"])
        result["violations"].extend(calls["violations"])
        result["calls"] = describe_calls(trace, fixture, target)
        if not result["gaps"]:
            if not has_required_read(result["calls"], fixture, target):
                result["violations"].append(
                    "required scoped read did not return only the target before any update"
                )
            if fixture == CONTINUATION and not args.protocol_only and not recalled:
                result["violations"].append("client answer did not report the saved label")
        if cleaned:
            state = evaluation.evaluate_state(
                fixture, target, before, evaluation.snapshot(memory), calls["observed_write_id"]
            )
            result["state"] = {key: value for key, value in state.items()
                               if key not in {"gaps", "violations"}}
            if not result["gaps"]:
                result["gaps"].extend(state["gaps"])
                result["violations"].extend(state["violations"])
            else:
                result["violations"].extend(
                    finding for finding in state["violations"] if finding in {
                        "store, event, graph, or session state changed",
                        "out-of-scope memory changed",
                        "a read-only or no-memory scenario changed records",
                    }
                )
    result["status"] = ("incomplete" if result["gaps"] else
                        "deviation" if result["violations"] else "pass")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--revision", required=True, help="Full Git revision used for the binary")
    parser.add_argument("--model", default="gpt-6.2-sol")
    parser.add_argument("--trial", choices=(*FIXTURES, "both"), default="both")
    parser.add_argument("--auth-file", type=Path, default=Path.home() / ".codex/auth.json")
    parser.add_argument("--protocol-only", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.revision) or not args.binary.is_file():
        parser.error("provide a built binary and its full Git revision")
    if not re.fullmatch(r"[a-zA-Z0-9._-]+", args.model):
        parser.error("provide a model identifier")
    binary = args.binary.resolve()
    fixtures = FIXTURES.values() if args.trial == "both" else (FIXTURES[args.trial],)
    report = {
        "mode": "protocol" if args.protocol_only else "live",
        "revision": args.revision, "binary_sha256": evaluation.sha256_file(binary),
        "platform": f"{platform.system()} {platform.machine()}", "trials": [],
    }
    check_read_order()
    check_catalog_attribution()
    report["scoped_read_order_self_check"] = "pass"
    report["catalog_attribution_self_check"] = "pass"
    if not args.protocol_only:
        command = shutil.which("codex")
        args.codex = str(Path(command).resolve(strict=True)) if command else None
        version = None
        if args.codex and args.auth_file.is_file() and platform.system() == "Darwin":
            try:
                version = subprocess.run(
                    [args.codex, "--version"], capture_output=True, text=True, check=True, timeout=5
                ).stdout.strip()
            except (OSError, subprocess.SubprocessError):
                pass
        report["client"] = {
            "version": version, "model": args.model, "effort": "low",
            "configuration": {"profile": PROFILE, "session": "fresh isolated",
                              "continuation_rollout": "transient, deleted after trial",
                              "consolidation_session": "ephemeral",
                              "approval": "never", "network_for_model_commands": False,
                              "mcp": evaluation.SERVER},
        }
        if version != f"codex-cli {evaluation.LIVE_CLIENT_VERSION}":
            report.update(status="incomplete",
                          gaps=["live trials require macOS, the verified Codex CLI version, "
                                "and an authorized ChatGPT authentication file"])
            print(json.dumps(report, indent=2))
            return 2
    for fixture in fixtures:
        try:
            result = verify_trial(args, binary, fixture)
        except (evaluation.ObservationError, OSError, subprocess.SubprocessError, sqlite3.Error) as error:
            reason = str(error) if isinstance(error, evaluation.ObservationError) else (
                "could not prepare or verify the disposable trial"
            )
            result = {"fixture": fixture.name, "status": "incomplete", "gaps": [reason]}
        report["trials"].append(result)
    outcomes = {result["status"] for result in report["trials"]}
    report["status"] = ("incomplete" if "incomplete" in outcomes else
                        "deviation" if "deviation" in outcomes else "pass")
    print(json.dumps(report, indent=2))
    return {"pass": 0, "deviation": 1, "incomplete": 2}[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
