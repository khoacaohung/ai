"""
@explanation: ../EXPLANATION.md
@module: ai_cli_gateway

Fake `claude` CLI for tests. Ignores the prompt on stdin, echoes the session id
taken from --session-id/--resume, and emits deterministic stream-json so the
gateway's parsing + SSE framing can be tested without a real CLI.
Streamed tokens spell "Xin chào!".
"""
import json
import sys

TOKENS = ["Xin ", "chào", "!"]


def _session_id(argv):
    for flag in ("--session-id", "--resume"):
        if flag in argv:
            index = argv.index(flag)
            if index + 1 < len(argv):
                return argv[index + 1]
    return "00000000-0000-0000-0000-000000000000"


def _emit(obj):
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()


def main():
    argv = sys.argv[1:]
    session_id = _session_id(argv)
    try:
        sys.stdin.read()
    except Exception:
        pass
    _emit({"type": "system", "subtype": "init", "session_id": session_id})
    for token in TOKENS:
        _emit({
            "type": "stream_event",
            "event": {
                "type": "content_block_delta",
                "delta": {"type": "text_delta", "text": token},
            },
        })
    _emit({"type": "result", "subtype": "success", "session_id": session_id, "result": "".join(TOKENS)})


if __name__ == "__main__":
    main()
