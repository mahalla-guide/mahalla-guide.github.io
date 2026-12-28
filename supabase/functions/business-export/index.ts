// business-export: export authorization only (admin UI).
// Action: access. Owner/editor only (admin_users role; legacy
// ADMIN_EMAIL counts as owner). Data is the static public snapshot,
// fetched same-origin by the admin client (PR #34); there is no
// businesses table, so this function must never query one.
const SITE = "https://www.daleelelmahalla.com";
const ALLOWED_ORIGINS = new Set([SITE, "https://daleelelmahalla.com"]);
function cors(req: Request): Record<string, string> {
  const o = req.headers.get("Origin") ?? "";
  return {
    "Access-Control-Allow-Origin": ALLOWED_ORIGINS.has(o) ? o : SITE,
    "Access-Control-Allow-Headers": "authorization, x-client-info, x-supabase-api-version, apikey, content-type",
    "Access-Control-Allow-Methods": "POST, OPTIONS",
  };
}
const json = (req: Request, s: number, b: unknown) =>
  new Response(JSON.stringify(b), { status: s, headers: { ...cors(req), "Content-Type": "application/json" } });
Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: cors(req) });
  if (req.method !== "POST") return json(req, 405, { error: "method_not_allowed" });
  const supabaseUrl = Deno.env.get("SUPABASE_URL") ?? "";
  const anonKey = Deno.env.get("SUPABASE_ANON_KEY") ?? "";
  const serviceKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
  const adminEmail = (Deno.env.get("ADMIN_EMAIL") ?? "").toLowerCase();
  if (!supabaseUrl || !anonKey || !serviceKey) return json(req, 500, { error: "not_configured" });
  const auth = req.headers.get("Authorization") ?? "";
  if (!auth.startsWith("Bearer ")) return json(req, 401, { error: "sign_in_required" });
  const userRes = await fetch(`${supabaseUrl}/auth/v1/user`, { headers: { apikey: anonKey, Authorization: auth } });
  if (!userRes.ok) return json(req, 401, { error: "sign_in_required" });
  const user = await userRes.json().catch(() => null);
  const email = String(user?.email ?? "").toLowerCase();
  const userId = String(user?.id ?? "");
  let role: string | null = adminEmail && email === adminEmail ? "owner" : null;
  if (!role && userId) {
    const h: Record<string, string> = { apikey: serviceKey };
    if (!serviceKey.startsWith("sb_")) h.Authorization = `Bearer ${serviceKey}`;
    const q = new URLSearchParams({ user_id: `eq.${userId}`, is_active: "eq.true", select: "role", limit: "1" });
    const r = await fetch(`${supabaseUrl}/rest/v1/admin_users?${q}`, { headers: h }).catch(() => null);
    if (r?.ok) { const rows = await r.json().catch(() => []); if (rows[0]?.role) role = String(rows[0].role); }
  }
  if (role !== "owner" && role !== "editor") return json(req, 403, { error: "admin_required" });
  const body = await req.json().catch(() => null);
  if (String(body?.action ?? "") !== "access") {
    return json(req, 400, { error: "unknown_action" });
  }
  return json(req, 200, { authorized: true, role });
});
