// publish-trigger: instant dispatch of the publish-bridge workflow.
//
// Called by the admin dashboard right after a request is approved
// (status = 'معتمد للنشر'). Verifies server-side that the caller is the
// admin (Supabase Auth JWT + ADMIN_EMAIL), confirms at least one approved
// request exists, then triggers GitHub Actions workflow_dispatch for
// publish-bridge.yml on main. The GitHub token lives only in Edge Function
// secrets (GITHUB_DISPATCH_TOKEN); nothing secret reaches the browser.
//
// If this function is down or unconfigured, approvals still succeed and the
// 5-minute scheduled workflow run publishes as a safety net.

const GITHUB_REPO = "mahalla-guide/mahalla-guide.github.io";
const WORKFLOW_FILE = "publish-bridge.yml";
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
      "authorization, x-client-info, apikey, content-type",
    "Access-Control-Allow-Methods": "POST, OPTIONS",
  };
}

function json(req: Request, status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { ...corsHeaders(req), "Content-Type": "application/json" },
  });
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
  if (!supabaseUrl || !anonKey || !serviceKey || !adminEmail || !githubToken) {
    console.error("publish-trigger: missing required secrets");
    return json(req, 500, { ok: false, error: "not_configured" });
  }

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
  if (!email || email !== adminEmail) {
    return json(req, 403, { ok: false, error: "forbidden" });
  }

  // 2) Confirm there is actually an approved request waiting, so this
  //    endpoint cannot be used to spam workflow runs.
  const q = new URLSearchParams({
    status: `eq.${APPROVED}`,
    select: "request_no",
    limit: "1",
  });
  const headers: Record<string, string> = { apikey: serviceKey };
  // New sb_secret_ keys are not JWTs; only legacy service_role JWTs go in
  // the Authorization header (same rule as scripts/publish_bridge.py).
  if (!serviceKey.startsWith("sb_")) {
    headers.Authorization = `Bearer ${serviceKey}`;
  }
  const pendingRes = await fetch(`${supabaseUrl}/rest/v1/requests?${q}`, {
    headers,
  });
  if (!pendingRes.ok) {
    console.error("publish-trigger: pending check failed", pendingRes.status);
    return json(req, 502, { ok: false, error: "pending_check_failed" });
  }
  const pending = await pendingRes.json().catch(() => []);
  if (!Array.isArray(pending) || pending.length === 0) {
    return json(req, 200, { ok: true, dispatched: false, reason: "none_approved" });
  }

  // 3) Dispatch the publish-bridge workflow on main.
  const dispatchRes = await fetch(
    `https://api.github.com/repos/${GITHUB_REPO}/actions/workflows/${WORKFLOW_FILE}/dispatches`,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${githubToken}`,
        Accept: "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "Content-Type": "application/json",
        "User-Agent": "mahalla-guide publish-trigger",
      },
      body: JSON.stringify({ ref: "main", inputs: { dry_run: "false" } }),
    },
  );
  if (dispatchRes.status !== 204) {
    const detail = (await dispatchRes.text()).slice(0, 300);
    console.error("publish-trigger: dispatch failed", dispatchRes.status, detail);
    return json(req, 502, { ok: false, error: "dispatch_failed" });
  }

  return json(req, 200, { ok: true, dispatched: true });
});
