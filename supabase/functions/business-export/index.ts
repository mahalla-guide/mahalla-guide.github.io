// business-export: authorized export of published businesses (admin UI).
// Actions: access | preview | download. Owner/editor only (admin_users
// role; legacy ADMIN_EMAIL counts as owner). Data = public records.json
// snapshot from the live site; revision guards preview->download drift.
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
const norm = (s: unknown) => String(s ?? "").toLowerCase()
  .replace(/[ً-ٰٟ]/g, "").replace(/[أإآ]/g, "ا").replace(/ى/g, "ي").replace(/ة/g, "ه");
async function sha(text: string): Promise<string> {
  const h = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(h)].map((b) => b.toString(16).padStart(2, "0")).join("").slice(0, 16);
}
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
  const action = String(body?.action ?? "");
  if (action === "access") return json(req, 200, { authorized: true, role });
  if (action !== "preview" && action !== "download") return json(req, 400, { error: "unknown_action" });
  const scope = body?.scope === "filtered" ? "filtered" : "all";
  const f = body?.filters ?? {};
  const get = async (p: string) => {
    const r = await fetch(`${SITE}/${p}`, { headers: { "User-Agent": "mahalla-guide business-export" } });
    if (!r.ok) throw new Error("source_unavailable");
    return await r.text();
  };
  let recordsText: string, villages: any[], hoods: any[];
  try {
    recordsText = await get("data/businesses/records.json");
    villages = JSON.parse(await get("data/geography/villages.json")).records ?? [];
    hoods = JSON.parse(await get("data/geography/neighborhoods.json")).records ?? [];
  } catch { return json(req, 502, { error: "unavailable" }); }
  const revision = await sha(recordsText);
  const all: any[] = JSON.parse(recordsText).records ?? [];
  const byV = Object.fromEntries(villages.map((v: any) => [v.id, v.name_ar]));
  const byN = Object.fromEntries(hoods.map((v: any) => [v.id, v.name_ar]));
  const areaOf = (r: any) => r.location?.village_id && byV[r.location.village_id]
    ? byV[r.location.village_id]
    : r.location?.district_id && byN[r.location.district_id] ? byN[r.location.district_id] : "مدينة المحلة الكبرى";
  const q = norm(f.q);
  const records = scope === "all" ? all : all.filter((r: any) =>
    (!f.cat || r.category_slug === f.cat) &&
    (!f.area || areaOf(r) === f.area) &&
    (!f.ver || r.verification_status === f.ver) &&
    (!q || norm(`${r.name_ar} ${r.name_en ?? ""} ${r.contact?.phone ?? ""}`).includes(q)));
  if (action === "preview") return json(req, 200, { total: records.length, revision, scope });
  if (body?.revision !== revision || body?.total !== records.length) {
    return json(req, 409, { error: "preview_changed" });
  }
  return json(req, 200, {
    records, total: records.length, scope, revision,
    generated_at: new Date().toISOString(),
  });
});
