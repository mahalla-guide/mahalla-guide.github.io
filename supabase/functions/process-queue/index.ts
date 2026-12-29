// Edge Function: notify-request
// Called by a database trigger (pg_net) after each INSERT on public.requests.
// Sends (1) an admin notice to NOTIFY_TO and (2) a confirmation to the submitter if their contact is an email.
// Outbox worker (modes: kick | probe | health). Secrets (Supabase Edge Function secrets, never in the repo): SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, NOTIFY_TO, HOOK_SECRET; built-in SUPABASE_URL + SUPABASE_SERVICE_ROLE_KEY
import nodemailer from "npm:nodemailer@6.9.16";
import { createClient } from "npm:@supabase/supabase-js@2";

const ADMIN_URL = "https://www.daleelelmahalla.com/admin/";
const SITE = "https://www.daleelelmahalla.com/";
const INFO = "info@daleelelmahalla.com";

const LABELS: Record<string, Record<string, string>> = {"category": {"trade-shopping": "التجارة والتسوق", "food-restaurants": "المطاعم والأغذية", "health-medical": "الصحة والطب", "education": "التعليم", "professional-services": "الخدمات المهنية", "maintenance-crafts": "الصيانة والحرف", "automotive-transport": "السيارات والمواصلات", "financial-services": "الخدمات المالية", "public-services": "الخدمات العامة", "events-entertainment": "المناسبات والترفيه", "textiles-fabrics": "الغزل والنسيج والمنسوجات", "agriculture-livestock": "الزراعة والثروة الحيوانية"}, "location": {"city-mahalla": "مدينة المحلة الكبرى", "u001": "الوحدة المحلية: الشهيدي", "u002": "الوحدة المحلية: دمرو السادات", "u003": "الوحدة المحلية: شبرا بابل", "u004": "الوحدة المحلية: بشبيش", "u005": "الوحدة المحلية: صفط تراب", "u006": "الوحدة المحلية: محلة حسن", "u007": "الوحدة المحلية: الهياتم", "u008": "الوحدة المحلية: العامرية", "u009": "الوحدة المحلية: المعتمدية", "u010": "الوحدة المحلية: محلة أبو علي القنطرة", "u011": "الوحدة المحلية: البنوان", "u012": "الوحدة المحلية: سامول", "u013": "الوحدة المحلية: ميت الليث هاشم", "u014": "الوحدة المحلية: الجابرية", "u015": "الوحدة المحلية: نمرة البصل", "u016": "الوحدة المحلية: بلقينا", "v001": "قرية: الشهيدي (الشهيدي)", "v002": "قرية: دمرو السادات (دمرو السادات)", "v003": "قرية: شبرا بابل (شبرا بابل)", "v004": "قرية: بشبيش (بشبيش)", "v005": "قرية: صفط تراب (صفط تراب)", "v006": "قرية: محلة حسن (محلة حسن)", "v007": "قرية: الهياتم (الهياتم)", "v008": "قرية: العامرية (العامرية)", "v009": "قرية: المعتمدية (المعتمدية)", "v010": "قرية: محلة أبو علي القنطرة (محلة أبو علي القنطرة)", "v011": "قرية: البنوان (البنوان)", "v012": "قرية: سامول (سامول)", "v013": "قرية: ميت الليث هاشم (ميت الليث هاشم)", "v014": "قرية: الجابرية (الجابرية)", "v015": "قرية: نمرة البصل (نمرة البصل)", "v016": "قرية: بلقينا (بلقينا)", "v017": "قرية: الشرقية (البنوان)", "v018": "قرية: دخميس (البنوان)", "v019": "قرية: سيدى حمود (البنوان)", "v021": "قرية: كفر العبايدة (الجابرية)", "v022": "قرية: راغب الحديثة (الشهيدي)", "v023": "قرية: طنباره (الشهيدي)", "v024": "قرية: كفر البسطويسى (الشهيدي)", "v025": "قرية: كفر دخميس (الشهيدي)", "v026": "قرية: الدواخلية (العامرية)", "v027": "قرية: السجاعية (العامرية)", "v028": "قرية: دنوشر (العامرية)", "v029": "قرية: سندسيس (المعتمدية)", "v030": "قرية: الأبشيط (الهياتم)", "v032": "قرية: محلة القصب (بشبيش)", "v033": "قرية: سنبارة (دمرو السادات)", "v034": "قرية: كفر دمرو (دمرو السادات)", "v035": "قرية: طرينه (سامول)", "v036": "قرية: الكمالية (شبرا بابل)", "v037": "قرية: كفر فيالة (شبرا بابل)", "v038": "قرية: شبرا ملكان (صفط تراب)", "v039": "قرية: منية شنتنا عياش (صفط تراب)", "v040": "قرية: عطاف (محلة حسن)", "v041": "قرية: منشية الأمراء (محلة حسن)", "v042": "قرية: ميت السراج (محلة حسن)", "v045": "قرية: كفر قريطنه (نمرة البصل)", "v047": "قرية: محب الجديدة", "v048": "قرية: بطينة (محلة أبو علي القنطرة)", "v049": "قرية: القصيرية (محلة أبو علي القنطرة)", "v050": "قرية: لومانا الجديدة (بشبيش)", "v051": "قرية: أبو النجاة (بشبيش)", "v052": "قرية: الإنشاء (بشبيش)", "v053": "قرية: العتمانية (بشبيش)", "v054": "قرية: المحمودية الجديدة (محلة حسن)", "v055": "قرية: كفر الجنينة القبلي (ميت الليث هاشم)", "v056": "قرية: ديرب هاشم (محلة حسن)", "v057": "قرية: منشأة طنبارة (دمرو السادات)", "v058": "قرية: شبرا نبات (دمرو السادات)", "v059": "قرية: دمتنو (سامول)", "v060": "قرية: منشية الأوقاف (البنوان)", "v061": "قرية: كفر دمنتو (نمرة البصل)", "v062": "قرية: القراطية (الجابرية)", "v063": "قرية: كفر حجازي (شبرا بابل)", "other": "مكان آخر / غير مدرج (اكتبه في العنوان)"}};
const esc = (s: unknown) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]!));
const clean = (s: unknown, n = 600) => String(s ?? "").replace(/[\r\n\t]+/g, " ").trim().slice(0, n);
const EMAIL = /^[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}$/;

