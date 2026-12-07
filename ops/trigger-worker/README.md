# External pipeline trigger (Cloudflare Worker)

Why: GitHub's `schedule:` is best-effort. Measured Nov 20 - Dec 6 2026: ~6 runs/day
instead of 48, median gap 3.3 h, worst 17.8 h, and half of all runs were started by the
health watchdog. A flood alert could arrive hours late. This Worker fires on exact cron
times and dispatches the workflows. The in-repo schedules and watchdog remain as fallbacks.

## One-time setup (free tier is enough)
1. Create a fine-grained GitHub token: Settings > Developer settings > Fine-grained tokens.
   Repository access: only `mathews-flood-monitor`. Permissions: Actions = Read and write
   (Metadata = Read is automatic). **Set a calendar reminder before it expires** (max 1 year).
   An expired token fails silently from the repo's point of view; the fallbacks keep running.
2. `cd ops/trigger-worker && npx wrangler login && npx wrangler deploy`
3. `npx wrangler secret put GH_TOKEN` (paste the token).
4. Verify: `curl -H "Authorization: Bearer <token>" "https://flood-monitor-trigger.<subdomain>.workers.dev/?run=update"`
   then check the Actions tab for a `workflow_dispatch` run. Cloudflare dashboard > Worker >
   Logs shows each scheduled firing.

## Calm / event cadence
The Worker wakes every 15 minutes (`2,17,32,47`) and `cadence.js` decides whether to start the
update workflow, from the age of the last published `latest_status.json`:

| Mode | When | Runs |
|---|---|---|
| calm | nothing elevated | when last status is >= 25 min old (about every 30 min) |
| event | any trigger below | when last status is >= 12 min old (about every 15 min) |
| stale / unknown | status missing, unreadable, in the future, or >= 90 min old | always (fail-safe) |

Event triggers: data quality not healthy; current tier >= 1; stage within 1 ft of the 4.0 ft
action stage; stage rising >= 0.5 ft/h within 1.5 ft of action; an NWS flood/surge/storm/tropical
alert; and, only when the forecast peak is within 12 h: forecast peak tier >= 1, hours at/above
action stage, or q90 peak within 0.25 ft of action stage.

Why calm stays at ~30 min: the site marks data stale at 90 min and gauge readings are already
~23 min old (p90 29), so a 60-min cadence would raise false "stale" banners and one missed run
at 30 min still fits inside the limit. Why 15 min in events: the gauge samples every 5 min.
Tuned by replaying 200 real statuses (Nov 1 - Dec 6 2026): ~27% event mode in that stormy period.
The health workflow is dispatched every 30 min regardless.

Check the decision without dispatching:
`curl -H "Authorization: Bearer <token>" "https://<worker>.workers.dev/?run=auto&dry=1"`

Tests: `node --test ops/trigger-worker/cadence.test.mjs` (also run by `tests/test_trigger_worker.py`).

## Notes
- Cron strings in `wrangler.toml` must match the keys in `JOBS` in `worker.js` (a test enforces
  this and that the workflow files exist).
- The update workflow uses `cancel-in-progress`; runs take under a minute so 30-minute
  spacing never overlaps.
- Do not put the token in this repo.
