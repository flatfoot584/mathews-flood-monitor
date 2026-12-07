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

## Notes
- Cron strings in `wrangler.toml` must match the keys in `JOBS` in `worker.js` (a test enforces
  the workflow filenames exist).
- The update workflow uses `cancel-in-progress`; runs take under a minute so 30-minute
  spacing never overlaps.
- Do not put the token in this repo.