export function findEmail(contact: string): string | null {
  const m = String(contact || "").match(/[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}/);
  return m && EMAIL.test(m[0]) && m[0].length <= 120 ? m[0] : null;
}

const lab = (f: string, v: string) => (LABELS[f]?.[v] ? `${LABELS[f][v]} (${v})` : v);

export function build(rec: any) {
  const p = rec?.payload ?? {};
  const no = String(rec?.request_no ?? "");
  if (!/^MG-[0-9]{8}-[A-Z0-9]{5}$/.test(no)) throw new Error("bad request_no");
  const g = (k: string) => clean(p[k]);
  const rows: [string, string][] = [
    ["رقم الطلب", no],
    ["اسم النشاط", clean(rec.business_name, 200)],
    ["القطاع", lab("category", g("القطاع"))],
    ["التخصص", g("التخصص (اختياري)")],
    ["المنطقة", lab("location", g("المنطقة"))],
    ["العنوان", g("العنوان بالتفصيل")],
    ["الوصف", g("وصف مختصر للنشاط")],
    ["هاتف النشاط", g("رقم هاتف النشاط (اختياري)")],
    ["موافقة نشر الهاتف", g("أوافق على نشر رقم هاتف النشاط في الدليل بعد المراجعة (اختياري)") || "لا"],
    ["الموقع/فيسبوك", g("الموقع أو صفحة فيسبوك (اختياري)")],
    ["مصدر التحقق", g("كيف نتحقق من النشاط؟ (اختياري)")],
    ["اسم مقدّم الطلب", g("اسمك")],
    ["وسيلة التواصل", g("وسيلة تواصل معك (هاتف أو بريد)")],
    ["وقت الإرسال", g("وقت الإرسال")],
  ];
  const shown = rows.filter(([, v]) => v);
  const text = `طلب جديد لإضافة نشاط\n\n` + shown.map(([k, v]) => `${k}: ${v}`).join("\n") + `\n\nلوحة الإدارة: ${ADMIN_URL}\n`;
  const html = `<div dir="rtl" style="font-family:Tahoma,Arial,sans-serif;line-height:1.7"><h2>طلب جديد لإضافة نشاط</h2><table cellpadding="6" style="border-collapse:collapse">` +
    shown.map(([k, v]) => `<tr><td style="border:1px solid #ddd;background:#f6f6f6"><b>${esc(k)}</b></td><td style="border:1px solid #ddd">${esc(v)}</td></tr>`).join("") +
    `</table><p><a href="${ADMIN_URL}">فتح لوحة الإدارة</a></p></div>`;
  const contactEmail = findEmail(g("وسيلة تواصل معك (هاتف أو بريد)"));
  const confirm = contactEmail ? {
    to: contactEmail,
    subject: `تم استلام طلبك ${no} | دليل المحلة الكبرى`,
    text: `تم استلام طلبك لإضافة نشاط إلى دليل المحلة الكبرى.\n\nرقم الطلب: ${no}\nالحالة: قيد المراجعة\n\nيراجع القائم على الدليل البيانات يدوياً قبل أي إدراج، ولا يُنشر أي نشاط تلقائياً. قد يُرفض الطلب أو يُطلب استكماله.\nاحتفظ برقم الطلب لأي استفسار، وراسلنا على ${INFO}\n\n${SITE}\n`,
    html: `<div dir="rtl" style="font-family:Tahoma,Arial,sans-serif;line-height:1.8"><h2>تم استلام طلبك</h2><p>شكراً لك. وصل طلبك لإضافة نشاط إلى دليل المحلة الكبرى.</p><p>رقم الطلب: <b dir="ltr">${esc(no)}</b><br>الحالة: قيد المراجعة</p><p>يراجع القائم على الدليل البيانات يدوياً قبل أي إدراج، ولا يُنشر أي نشاط تلقائياً. قد يُرفض الطلب أو يُطلب استكماله.</p><p>احتفظ برقم الطلب لأي استفسار، وراسلنا على <a href="mailto:${INFO}">${INFO}</a></p><p><a href="${SITE}">دليل المحلة الكبرى</a></p></div>`,
  } : null;
  return { admin: { subject: `طلب جديد ${no}: ${clean(rec.business_name, 80)}`, text, html }, confirm };
}


