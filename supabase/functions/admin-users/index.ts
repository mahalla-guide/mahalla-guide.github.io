// admin-users: owner-only management of dashboard users and roles.
//
// Actions (POST JSON): list | create {email, role} | set_role {user_id, role}
//   | set_active {user_id, is_active} | delete {user_id}
//   | reset_password {user_id} — sends that user a Supabase Auth recovery
//     email so they set their own new password; the owner never sets or
//     sees another user's password.
// Caller must be an active owner (admin_users row) or the legacy owner
// email (ADMIN_EMAIL secret) — verified server-side from the Supabase Auth
// JWT. Creating a user sends a Supabase Auth invite email (the invitee sets
// their own password); no password is generated, returned, or logged.
// The owner cannot remove, deactivate, or demote themselves, and the last
// active owner cannot be removed/demoted/deactivated.

const ROLES = ["owner", "editor", "reviewer", "viewer"];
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

// Service-key headers: new sb_secret_ keys are not JWTs and must not go in
// the Authorization header (same rule as scripts/publish_bridge.py).
function svcHeaders(serviceKey: string): Record<string, string> {
  const h: Record<string, string> = {
    apikey: serviceKey,
    "Content-Type": "application/json",
  };
  if (!serviceKey.startsWith("sb_")) h.Authorization = `Bearer ${serviceKey}`;
  return h;
}

