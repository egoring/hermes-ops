#!/usr/bin/env python3
"""Check a dedicated eval API key without ever printing it.

Usage (Hermes venv has the anthropic SDK):
  ~/.hermes/hermes-agent/venv/bin/python check_eval_key.py [env_file] [VAR] [model ...]
Defaults: ~/.hermes/evals/.env, HERMES_EVAL_ANTHROPIC_API_KEY,
          claude-opus-5-5 claude-sonnet-5-5 claude-haiku-4-5

Checks: file exists + mode 600; prefix class (rejects the subscription form sk-ant-oat);
sha256 differs from the fleet key in ~/.hermes/.env ANTHROPIC_API_KEY; models.retrieve per id;
one max_tokens=5 call (~$0.0001). Exit 0 only if all pass.
"""
from __future__ import annotations

import hashlib
import stat
import sys
from pathlib import Path

ACCEPTED = ("sk-ant-api", "sk-ant-usr")  # console-issued; confirm unfamiliar prefixes with the user


def read_var(path: Path, name: str) -> str:
    if not path.exists():
        return ""
    for line in path.read_text().splitlines():
        if line.startswith(name + "="):
            return line.split("=", 1)[1].strip().strip("\"'").strip()
    return ""


def main() -> int:
    env = Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else Path.home() / ".hermes/evals/.env"
    var = sys.argv[2] if len(sys.argv) > 2 else "HERMES_EVAL_ANTHROPIC_API_KEY"
    models = sys.argv[3:] or ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-4-5"]
    ok = True
    key = read_var(env, var)
    mode = stat.S_IMODE(env.stat().st_mode) if env.exists() else None
    print(f"[1] {env} exists={env.exists()} mode={oct(mode) if mode is not None else '-'} key_set={bool(key)}")
    if not key:
        return 1
    if mode != 0o600:
        print("    chmod 600 needed"); ok = False
    parts = key.split("-")
    cls = parts[2] if key.startswith("sk-ant-") and len(parts) > 2 else "?"
    print(f"[2] prefix class: {cls}, length {len(key)}")
    if key.startswith("sk-ant-oat"):
        print("    subscription token — would draw from the bots' quota"); ok = False
    elif not key.startswith(ACCEPTED):
        print("    unfamiliar prefix — confirm with the user where it was issued"); ok = False
    bot = read_var(Path.home() / ".hermes/.env", "ANTHROPIC_API_KEY")
    same = bool(bot) and hashlib.sha256(bot.encode()).digest() == hashlib.sha256(key.encode()).digest()
    print(f"[3] same as fleet key: {same}")
    ok = ok and not same
    import anthropic
    client = anthropic.Anthropic(api_key=key, max_retries=1, timeout=30)
    for m in models:
        try:
            client.models.retrieve(m); print(f"[4] {m}: OK")
        except Exception as e:  # noqa: BLE001
            print(f"[4] {m}: FAIL {type(e).__name__}: {str(e)[:120]}"); ok = False
    try:
        r = client.messages.create(model=models[-1], max_tokens=5, messages=[{"role": "user", "content": "ping"}])
        print(f"[5] call OK (in {r.usage.input_tokens}, out {r.usage.output_tokens})")
    except Exception as e:  # noqa: BLE001
        print(f"[5] call FAIL {type(e).__name__}: {str(e)[:160]}"); ok = False
    print("result:", "PASS" if ok else "CHECK")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
