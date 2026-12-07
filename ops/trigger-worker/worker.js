// Reliable external scheduler for the flood pipeline.
//
// GitHub's own `schedule:` trigger is best-effort: over 17 days it delivered ~6
// runs/day instead of 48 (gaps up to ~18 h). This Cloudflare Worker fires on exact
// cron times and asks GitHub to start the workflows via workflow_dispatch.
// The in-repo schedules and pipeline_health.py watchdog stay in place as fallbacks.
//
// Secrets (never committed):  GH_TOKEN  fine-grained PAT, this repo only,
//                             permissions: Actions = Read and write, Metadata = Read.

const REPO = 'flatfoot584/mathews-flood-monitor';
const REF = 'main';

// cron expression (must match wrangler.toml) -> workflow file to dispatch
const JOBS = {
  '7,37 * * * *': 'update_flood_monitor.yml',
  '22,52 * * * *': 'pipeline_health.yml',
};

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

export default {
  async scheduled(event, env, ctx) {
    const workflow = JOBS[event.cron];
    if (!workflow) throw new Error(`unmapped cron: ${event.cron}`);
    ctx.waitUntil(dispatch(env, workflow));
  },
  // Manual check: GET /?run=update|health with header  Authorization: Bearer <GH_TOKEN>
  async fetch(request, env) {
    const url = new URL(request.url);
    const which = url.searchParams.get('run');
    const workflow = { update: 'update_flood_monitor.yml', health: 'pipeline_health.yml' }[which];
    if (!workflow || !env.GH_TOKEN || request.headers.get('Authorization') !== `Bearer ${env.GH_TOKEN}`) {
      return new Response('not found', { status: 404 });
    }
    await dispatch(env, workflow);
    return new Response(`dispatched ${workflow}`);
  },
};
