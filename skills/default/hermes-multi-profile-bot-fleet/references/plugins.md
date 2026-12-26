# Plugin toggles, public plugin list, weekly recommendation

## Contents

- Where plugins can be toggled
- Public plugin list page
- Weekly recommendation cron

## Where plugins can be toggled

- Plugins are enabled per PROFILE (`plugins.enabled` in its config.yaml); there is no per-session switch.
  Only our own plugins could honour a per-session off list (their hooks receive `session_id`).
- Enable tries to go live in the running gateway; disable is config-only until a gateway restart.
- Web dashboard `:9119/plugins`: the list follows the selected profile, but enable/disable calls
  (`/api/dashboard/agent-plugins/...`) carry no profile and run in the launch profile, so they change
  `default` (read in v1.0.8 source; re-check after updates). Use the desktop app (Capabilities ->
  Plugins, profile-scoped) or `hermes -p <bot> plugins enable|disable <name>`.
- hermes-hub has no plugin page and is read-only by design.

## Public plugin list page

- `~/.hermes/scripts/plugin_list.py` + `plugin_list.tpl.html` -> `~/.hermes/plugin-list/index.html`
  and `plugins.json` (about 2 min, no LLM). Sources: the live catalog JSON and GitHub topic search.
- `hermes plugins search --json` without a term returned an empty list; read the catalog JSON instead.
- GitHub search returns at most 1000 rows per query, so split by `created:` range and compare the row
  count with `total_count`.
- Never claim "all plugins": repos without the topic, and private ones, are missed; topic hits also
  include repos that are not Hermes plugins. GitHub-only rows are unreviewed code.
- Third-party descriptions go into the page through `textContent`, with `<` escaped in the JSON.

## Weekly recommendation cron

- Lives on coder-bot (default has no Discord token), delivers to the alert channel, read-only prompt.
  A profile cron resolves `--script` under that profile's own `scripts/`, so a small wrapper there
  runs the shared script.
- Recommend only what fixes a measured problem; "none" is a valid result. Installing or disabling
  waits for the user's approval. Keep our own guard plugins out of removal candidates.
- Refresh the list daily with a no-agent job (deliver local, failures to the alert channel). Mark
  "new" from a stored first-seen date over 7 days, not from a diff with the previous run; otherwise
  every extra refresh erases the marks.
- Give the report each error's last occurrence and 48 h count. A plain 7-day count reports solved
  problems as open ones, and the user reads that as a new fault.
- `browser.supervisor ... connect failed (attempt n/5)` followed by `stopped after 5` is the reconnect
  loop after the browser closed (idle cleanup or end of turn). Confirm it by checking that no later
  `browser_exec` in that session failed; then list it in `KNOWN_OK` of `plugin_weekly.py`.
