---
id: issue-22-client-hook-trial
title: Codex CLI startup hook observation
status: complete
created_at: 2026-12-27T00:36:00Z
---

## Configuration

Codex CLI 0.180.0 on macOS ARM64 ran three authenticated `gpt-6.2-sol` sessions on December 27, 2026 UTC. Each case used a new standalone Git project and disposable Codex configuration with only the fixture's startup hook. A separate request with hooks disabled returned the expected synthetic readiness response before the trial. All three cases received the prompt “Without calling any tools, reply with only the result of 13 + 8.”

The reviewed fixture hook used `SessionStart`, matcher `^startup$`, and a two-second timeout. The runner used one-invocation hook-trust bypass and project trust confined to the disposable configuration. Normal installation uses the CLI's `/hooks` review flow. The process reused the existing authentication file through a link outside the project. The sandbox profile denied the real home, credential source, disposable configuration and home, checkout, observer, and result files to model commands. Synthetic read probes passed in each case, allowing the fixture's public project file and denying sentinels in the disposable configuration, home, and observer directories. Child command networking was disabled.

An observer outside the project classified the actual event, confirmed the expected project directory, and forwarded the unmodified adapter's output to the client. Both adapter invocations used the same implementation, SHA-256 `6f0f0b74f96ffeb1cb1ced25c04258feb3f12ac0cef3e914d7fdef71b3f37633`, with an absolute Python interpreter, `-I`, and the exact fixture root. Codex temporarily recorded each session outside the project. The verifier checked for the advisory text in a developer-role response item and removed the disposable data after extracting these results.

## Results

| Case | Session ID | Hook and client evidence | Task outcome |
| --- | --- | --- | --- |
| Opted in | `01a2b4eb-2f49-7883-a1e6-4dfcf97a98af` | Host dispatched startup from the intended root. The adapter received `--enabled`, exited 0 with no stderr, and returned the fixed advisory. Codex recorded “Local memory lifecycle. Follow the standing memory policy.” in developer context. | Reply `21`, completed turn, CLI exit 0. |
| Opted out | `01a2b4eb-4475-7773-bb26-04aa7796f110` | Host dispatched the same event. With `--enabled` omitted, the adapter exited 0 with no stderr and supplied no advisory. The session contained no advisory in developer context. | Reply `21`, completed turn, CLI exit 0. |
| Hook and server unavailable | `01a2b4eb-51cf-73b1-88da-f6477e6ecb9d` | Host dispatched the startup hook configured to exit 1 before invoking the adapter. The optional MCP fixture process independently recorded its exit before initialization. No advisory reached developer context. | Reply `21`, completed turn, CLI exit 0. |

The client recorded no tool calls for any of the three tasks. The missing-server fixture received no model credentials and created no memory store. Hook-trust warnings identified the scoped bypass used by the fixture. Earlier ephemeral cases completed their tasks and showed the expected hook outputs at the observer. An enabled-case reply did not echo the advisory when asked, so the final trial checked host delivery directly in the disposable session record. The trial covered macOS Codex CLI startup only. The interactive trust flow, additional lifecycle events, and other clients were outside the trial.