export function buildBlogSuggestion(s: any) {
  const rows: [string, string][] = [
    ["عنوان المقال المقترح", clean(s?.title, 200)],
    ["اسم مقدّم الاقتراح", clean(s?.name, 120)],
    ["رقم الهاتف", clean(s?.phone, 40)],
    ["المدينة / القرية", clean(s?.area, 120)],
    ["إظهار اسم الناشر", s?.show_author ? "نعم" : "لا"],
    ["نص المقال / الفكرة", clean(s?.body, 1500)],
  ];
  const shown = rows.filter(([, v]) => v);
  const adminBlog = `${ADMIN_URL}#/blog`;
  const text = `اقتراح مقال جديد من زائر\n\n` + shown.map(([k, v]) => `${k}: ${v}`).join("\n") +
    `\n\nراجعه واعتمده أو ارفضه من لوحة الإدارة: ${adminBlog}\n`;
  const html = `<div dir="rtl" style="font-family:Tahoma,Arial,sans-serif;line-height:1.7"><h2>اقتراح مقال جديد من زائر</h2><table cellpadding="6" style="border-collapse:collapse">` +
    shown.map(([k, v]) => `<tr><td style="border:1px solid #ddd;background:#f6f6f6"><b>${esc(k)}</b></td><td style="border:1px solid #ddd">${esc(v)}</td></tr>`).join("") +
    `</table><p><a href="${adminBlog}">مراجعة الاقتراح في لوحة الإدارة</a></p></div>`;
  return { subject: `اقتراح مقال جديد: ${clean(s?.title, 80)}`, text, html };
}

