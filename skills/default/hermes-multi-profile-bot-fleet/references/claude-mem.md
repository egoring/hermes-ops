# claude-mem (Claude Code memory plugin) on the user's machines

Adjacent tooling, not Hermes: `thedotmack/claude-mem`, a Claude Code plugin with a local worker
(port from `~/.claude-mem/settings.json` `CLAUDE_MEM_WORKER_PORT`), an MCP server the Claude app
spawns, and an "observer" that calls Claude to turn activity into stored observations.

## First: which environment?

Ask or infer before diagnosing: the Mac (`~/.claude-mem`, `~/.claude/settings.json`) or a Claude
Code CLOUD session (Linux VM, `/root/...`). Messages relayed from the Claude app often describe
the cloud VM. You cannot reach the cloud VM from the Mac session — never edit the Mac's
`~/.claude-mem/settings.json` to fix a cloud problem (it changes the Mac's working setup); give the
user a paste-ready request for the cloud session or a cloud-environment setting instead.

## Mac: "claude-mem is dead"

1. `grep claude-mem ~/.claude/settings.json` — `enabledPlugins["claude-mem@thedotmack"] === false`
   is the usual cause (log: "Worker not starting: claude-mem is disabled in Claude settings"). Back
   up, set only `@thedotmack` true; keep `@synced` false so hooks don't run twice.
2. Restart the worker from the installed version dir (`~/.claude/plugins/installed_plugins.json` →
   `installPath`): `bun scripts/worker-service.cjs restart`, then `curl 127.0.0.1:<port>/api/health`
   → `status ok`, `initialized`, `mcpReady`. A `~/.claude-mem/CAPTURE_BROKEN` marker from the
   disabled period can be moved to the backup dir.
3. The plugin auto-updates (new version dir appears). An MCP process the Claude app started BEFORE
   the fix keeps the old state and has no worker connection (`ps -o lstart` older than the fix):
   the user must Cmd+Q the Claude app and reopen — closing the window is not enough.
4. Prove capture resumed from the DB (`observations` max `created_at`) after a real session, not
   from health alone.

## Cloud session: observer "Not logged in" / "Observer stopped … reason=auth"

- The observer reads `CLAUDE_CODE_OAUTH_TOKEN` from `~/.claude-mem/.env` only; the VM has no
  Claude Code credentials file for it.
- Every `CLAUDE_MEM_*` setting is overridable by a process env var of the same name
  (`applyEnvOverrides` iterates all DEFAULTS keys and env wins over settings.json).
- Cloud-environment facts (code.claude.com/docs/en/cloud-environments): each session has its own
  VM, so claude-mem memory there does not carry to other sessions or the Mac; model-provider
  credentials in environment variables are withheld from commands; network secrets are never
  attached to `api.anthropic.com`; only a setup script could write a token file, leaving a
  long-lived subscription token in plaintext env config.
- Recommend turning the observer off: user adds `CLAUDE_MEM_OBSERVER_ENABLED=false` in the cloud
  environment's Environment variables (session title ⋯ → Edit environment → Save changes; applies
  to new sessions / after VM restore). The cloud session itself has no tool to edit environment
  settings, but it can edit its own `~/.claude-mem/settings.json` for the current session.
  Long-term memory belongs to Mac sessions.