async function callerRole(
  supabaseUrl: string,
  serviceKey: string,
  adminEmail: string,
  userId: string,
  email: string,
): Promise<string | null> {
  if (email && email === adminEmail) return "owner";
  const q = new URLSearchParams({
    user_id: `eq.${userId}`,
    is_active: "eq.true",
    select: "role",
    limit: "1",
  });
  const res = await fetch(`${supabaseUrl}/rest/v1/admin_users?${q}`, {
    headers: svcHeaders(serviceKey),
  }).catch(() => null);
  if (!res || !res.ok) return null;
  const rows = await res.json().catch(() => []);
  return Array.isArray(rows) && rows[0]?.role ? String(rows[0].role) : null;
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
  if (!supabaseUrl || !anonKey || !serviceKey || !adminEmail) {
    console.error("admin-users: missing required secrets");
    return json(req, 500, { ok: false, error: "not_configured" });
  }

  const auth = req.headers.get("Authorization") ?? "";
  if (!auth.startsWith("Bearer ")) {
    return json(req, 401, { ok: false, error: "unauthorized" });
  }
  const userRes = await fetch(`${supabaseUrl}/auth/v1/user`, {
    headers: { apikey: anonKey, Authorization: auth },
  });
  if (!userRes.ok) return json(req, 401, { ok: false, error: "unauthorized" });
  const caller = await userRes.json().catch(() => null);
  const callerId = String(caller?.id ?? "");
  const callerEmail = String(caller?.email ?? "").toLowerCase();
  if (!callerId) return json(req, 401, { ok: false, error: "unauthorized" });

  const role = await callerRole(
    supabaseUrl,
    serviceKey,
    adminEmail,
    callerId,
    callerEmail,
  );
  if (role !== "owner") return json(req, 403, { ok: false, error: "forbidden" });

  const body = await req.clone().json().catch(() => null);
  const action = String(body?.action ?? "");
  const svc = svcHeaders(serviceKey);
  const rest = `${supabaseUrl}/rest/v1/admin_users`;

  async function listUsers() {
    const res = await fetch(
      `${rest}?select=user_id,email,role,is_active,created_by,created_at,updated_at&order=created_at.asc`,
      { headers: svc },
    );
    if (!res.ok) return null;
    return await res.json().catch(() => null);
  }

  if (action === "list") {
    const users = await listUsers();
    if (!users) return json(req, 502, { ok: false, error: "list_failed" });
    return json(req, 200, { ok: true, users });
  }

  if (action === "create") {
    const email = String(body?.email ?? "").trim().toLowerCase();
    const newRole = String(body?.role ?? "");
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) || !ROLES.includes(newRole)) {
      return json(req, 400, { ok: false, error: "invalid_email_or_role" });
    }
    // Invite via Supabase Auth Admin API: sends an email; the invitee sets
    // their own password. GoTrue reads redirect_to from the QUERY STRING
    // (a body field is ignored and the link falls back to the project's
    // Site URL), so it must go in the URL. The target must also be in the
    // project's Redirect URLs allowlist, and Site URL should be the site.
    const inviteUrl = `${supabaseUrl}/auth/v1/invite?redirect_to=${
      encodeURIComponent("https://www.daleelelmahalla.com/admin/")
    }`;
    const inviteRes = await fetch(inviteUrl, {
      method: "POST",
      headers: svc,
      body: JSON.stringify({ email, data: { admin_role: newRole } }),
    });
    const invited = await inviteRes.json().catch(() => null);
    if (!inviteRes.ok || !invited?.id) {
      console.error("admin-users: invite failed", inviteRes.status);
      return json(req, 502, {
        ok: false,
        error: "invite_failed",
        detail: String(invited?.msg ?? invited?.message ?? "").slice(0, 200),
      });
    }
    const upsert = await fetch(rest, {
      method: "POST",
      headers: { ...svc, Prefer: "resolution=merge-duplicates,return=representation" },
      body: JSON.stringify({
        user_id: invited.id,
        email,
        role: newRole,
        is_active: true,
        created_by: callerEmail,
        updated_at: new Date().toISOString(),
      }),
    });
    if (!upsert.ok) {
      console.error("admin-users: role save failed", upsert.status);
      return json(req, 502, { ok: false, error: "role_save_failed" });
    }
    return json(req, 200, { ok: true, invited: email, role: newRole });
  }

  if (action === "reset_password") {
    const targetId = String(body?.user_id ?? "");
    if (!targetId) return json(req, 400, { ok: false, error: "missing_user_id" });
    const users = await listUsers();
    if (!Array.isArray(users)) {
      return json(req, 502, { ok: false, error: "list_failed" });
    }
    // Only listed dashboard users may receive a reset link from here —
    // never an arbitrary email supplied by the caller.
    const target = users.find((u: { user_id: string }) => u.user_id === targetId);
    if (!target?.email) {
      return json(req, 404, { ok: false, error: "user_not_found" });
    }
    // Recovery email via GoTrue; redirect_to must be in the query string
    // (same rule as invite) and in the project's Redirect URLs allowlist.
    // The link lands on /admin/ where the SPA shows «تعيين كلمة المرور».
    const recoverUrl = `${supabaseUrl}/auth/v1/recover?redirect_to=${
      encodeURIComponent("https://www.daleelelmahalla.com/admin/")
    }`;
    const res = await fetch(recoverUrl, {
      method: "POST",
      headers: { apikey: anonKey, "Content-Type": "application/json" },
      body: JSON.stringify({ email: target.email }),
    }).catch(() => null);
    if (!res || !res.ok) {
      console.error("admin-users: password reset failed", res?.status);
      return json(req, 502, { ok: false, error: "reset_failed" });
    }
    return json(req, 200, { ok: true, sent_to: target.email });
  }

  if (action === "set_role" || action === "set_active" || action === "delete") {
    const targetId = String(body?.user_id ?? "");
    if (!targetId) return json(req, 400, { ok: false, error: "missing_user_id" });
    const users = await listUsers();
    if (!Array.isArray(users)) {
      return json(req, 502, { ok: false, error: "list_failed" });
    }
    const target = users.find((u: { user_id: string }) => u.user_id === targetId);
    if (!target) return json(req, 404, { ok: false, error: "user_not_found" });

    const demoting = action === "set_role" && String(body?.role ?? "") !== "owner";
    const deactivating = action === "set_active" && body?.is_active === false;
    if (targetId === callerId && (demoting || deactivating || action === "delete")) {
      return json(req, 400, { ok: false, error: "cannot_modify_self" });
    }
    const activeOwners = users.filter(
      (u: { role: string; is_active: boolean }) =>
        u.role === "owner" && u.is_active,
    ).length;
    if (
      target.role === "owner" && target.is_active && activeOwners <= 1 &&
      (demoting || deactivating || action === "delete")
    ) {
      return json(req, 400, { ok: false, error: "last_owner" });
    }

    if (action === "delete") {
      // Remove the role row and the Auth user (revokes dashboard access).
      const delRow = await fetch(
        `${rest}?user_id=eq.${encodeURIComponent(targetId)}`,
        { method: "DELETE", headers: svc },
      );
      if (!delRow.ok) return json(req, 502, { ok: false, error: "delete_failed" });
      const delUser = await fetch(
        `${supabaseUrl}/auth/v1/admin/users/${encodeURIComponent(targetId)}`,
        { method: "DELETE", headers: svc },
      ).catch(() => null);
      if (!delUser || !delUser.ok) {
        console.error("admin-users: auth user delete failed", delUser?.status);
        return json(req, 200, { ok: true, warning: "role_removed_auth_kept" });
      }
      return json(req, 200, { ok: true });
    }

    const patch: Record<string, unknown> = {
      updated_at: new Date().toISOString(),
    };
    if (action === "set_role") {
      const newRole = String(body?.role ?? "");
      if (!ROLES.includes(newRole)) {
        return json(req, 400, { ok: false, error: "invalid_role" });
      }
      patch.role = newRole;
    } else {
      patch.is_active = body?.is_active === true;
    }
    const res = await fetch(
      `${rest}?user_id=eq.${encodeURIComponent(targetId)}`,
      { method: "PATCH", headers: svc, body: JSON.stringify(patch) },
    );
    if (!res.ok) return json(req, 502, { ok: false, error: "update_failed" });
    return json(req, 200, { ok: true });
  }

  return json(req, 400, { ok: false, error: "unknown_action" });
});
