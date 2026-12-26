#!/usr/bin/env python3
"""Forward MCP stdio messages and capture an ordered, private JSONL trace."""

import argparse
import json
import os
from pathlib import Path
import selectors
import signal
import subprocess
import sys
import time


SHUTDOWN_SECONDS = 5
SHUTDOWN_POLL_SECONDS = 0.1
READ_SIZE = 65536


class Trace:
    """Record observed wire messages and outstanding JSON-RPC request IDs."""

    def __init__(self, output):
        self.output = output
        self.client_ids = set()
        self.server_ids = set()

    def append(self, entry):
        self.output.write(json.dumps(entry) + "\n")
        self.output.flush()

    def message(self, kind, line):
        try:
            message = json.loads(line)
        except (UnicodeError, ValueError):
            raise ValueError("invalid JSON in MCP stream") from None
        if not isinstance(message, dict):
            raise ValueError("non-object message in MCP stream")

        self.append({"kind": kind, "message": message})
        if "id" not in message:
            return
        identifier = message["id"]
        if identifier is None:
            # JSON-RPC errors for an unidentifiable request may have a null ID.
            return
        if type(identifier) not in (str, int):
            raise ValueError("invalid JSON-RPC request ID")
        sent, received = self.client_ids, self.server_ids
        if kind == "response":
            sent, received = received, sent
        if "method" in message:
            if identifier in sent:
                raise ValueError("duplicate outstanding JSON-RPC request ID")
            sent.add(identifier)
        elif identifier in received:
            received.remove(identifier)
        else:
            raise ValueError("unmatched JSON-RPC response ID")

    def finish(self, exit_code, error):
        pending = sorted([*self.client_ids, *self.server_ids], key=str)
        self.append({
            "kind": "final",
            "server_exit": exit_code,
            "pending": pending,
            "error": error,
        })


def forward_messages(server, trace, shutdown_requested):
    """Keep the observed ordering and forward each complete line unchanged."""
    client_input = sys.stdin.buffer
    client_output = sys.stdout.buffer
    channels = (
        (client_input, server.stdin, "request"),
        (server.stdout, client_output, "response"),
    )
    deadline = None
    with selectors.DefaultSelector() as selector:
        for source, destination, kind in channels:
            selector.register(source, selectors.EVENT_READ, (destination, kind, bytearray()))
        while True:
            if deadline is None and shutdown_requested():
                _, _, partial = selector.unregister(client_input).data
                if partial:
                    raise ValueError("truncated message in MCP stream")
                server.stdin.close()
                deadline = time.monotonic() + SHUTDOWN_SECONDS
            wait = SHUTDOWN_POLL_SECONDS
            if deadline is not None:
                wait = min(wait, max(0, deadline - time.monotonic()))
            events = selector.select(wait)
            for event, _ in events:
                source = event.fileobj
                destination, kind, partial = event.data
                chunk = os.read(event.fd, READ_SIZE)
                if not chunk:
                    if partial:
                        raise ValueError("truncated message in MCP stream")
                    if kind == "response":
                        return
                    selector.unregister(source)
                    server.stdin.close()
                    deadline = time.monotonic() + SHUTDOWN_SECONDS
                    continue
                lines = (partial + chunk).split(b"\n")
                partial[:] = lines.pop()
                for line in lines:
                    wire = line + b"\n"
                    trace.message(kind, wire)
                    destination.write(wire)
                    destination.flush()
            if deadline is not None and time.monotonic() >= deadline:
                raise TimeoutError("server did not close stdout after client EOF")


def record(binary, trace_path, shutdown_requested):
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    with os.fdopen(os.open(trace_path, flags, 0o600), "w", encoding="utf-8") as output:
        trace = Trace(output)
        try:
            server = subprocess.Popen(
                [binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
            )
        except OSError:
            trace.finish(None, "could not start MCP server")
            return False

        error = None
        try:
            forward_messages(server, trace, shutdown_requested)
        except TimeoutError:
            error = "timed out waiting for the MCP server to close"
        except ValueError as exc:
            error = str(exc)
        except OSError:
            error = "failed to forward MCP message"
        finally:
            try:
                server.stdin.close()
            except OSError:
                error = error or "failed to close MCP server input"
            server.stdout.close()
            if error and server.poll() is None:
                server.kill()
            try:
                exit_code = server.wait(timeout=SHUTDOWN_SECONDS)
            except subprocess.TimeoutExpired:
                error = error or "timed out waiting for the MCP server to exit"
                server.kill()
                exit_code = server.wait()
            trace.finish(exit_code, error)

        return not error and exit_code == 0 and not (trace.client_ids or trace.server_ids)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path, help="path to the local-memory-mcp executable")
    parser.add_argument("trace_path", type=Path, help="prefix for a private per-process trace")
    args = parser.parse_args()
    if os.name != "posix":
        parser.error("the live recorder requires POSIX subprocess pipes")
    memory_home = Path(os.environ.get("LOCAL_MEMORY_HOME", ""))
    if not memory_home.is_absolute() or not memory_home.is_dir():
        parser.error("LOCAL_MEMORY_HOME must name an existing absolute directory")
    trace_path = args.trace_path.with_name(f"{args.trace_path.name}.{os.getpid()}.jsonl")
    terminating = False

    def request_shutdown(signum, frame):
        nonlocal terminating
        terminating = True

    signal.signal(signal.SIGTERM, request_shutdown)
    try:
        return 0 if record(args.binary.resolve(strict=True), trace_path, lambda: terminating) else 1
    except OSError:
        print("Could not open the recorder executable or trace file.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
