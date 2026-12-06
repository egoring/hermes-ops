#!/usr/bin/env python3
"""Drive a Hermes profile over ACP exactly like the VS Code ACP client does, without the UI.

Usage: acp_probe.py <profile|default> '<prompt>'
initialize -> session/new (cwd ~/work) -> session/prompt once. Permission requests are answered
with the allow_once option. Prints tool-call titles and the reply text. One real LLM turn on the
profile's model (subscription credential), so keep the prompt tiny.
Afterwards prove behaviour from logs, not from the reply: profiles/<p>/logs/agent.log
(model=…), ~/.hermes/logs/skill_recommend.log (`skip platform=acp`), ~/.hermes/logs/role_guard.jsonl
(`source: acp`).
"""
import json, os, subprocess, sys, threading, time

profile, prompt = sys.argv[1], sys.argv[2]
H = os.path.expanduser("~/.hermes/hermes-agent/.hermes/bin/hermes")
args = [H, "acp"] if profile == "default" else [H, "-p", profile, "acp"]
p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                     text=True, bufsize=1, cwd=os.path.expanduser("~/work"))
pending, texts, tools = {}, [], []

def send(obj):
    p.stdin.write(json.dumps(obj) + "\n"); p.stdin.flush()

def reader():
    for line in p.stdout:
        try:
            m = json.loads(line)
        except ValueError:
            continue
        if "id" in m and ("result" in m or "error" in m):          # response to our request
            pending[m["id"]] = m
        elif m.get("method") == "session/request_permission":     # allow once
            opts = m["params"].get("options", [])
            pick = next((o["optionId"] for o in opts if o.get("kind") == "allow_once"),
                        opts[0]["optionId"] if opts else None)
            tools.append("PERMISSION: " + str(m["params"].get("toolCall", {}).get("title", "")))
            send({"jsonrpc": "2.0", "id": m["id"], "result": {"outcome": {"outcome": "selected", "optionId": pick}}})
        elif m.get("method") == "session/update":
            u = m["params"]["update"]; k = u.get("sessionUpdate")
            if k == "agent_message_chunk" and u.get("content", {}).get("type") == "text":
                texts.append(u["content"]["text"])
            elif k == "tool_call":
                tools.append("TOOL: " + str(u.get("title", ""))[:120])
        elif "id" in m and "method" in m:                          # other client requests: unsupported
            send({"jsonrpc": "2.0", "id": m["id"], "error": {"code": -32601, "message": "not supported"}})

threading.Thread(target=reader, daemon=True).start()

def call(i, method, params, timeout):
    send({"jsonrpc": "2.0", "id": i, "method": method, "params": params})
    t = time.time()
    while i not in pending:
        if time.time() - t > timeout:
            return {"error": "timeout"}
        time.sleep(0.2)
    return pending[i]

r = call(1, "initialize", {"protocolVersion": 1, "clientCapabilities": {"fs": {"readTextFile": False, "writeTextFile": False}, "terminal": False}}, 30)
print("init:", "ok" if "result" in r else r)
r = call(2, "session/new", {"cwd": os.path.expanduser("~/work"), "mcpServers": []}, 60)
sid = r.get("result", {}).get("sessionId"); print("session:", sid or r)
if sid:
    r = call(3, "session/prompt", {"sessionId": sid, "prompt": [{"type": "text", "text": prompt}]}, 240)
    print("stop:", r.get("result", {}).get("stopReason", r))
print("\n".join(tools)); print("REPLY:", "".join(texts)[:800])
p.terminate()
