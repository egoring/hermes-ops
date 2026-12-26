# Card dispatch race and early-close checks

- Create a coder card with `--initial-status blocked`, then `edit` the body (e.g. to fill its own id into the request-review/MLflow lines), then `unblock`. A card created as ready is claimed within seconds, so a body edited right after creation may already be stale for the worker.
- When a worker card closes as "닫음" under a time-boxed criterion (e.g. "no candidate within 6 h"), check the time actually used and its `not_covered` list before accepting it. Stopping at a fraction of the box with untried routes listed is "미검증", not "닫음"; review-worker approvals have let this through.