export interface Deps {
  env: (k: string) => string | undefined;
  rpc: (fn: string, args?: Record<string, unknown>) => Promise<{ data: any; error: any }>;
  getRequest: (id: string) => Promise<{ data: any; error: any }>;
  getSuggestion?: (id: string) => Promise<{ data: any; error: any }>;
  getHealth: () => Promise<{ data: any; error: any }>;
  mk: (o: any) => any;
}
const J = (o: unknown, status = 200) => new Response(JSON.stringify(o), { status, headers: { "content-type": "application/json" } });
const errText = (e: unknown) => String((e as any)?.message ?? e ?? "error").replace(/\s+/g, " ").slice(0, 200);

export async function handle(req: Request, d: Deps): Promise<Response> {
  const url = new URL(req.url);
  if (req.method === "GET" || url.searchParams.get("mode") === "health") {
    const h = await d.getHealth();
    if (h.error) return J({ database: "unavailable", mail: "unknown" }, 503);   // no technical detail to the caller
    const o: Record<string, unknown> = {};
    for (const r of h.data ?? []) o[r.component] = { state: r.state, last_ok_at: r.last_ok_at, last_fail_at: r.last_fail_at, since: r.state_since };
    return J(o);
  }
  if (req.method !== "POST") return new Response("method", { status: 405 });
  const sec = d.env("HOOK_SECRET");
  if (!sec || req.headers.get("x-hook-secret") !== sec) return new Response("forbidden", { status: 403 });
  let mode = "kick";
  try { const b = await req.json(); if (b?.mode === "probe") mode = "probe"; } catch { /* default kick */ }

  // 1) database reachable?
  const ping = await d.rpc("report_health", { p_component: "database", p_ok: true });
  if (ping.error) return J({ ok: false, database: "unavailable" }, 503);

  // 2) claim work first (so a probe with nothing due still checks SMTP)
  const claimed = mode === "kick" ? await d.rpc("claim_notifications", { p_limit: 10 }) : { data: [], error: null };
  if (claimed.error) { await d.rpc("report_health", { p_component: "database", p_ok: false, p_error: errText(claimed.error) }); return J({ ok: false }, 503); }
  const jobs: any[] = claimed.data ?? [];

  // 3) SMTP reachable? (verify before sending, so a mail outage does not burn retries)
  const port = Number(d.env("SMTP_PORT") || 465);
  const tr = d.mk({ host: d.env("SMTP_HOST"), port, secure: port === 465, auth: { user: d.env("SMTP_USER"), pass: d.env("SMTP_PASS") }, connectionTimeout: 8000, greetingTimeout: 8000, socketTimeout: 15000 });
  let mailOk = true;
  try { await tr.verify(); } catch (e) { mailOk = false; await d.rpc("report_health", { p_component: "mail", p_ok: false, p_error: errText(e) }); }
  if (!mailOk) {
    for (const j of jobs) await d.rpc("defer_notification", { p_id: j.id, p_minutes: 2 });
    return J({ ok: true, mail: "unavailable", deferred: jobs.length });
  }
  await d.rpc("report_health", { p_component: "mail", p_ok: true });

  const from = `"دليل المحلة الكبرى" <${d.env("SMTP_USER")}>`;
  const res = { sent: 0, failed: 0, dead: 0 };
  for (const j of jobs) {
    const t0 = Date.now();
    try {
      if (j.type === "admin_blog_suggestion") {
        const sid = String(j.request_no ?? "").replace(/^blog:/, "");
        if (!/^[0-9a-f-]{36}$/i.test(sid) || !d.getSuggestion) throw new Error("suggestion unreadable");
        const s = await d.getSuggestion(sid);
        if (s.error || !s.data) throw new Error("suggestion unreadable");
        const m = buildBlogSuggestion(s.data);
        await tr.sendMail({ from, to: j.recipient, subject: m.subject, text: m.text, html: m.html });
        await d.rpc("mark_notification", { p_id: j.id, p_ok: true, p_ms: Date.now() - t0 });
        res.sent++;
        continue;
      }
      const r = await d.getRequest(j.request_id);
      if (r.error || !r.data) throw new Error("request unreadable");
      if (j.type === "admin_bulk_summary") {
        const since = new Date(j.created_at); since.setMinutes(0,0,0);
        const sum = await d.rpc("bulk_request_summary", { p_source: r.data.source, p_since: since.toISOString() });
        if (sum.error || !sum.data) throw new Error("summary unreadable");
        const items = (sum.data.items ?? []).map((x:any)=>`- ${clean(x.request_no,40)}: ${clean(x.business_name,120)} (${clean(x.status,40)})`);
        await tr.sendMail({ from, to: j.recipient,
          subject: `ملخص إدخال جماعي (${clean(r.data.source,40)}): ${sum.data.count} طلب`,
          text: `وصل ${sum.data.count} طلب من مصدر ${clean(r.data.source,40)} (جديد ${sum.data.new}، معتمد للنشر ${sum.data.approved}، تم النشر ${sum.data.published}).\n\n${items.join("\n")}\n\nلوحة الإدارة: ${ADMIN_URL}\n` });
      } else {
      const m = build(r.data);
      if (j.type === "admin_new_request") await tr.sendMail({ from, to: j.recipient, subject: m.admin.subject, text: m.admin.text, html: m.admin.html });
      else {
        if (!m.confirm || m.confirm.to !== j.recipient) throw new Error("recipient mismatch");
        await tr.sendMail({ from, replyTo: INFO, to: m.confirm.to, subject: m.confirm.subject, text: m.confirm.text, html: m.confirm.html });
      }
      }
      await d.rpc("mark_notification", { p_id: j.id, p_ok: true, p_ms: Date.now() - t0 });
      res.sent++;
    } catch (e) {
      const st = await d.rpc("mark_notification", { p_id: j.id, p_ok: false, p_error: errText(e), p_ms: Date.now() - t0 });
      if (st.data === "dead_letter") res.dead++; else res.failed++;
    }
  }

  // 4) one grouped admin alert (recoveries, dead letters), only because mail works right now
  const al = await d.rpc("take_admin_alerts");
  const alerts: any[] = al.data ?? [];
  if (alerts.length) {
    const lines = alerts.map((a) => `- ${a.kind === "dead_letter" ? "إشعار استنفد المحاولات" : "عادت الخدمة للعمل"}: ${clean(a.detail, 200)}`);
    try {
      await tr.sendMail({ from, to: d.env("NOTIFY_TO"), subject: "تنبيه إداري: دليل المحلة الكبرى", text: lines.join("\n") + `\n\n${ADMIN_URL}\n` });
    } catch { await d.rpc("untake_admin_alerts", { p_ids: alerts.map((a) => a.id) }); }
  }
  return J({ ok: true, mail: "connected", ...res });
}

if (typeof Deno !== "undefined" && (Deno as any).serve) {
  const db = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!, { auth: { persistSession: false } });
  const deps: Deps = {
    env: (k) => Deno.env.get(k),
    rpc: async (fn, args) => { const r = await db.rpc(fn, args ?? {}); return { data: r.data, error: r.error }; },
    getRequest: async (id) => { const r = await db.from("requests").select("request_no,business_name,payload,source,created_at").eq("id", id).maybeSingle(); return { data: r.data, error: r.error }; },
    getSuggestion: async (id) => { const r = await db.from("blog_suggestions").select("id,name,phone,area,title,body,show_author,created_at").eq("id", id).maybeSingle(); return { data: r.data, error: r.error }; },
    getHealth: async () => { const r = await db.from("service_health").select("component,state,last_ok_at,last_fail_at,state_since"); return { data: r.data, error: r.error }; },
    mk: (o) => nodemailer.createTransport(o),
  };
  (Deno as any).serve((req: Request) => handle(req, deps).catch(() => J({ ok: false }, 500)));
}
