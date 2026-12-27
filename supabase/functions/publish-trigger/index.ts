// publish-trigger: admin control dispatch (publish + daily update + status).
//
// Called by the admin dashboard right after a request is approved
// (status = 'معتمد للنشر'), an admin edit/delete/active override is saved,
// or the admin clicks a control button («التحكم والنشر»). Body action:
//   publish (default) | daily_update | daily_dry_run |
//   overture_update | overture_dry_run | wikidata_update | status
// Verifies server-side that the caller has an admin role (Supabase Auth
// JWT + admin_users role; legacy ADMIN_EMAIL counts as owner): publish /
// daily actions need owner or editor, status any active role. Confirms an
// approved request or a recent business
// override exists, then triggers GitHub Actions workflow_dispatch for
// publish-bridge.yml on main. The GitHub token lives only in Edge Function
// secrets (GITHUB_DISPATCH_TOKEN); nothing secret reaches the browser.
//
// If this function is down or unconfigured, approvals still succeed and the
// 5-minute scheduled workflow run publishes as a safety net.

const GITHUB_REPO = "mahalla-guide/mahalla-guide.github.io";
const WORKFLOWS: Record<string, { file: string; inputs: Record<string, string> }> = {
  publish: { file: "publish-bridge.yml", inputs: { dry_run: "false" } },
  daily_update: { file: "daily-source-update.yml", inputs: { dry_run: "false" } },
  daily_dry_run: { file: "daily-source-update.yml", inputs: { dry_run: "true" } },
  overture_update: { file: "trusted-sources-update.yml", inputs: { dry_run: "false", source: "overture" } },
  overture_dry_run: { file: "trusted-sources-update.yml", inputs: { dry_run: "true", source: "overture" } },
  wikidata_update: { file: "trusted-sources-update.yml", inputs: { dry_run: "false", source: "wikidata" } },
};
const APPROVED = "معتمد للنشر";
const ALLOWED_ORIGINS = new Set([
  "https://www.daleelelmahalla.com",
  "https://daleelelmahalla.com",
]);

function corsHeaders(req: Request): Record<string, string> {
  const origin = req.headers.get("Origin") ?? "";
  return {
    "Access-Control-Allow-Origin": ALLOWED_ORIGINS.has(origin)
      ? origin
      : "https://www.daleelelmahalla.com",
    "Access-Control-Allow-Headers":
      "authorization, x-client-info, x-supabase-api-version, apikey, content-type",
    "Access-Control-Allow-Methods": "POST, OPTIONS",
  };
}

function json(req: Request, status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { ...corsHeaders(req), "Content-Type": "application/json" },
  });
}

function ghHeaders(token: string): Record<string, string> {
  return {
    Authorization: `Bearer ${token}`,
    Accept: "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "mahalla-guide publish-trigger",
  };
}

