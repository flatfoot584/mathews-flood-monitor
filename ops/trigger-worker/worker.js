// Reliable external scheduler for the flood pipeline, with a calm/event cadence.
//
// GitHub's own `schedule:` trigger is best-effort: over 17 days it delivered ~6 runs/day
// instead of 48 (gaps up to ~18 h). This Cloudflare Worker fires on exact cron times and asks
// GitHub to start the workflows via workflow_dispatch. The in-repo schedules and the
// pipeline_health.py watchdog stay in place as fallbacks.
//
// Update workflow: wakes every 15 min and lets cadence.js decide (~30 min when calm,
// ~15 min when conditions are elevated). Health workflow: dispatched on every wake-up.
//
// Secrets (never committed):  GH_TOKEN  fine-grained PAT, this repo only,
//                             permissions: Actions = Read and write, Metadata = Read.

import { decide } from './cadence.js';

const REPO = 'flatfoot584/mathews-flood-monitor';
const REF = 'main';
const STATUS_URL = 'https://flatfoot584.github.io/mathews-flood-monitor/latest_status.json';

// cron expression (must match wrangler.toml) -> job
const JOBS = {
  '2,17,32,47 * * * *': { workflow: 'update_flood_monitor.yml', adaptive: true },
  '22,52 * * * *': { workflow: 'pipeline_health.yml', adaptive: false },
};

async function fetchStatus() {
  try {
    // Cache-bust: GitHub Pages serves max-age=600, which would hide a just-published status.
    const response = await fetch(`${STATUS_URL}?t=${Date.now()}`, { cf: { cacheTtl: 0 } });
    return response.ok ? await response.json() : null;
  } catch (error) {
    return null;  // unknown => decide() dispatches (fail-safe)
  }
}

async function dispatch(env, workflow) {
  const url = `https://api.github.com/repos/${REPO}/actions/workflows/${workflow}/dispatches`;
  const response = await fetch(url, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${env.GH_TOKEN}`,
      Accept: 'application/vnd.github+json',
      'X-GitHub-Api-Version': '2022-11-28',
      'User-Agent': 'flood-monitor-trigger',
    },
    body: JSON.stringify({ ref: REF }),
  });
  if (response.status !== 204) {
    // Throwing surfaces the failure in Cloudflare's logs/alerts (expired token, etc.).
    throw new Error(`dispatch ${workflow} failed: ${response.status} ${await response.text()}`);
  }
}

async function run(env, job) {
  if (!job.adaptive) {
    await dispatch(env, job.workflow);
    console.log(JSON.stringify({ workflow: job.workflow, dispatched: true }));
    return;
  }
  const decision = decide(await fetchStatus(), Date.now());
  console.log(JSON.stringify({ workflow: job.workflow, ...decision }));
  if (decision.dispatch) await dispatch(env, job.workflow);
}

export default {
  async scheduled(event, env, ctx) {
    const job = JOBS[event.cron];
    if (!job) throw new Error(`unmapped cron: ${event.cron}`);
    ctx.waitUntil(run(env, job));
  },
  // Manual checks (require  Authorization: Bearer <GH_TOKEN>):
  //   /?run=update         force-dispatch the update workflow
  //   /?run=health         force-dispatch the health workflow
  //   /?run=auto&dry=1     show the calm/event decision without dispatching
  async fetch(request, env) {
    const url = new URL(request.url);
    const which = url.searchParams.get('run');
    if (!env.GH_TOKEN || request.headers.get('Authorization') !== `Bearer ${env.GH_TOKEN}`) {
      return new Response('not found', { status: 404 });
    }
    if (which === 'auto') {
      const decision = decide(await fetchStatus(), Date.now());
      if (!url.searchParams.get('dry') && decision.dispatch) await dispatch(env, JOBS['2,17,32,47 * * * *'].workflow);
      return new Response(JSON.stringify(decision, null, 2), { headers: { 'content-type': 'application/json' } });
    }
    const workflow = { update: 'update_flood_monitor.yml', health: 'pipeline_health.yml' }[which];
    if (!workflow) return new Response('not found', { status: 404 });
    await dispatch(env, workflow);
    return new Response(`dispatched ${workflow}`);
  },
};