async function latestRun(token: string, file: string) {
  const res = await fetch(
    `https://api.github.com/repos/${GITHUB_REPO}/actions/workflows/${file}/runs?per_page=1`,
    { headers: ghHeaders(token) },
  ).catch(() => null);
  if (!res || !res.ok) return null;
  const data = await res.json().catch(() => null);
  const run = data?.workflow_runs?.[0];
  if (!run) return null;
  return {
    name: run.name ?? file,
    status: run.status ?? null,
    conclusion: run.conclusion ?? null,
    created_at: run.created_at ?? null,
    updated_at: run.updated_at ?? null,
    event: run.event ?? null,
    html_url: run.html_url ?? null,
    run_number: run.run_number ?? null,
  };
}

Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") {
    return new Response(null, { status: 204, headers: corsHeaders(req) });
  }
  if (req.method !== "POST") {
    return json(req, 405, { ok: false, error: "method_not_allowed" });
  }

  const supabaseUrl = Deno.env.get("SUPABASE_URL") ?? "";
  const anonKey = Deno.env.get("SUPABASE_ANON_KEY") ?? "";
  const serviceKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
  const adminEmail = (Deno.env.get("ADMIN_EMAIL") ?? "").toLowerCase();
  const githubToken = Deno.env.get("GITHUB_DISPATCH_TOKEN") ?? "";
  if (!supabaseUrl || !anonKey || !serviceKey) {
    console.error("publish-trigger: missing required secrets");
    return json(req, 500, { ok: false, error: "not_configured" });
  }
  // ADMIN_EMAIL / GITHUB_DISPATCH_TOKEN are checked where used: a missing
  // GitHub token must not break status (runs read as null) and role lookup
  // via admin_users still works without the legacy owner email.

  // 1) Verify the caller's Supabase Auth JWT and admin identity.
  const auth = req.headers.get("Authorization") ?? "";
  if (!auth.startsWith("Bearer ")) {
    return json(req, 401, { ok: false, error: "unauthorized" });
  }
  const userRes = await fetch(`${supabaseUrl}/auth/v1/user`, {
    headers: { apikey: anonKey, Authorization: auth },
  });
  if (!userRes.ok) {
    return json(req, 401, { ok: false, error: "unauthorized" });
  }
  const user = await userRes.json().catch(() => null);
  const email = String(user?.email ?? "").toLowerCase();
  const userId = String(user?.id ?? "");
  if (!email || !userId) {
    return json(req, 403, { ok: false, error: "forbidden" });
  }
  // Role lookup (migration 008): legacy owner email, else active row.
  let callerRole: string | null = email === adminEmail ? "owner" : null;
  if (!callerRole) {
    const rq = new URLSearchParams({
      user_id: `eq.${userId}`, is_active: "eq.true", select: "role", limit: "1",
    });
    const roleHeaders: Record<string, string> = { apikey: serviceKey };
    if (!serviceKey.startsWith("sb_")) {
      roleHeaders.Authorization = `Bearer ${serviceKey}`;
    }
    const roleRes = await fetch(`${supabaseUrl}/rest/v1/admin_users?${rq}`, {
      headers: roleHeaders,
    }).catch(() => null);
    if (roleRes && roleRes.ok) {
      const rows = await roleRes.json().catch(() => []);
      if (Array.isArray(rows) && rows[0]?.role) callerRole = String(rows[0].role);
    }
  }
  if (!callerRole) {
    return json(req, 403, { ok: false, error: "forbidden" });
  }

  const body = await req.clone().json().catch(() => null);
  const action = String(body?.action ?? "publish");
  // Publishing/daily execution is owner/editor only; status is read-only
  // for every active role.
  if (action !== "status" && callerRole !== "owner" && callerRole !== "editor") {
    return json(req, 403, { ok: false, error: "forbidden_role" });
  }
  if (action === "status") {
    if (!githubToken) {
      return json(req, 200, { ok: true, publish: null, daily: null, trusted: null, warning: "github_token_missing" });
    }
    const [publish, daily, trusted] = await Promise.all([
      latestRun(githubToken, WORKFLOWS.publish.file),
      latestRun(githubToken, WORKFLOWS.daily_update.file),
      latestRun(githubToken, WORKFLOWS.overture_update.file),
    ]);
    return json(req, 200, { ok: true, publish, daily, trusted });
  }
  const wf = WORKFLOWS[action];
  if (!wf) return json(req, 400, { ok: false, error: "unknown_action" });
  if (!githubToken) return json(req, 500, { ok: false, error: "github_token_missing" });

  // 2) For automatic publish triggers, confirm there is actually work
  //    waiting — an approved request or a
  //    recent admin edit/delete override — so this endpoint cannot be
  //    used to spam workflow runs.
  const headers: Record<string, string> = { apikey: serviceKey };
  // New sb_secret_ keys are not JWTs; only legacy service_role JWTs go in
  // the Authorization header (same rule as scripts/publish_bridge.py).
  if (!serviceKey.startsWith("sb_")) {
    headers.Authorization = `Bearer ${serviceKey}`;
  }
  const q = new URLSearchParams({
    status: `eq.${APPROVED}`,
    select: "request_no",
    limit: "1",
  });
  const pendingRes = await fetch(`${supabaseUrl}/rest/v1/requests?${q}`, {
    headers,
  });
  if (!pendingRes.ok) {
    console.error("publish-trigger: pending check failed", pendingRes.status);
    return json(req, 502, { ok: false, error: "pending_check_failed" });
  }
  const pending = await pendingRes.json().catch(() => []);
  // Explicit admin control clicks and daily-update runs execute on
  // selection — the caller is already verified as the admin above.
  let hasWork = action !== "publish" || body?.source === "admin-control" ||
    (Array.isArray(pending) && pending.length > 0);
  if (!hasWork) {
    // Restoring a business deletes its override row, so no recent row
    // remains to detect. The caller is already verified as the admin
    // above, so an explicit admin-override dispatch is sufficient.
    if (body?.source === "admin-override" || body?.source === "admin-village") hasWork = true;
  }
  if (!hasWork) {
    // Override-only change (edit/delete/restore). A missing table
    // (migration 007 not applied yet) simply means no override work.
    const since = new Date(Date.now() - 24 * 3600 * 1000).toISOString();
    const oq = new URLSearchParams({
      updated_at: `gte.${since}`,
      select: "business_id",
      limit: "1",
    });
    const ovRes = await fetch(
      `${supabaseUrl}/rest/v1/business_overrides?${oq}`,
      { headers },
    ).catch(() => null);
    if (ovRes && ovRes.ok) {
      const ov = await ovRes.json().catch(() => []);
      hasWork = Array.isArray(ov) && ov.length > 0;
    }
  }
  if (!hasWork) {
    return json(req, 200, { ok: true, dispatched: false, reason: "none_approved" });
  }

  // 3) Dispatch the chosen workflow on main.
  const dispatchRes = await fetch(
    `https://api.github.com/repos/${GITHUB_REPO}/actions/workflows/${wf.file}/dispatches`,
    {
      method: "POST",
      headers: { ...ghHeaders(githubToken), "Content-Type": "application/json" },
      body: JSON.stringify({ ref: "main", inputs: wf.inputs }),
    },
  );
  if (dispatchRes.status !== 204) {
    const detail = (await dispatchRes.text()).slice(0, 300);
    console.error("publish-trigger: dispatch failed", dispatchRes.status, detail);
    return json(req, 502, { ok: false, error: "dispatch_failed", github_status: dispatchRes.status });
  }

  return json(req, 200, { ok: true, dispatched: true, action });
});
