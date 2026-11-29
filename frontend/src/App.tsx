import { useEffect, useState, FormEvent } from "react";
import { PlayerArea, Calendar, Team, Audit, PublicClub, PrivacyText, Tpv } from "./extra";
import { PaninoTag, PaninoFooter } from "./panino";

const API: string = import.meta.env.VITE_API ?? (import.meta.env.DEV ? "http://localhost:8000" : "/api");
const DEMO = !!import.meta.env.VITE_DEMO;
const DEMO_PASS = "Demo1234!";
const DEMO_USERS: [string, string][] = [["Jugador", "jugador@demo.pro"], ["Recepción", "recepcion@demo.pro"], ["Admin club", "admin@demo.pro"], ["Superadmin", "root@demo.pro"]];
let token = localStorage.getItem("t") ?? "";
let actingClub = "";
export async function api<T = any>(path: string, method = "GET", body?: unknown): Promise<T> {
  const r = await fetch(API + path, {
    method, body: body ? JSON.stringify(body) : undefined,
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: "Bearer " + token } : {}), ...(actingClub ? { "X-Club-Id": actingClub } : {}) },
  });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof j.detail === "string" ? j.detail : "Error inesperado");
  return j;
}

export type Me = { name: string; role: string; club: { name: string; slug: string; payment_methods: string; logo: string | null; open_hour: number; close_hour: number } | null };
export type Court = { id: number; name: string; covered: boolean; status: string; price_cents_hour: number; photo: string | null };
type Booking = { id: number; court_id: number; start: string; end: string; status: string; price_cents: number; paid: boolean; pay_method: string };
export type Bono = { id: number; kind: string; balance: number; expires: string };
type Slots = { court_id: number; name: string; slots: string[]; prices: Record<string, number> };

async function upload(path: string, f: File) {
  const r = await fetch(API + path, { method: "PUT", headers: { Authorization: "Bearer " + token, "Content-Type": f.type, ...(actingClub ? { "X-Club-Id": actingClub } : {}) }, body: f });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof j.detail === "string" ? j.detail : "No se pudo subir la imagen");
  return j;
}
export const img = (p: string | null) => (p ? API + p : null);
export function CourtPic({ src, name, className = "" }: { src: string | null; name: string; className?: string }) {
  if (src) return <img src={src} alt={name} className={"object-cover " + className} />;
  return (
    <svg viewBox="0 0 200 100" role="img" aria-label={name} className={className} preserveAspectRatio="xMidYMid slice">
      <defs><linearGradient id="cg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#0c2a4a" /><stop offset="1" stopColor="#06111f" /></linearGradient>
        <filter id="gl"><feGaussianBlur stdDeviation="1.4" result="b" /><feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge></filter></defs>
      <rect width="200" height="100" fill="url(#cg)" />
      <g stroke="#22d3ee" strokeWidth="1.2" fill="none" filter="url(#gl)" opacity=".9"><rect x="8" y="8" width="184" height="84" /><line x1="100" y1="8" x2="100" y2="92" strokeWidth="2" stroke="#a3e635" />
        <line x1="55" y1="8" x2="55" y2="92" /><line x1="145" y1="8" x2="145" y2="92" /><line x1="55" y1="50" x2="145" y2="50" /></g>
      <circle cx="132" cy="38" r="3.4" fill="#a3e635" filter="url(#gl)" />
    </svg>
  );
}
export const btn = "btn-volt";
export const input = "field w-full";
export const card = "glass rounded-2xl p-5";
export const eur = (c: number) => (c / 100).toFixed(2) + " €";

function Step({ n, t, children }: { n: number; t: string; children: React.ReactNode }) {
  return (
    <section className={card}>
      <h3 className="mb-3 flex items-center gap-2 font-bold text-white"><span className="grid h-6 w-6 place-items-center rounded-full bg-lime-400 text-xs font-bold text-ink">{n}</span>{t}</h3>
      {children}
    </section>
  );
}

function Login({ onDone }: { onDone: () => void }) {
  const [mode, setMode] = useState<"login" | "register">(new URLSearchParams(location.search).get("registro") ? "register" : "login");
  const [f, setF] = useState({ email: "", password: "", password2: "", name: "", club_slug: new URLSearchParams(location.search).get("registro") ?? "" });
  const [clubs, setClubs] = useState<{ name: string; slug: string }[]>([]);
  const [ok, setOk] = useState(false); const [show, setShow] = useState(false); const [busy, setBusy] = useState(false); const [err, setErr] = useState("");
  useEffect(() => { api("/public/clubs").then(setClubs).catch(() => {}); }, []);
  const set = (k: string) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  async function submit(e: FormEvent) {
    e.preventDefault(); setErr("");
    if (mode === "register" && f.password !== f.password2) return setErr("Las contraseñas no coinciden");
    if (mode === "register" && !ok) return setErr("Acepta el aviso de privacidad para crear la cuenta");
    setBusy(true);
    try {
      if (mode === "register") await api("/auth/register", "POST", f);
      const r = await api("/auth/login", "POST", { email: f.email, password: f.password });
      token = r.access_token; localStorage.setItem("t", token); onDone();
    } catch (x) { const m = (x as Error).message; setErr(m === "Failed to fetch" ? "No se puede conectar con el servidor. ¿Está arrancado?" : m); }
    setBusy(false);
  }
  async function demoLogin(email: string) {
    setBusy(true); setErr("");
    try { const r = await api("/auth/login", "POST", { email, password: DEMO_PASS }); token = r.access_token; localStorage.setItem("t", token); onDone(); }
    catch (x) { setErr((x as Error).message); }
    setBusy(false);
  }
  const lbl = "mb-1 block text-sm font-medium text-slate-300";
  return (
    <div className="grid min-h-screen md:grid-cols-2">
      <div className="scan relative hidden flex-col justify-between overflow-hidden border-r border-white/10 bg-gradient-to-br from-navy via-ink to-ink p-10 text-white md:flex">
        <div className="font-display text-2xl font-bold italic tracking-wide">PADELBOOK <span className="neon-text">PRO</span></div>
        <div><CourtPic src={null} name="Pista" className="mb-8 h-44 w-full rounded-2xl border border-cyan-400/30 shadow-[0_0_50px_-12px_#22d3ee]" />
          <div className="mb-3 inline-flex items-center gap-2 rounded-full border border-lime-400/30 bg-lime-400/10 px-3 py-1 text-xs font-semibold uppercase tracking-widest text-lime-300"><span className="pulse-dot" />Pistas disponibles ahora</div>
          <h2 className="text-4xl font-bold leading-[1.05]">Reserva tu pista<br /><span className="neon-text">en 60 segundos.</span></h2>
          <p className="mt-3 text-slate-400">Elige día, hora y juega. Partidas abiertas, lista de espera y bonos en una sola app.</p>
          <div className="mt-6 grid grid-cols-3 gap-3 text-center">{[["24/7", "Reserva online"], ["4", "Jugadores por partida"], ["0", "Llamadas"]].map(([a, b]) => <div key={b} className="glass rounded-xl py-3"><div className="font-display text-2xl font-bold text-lime-300">{a}</div><div className="text-[11px] uppercase tracking-wider text-slate-400">{b}</div></div>)}</div></div>
        <PaninoFooter dark />
      </div>
      <div className="flex items-center justify-center p-6">
        <form onSubmit={submit} className="glass w-full max-w-sm space-y-4 rounded-2xl p-7">
          <h1 className="text-2xl font-extrabold text-white">{mode === "login" ? "Bienvenido de nuevo" : "Crea tu cuenta de jugador"}</h1>
          {mode === "register" && <>
            <div><label htmlFor="f-name" className={lbl}>Nombre</label><input id="f-name" className={input} autoComplete="name" value={f.name} onChange={set("name")} required /></div>
            <div><label htmlFor="f-club" className={lbl}>Tu club</label>
              <select id="f-club" className={input} value={f.club_slug} onChange={set("club_slug")} required><option value="">Selecciona un club…</option>
                {clubs.map(c => <option key={c.slug} value={c.slug}>{c.name}</option>)}</select></div>
          </>}
          <div><label htmlFor="f-email" className={lbl}>Correo electrónico</label><input id="f-email" className={input} type="email" autoComplete="email" value={f.email} onChange={set("email")} required /></div>
          <div><label htmlFor="f-pass" className={lbl}>Contraseña</label>
            <div className="relative"><input id="f-pass" className={input + " pr-16"} type={show ? "text" : "password"} autoComplete={mode === "login" ? "current-password" : "new-password"} minLength={mode === "register" ? 8 : undefined} value={f.password} onChange={set("password")} required />
              <button type="button" className="absolute right-3 top-2 text-xs text-slate-400 underline" onClick={() => setShow(!show)}>{show ? "Ocultar" : "Mostrar"}</button></div>
            {mode === "register" && <p className="mt-1 text-xs text-slate-400">Mínimo 8 caracteres.</p>}</div>
          {mode === "register" && <div><label htmlFor="f-pass2" className={lbl}>Repite la contraseña</label><input id="f-pass2" className={input} type={show ? "text" : "password"} autoComplete="new-password" value={f.password2} onChange={set("password2")} required /></div>}
          {mode === "register" && <div className="space-y-1 text-sm text-slate-300"><label className="flex items-start gap-2"><input type="checkbox" className="mt-1" checked={ok} onChange={e => setOk(e.target.checked)} />
            <span>He leído y acepto el aviso de privacidad.</span></label>
            <details><summary className="cursor-pointer text-xs underline">Ver aviso de privacidad</summary><div className="mt-2"><PrivacyText /></div></details></div>}
          {err && <p role="alert" className="rounded-lg bg-red-500/10 px-3 py-2 text-sm text-red-300">{err}</p>}
          <button disabled={busy} className={btn + " w-full py-3"}>{busy ? "Un momento…" : mode === "login" ? "Entrar" : "Crear cuenta y entrar"}</button>
          <p className="text-center text-sm text-slate-300">{mode === "login" ? "¿Eres jugador nuevo? " : "¿Ya tienes cuenta? "}
            <button type="button" className="font-semibold text-white underline" onClick={() => { setErr(""); setMode(mode === "login" ? "register" : "login"); }}>{mode === "login" ? "Regístrate" : "Inicia sesión"}</button></p>
          {DEMO && mode === "login" && <div className="rounded-xl border border-cyan-400/30 bg-cyan-400/5 p-3">
            <div className="mb-2 text-xs font-semibold uppercase tracking-widest text-cyan-300">Acceso demo · 1 clic</div>
            <div className="grid grid-cols-2 gap-2">{DEMO_USERS.map(([l, e]) => <button key={e} type="button" disabled={busy} onClick={() => demoLogin(e)} className="rounded-lg border border-white/15 bg-white/5 px-3 py-2 text-sm font-semibold text-slate-200 transition hover:border-lime-400 hover:text-lime-300 disabled:opacity-50">{l}</button>)}</div></div>}
          <div className="md:hidden"><PaninoFooter /></div>
        </form>
      </div>
    </div>
  );
}

export const iso = (d: Date) => d.toLocaleDateString("sv-SE");
export const chip = (on: boolean) => "whitespace-nowrap rounded-full border px-4 py-2 text-sm font-semibold transition " + (on ? "border-lime-400 bg-lime-400/15 text-lime-300 shadow-[0_0_20px_-4px_#a3e635]" : "bg-white/5 text-slate-300 hover:border-lime-400/70 hover:text-white");
const starts = (hours: [number, number], minutes: number) => {
  const out: string[] = [];
  for (let t = hours[0] * 60; t + minutes <= hours[1] * 60; t += 30) out.push(`${String(Math.floor(t / 60)).padStart(2, "0")}:${String(t % 60).padStart(2, "0")}`);
  return out;
};
const PAY: Record<string, string> = { onsite: "En el club", bono: "Con bono", stripe: "Tarjeta" };

export function Reserve({ courts, methods, hours, onBooked }: { courts: Court[]; methods: string[]; hours?: [number, number]; onBooked: () => void }) {
  const days = Array.from({ length: 7 }, (_, i) => new Date(Date.now() + (i + 1) * 864e5));
  const [date, setDate] = useState(iso(days[0])); const [minutes, setMinutes] = useState(90);
  const [pay, setPay] = useState(methods[0] ?? "onsite");
  const [data, setData] = useState<Slots[]>([]); const [sel, setSel] = useState<{ court: number; h: string } | null>(null);
  const [msg, setMsg] = useState(""); const [bonos, setBonos] = useState<Bono[]>([]); const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false); const [level, setLevel] = useState("all"); const [wait, setWait] = useState<{ court: number; h: string } | null>(null);
  const load = () => api<Slots[]>(`/availability?date=${date}&minutes=${minutes}`).then(setData).catch(() => setData([]));
  useEffect(() => { setSel(null); setWait(null); load(); }, [date, minutes]);
  useEffect(() => { api<Bono[]>("/bonos").then(setBonos).catch(() => {}); }, [msg]);
  const chosen = sel ? data.find(d => d.court_id === sel.court) : undefined;
  async function confirmBook() {
    if (!sel) return; setBusy(true);
    try {
      const body = { court_id: sel.court, start: `${date}T${sel.h}:00`, minutes, pay_method: pay };
      const r = open ? await api("/matches", "POST", { ...body, level }) : await api("/bookings", "POST", body);
      setMsg(`✅ Reserva confirmada · ${eur(r.price_cents)}${open ? " · partida abierta: otros jugadores ya pueden apuntarse" : ""}`); setSel(null); setOpen(false); load(); onBooked();
    } catch (x) { setMsg("⚠️ " + (x as Error).message); }
    setBusy(false);
  }
  async function joinWait() {
    if (!wait) return; setBusy(true);
    try { await api("/waitlist", "POST", { court_id: wait.court, start: `${date}T${wait.h}:00`, minutes }); setMsg("🔔 Anotado. Te avisaremos aquí en cuanto se libere ese hueco"); setWait(null); onBooked(); }
    catch (x) { setMsg("⚠️ " + (x as Error).message); }
    setBusy(false);
  }
  const n = methods.length > 1 ? 4 : 3;
  return (
    <div className="space-y-4">
      {msg && <div className="rounded-xl bg-lime-400/10 text-lime-200 border border-lime-400/30 px-4 py-3 text-sm font-medium">{msg}</div>}
      <Step n={1} t="¿Qué día?"><div className="flex gap-2 overflow-x-auto pb-1">
        {days.map(d => <button key={iso(d)} className={chip(iso(d) === date)} onClick={() => setDate(iso(d))}>{d.toLocaleDateString("es-ES", { weekday: "short", day: "numeric" })}</button>)}</div></Step>
      <Step n={2} t="¿Cuánto tiempo?"><div className="flex gap-2">{[60, 90, 120].map(m => <button key={m} className={chip(m === minutes)} onClick={() => setMinutes(m)}>{m} min</button>)}</div></Step>
      {methods.length > 1 && <Step n={3} t="¿Cómo pagas?"><div className="flex flex-wrap items-center gap-2">
        {methods.map(m => <button key={m} className={chip(m === pay)} onClick={() => setPay(m)}>{PAY[m]}</button>)}
        {bonos.length > 0 && <span className="text-sm text-slate-400">Saldo: {bonos.map(b => b.kind === "hours" ? `${b.balance / 60} h` : `${b.balance} reservas`).join(" · ")}</span>}</div></Step>}
      <Step n={n} t="Elige pista y hora"><div className="grid gap-4 sm:grid-cols-2">
        {data.length === 0 && <p className="text-sm text-slate-400">No hay pistas disponibles todavía.</p>}
        {data.map(d => { const c = courts.find(x => x.id === d.court_id); return (
          <div key={d.court_id} className="overflow-hidden rounded-xl border">
            <CourtPic src={img(c?.photo ?? null)} name={d.name} className="h-28 w-full" />
            <div className="p-3"><div className="font-bold text-white">{d.name} <span className="text-xs font-normal text-slate-400">{c?.covered ? "cubierta" : "exterior"}</span></div>
              <div className="mt-2 flex flex-wrap gap-2">
                {d.slots.length === 0 && !hours && <span className="text-sm text-slate-400">Completa</span>}
                {(hours ? starts(hours, minutes) : d.slots).map(h => d.slots.includes(h)
                  ? <button key={h} onClick={() => { setWait(null); setSel({ court: d.court_id, h }); }}
                      className={"rounded-lg border px-3 py-1.5 text-sm font-semibold " + (sel?.court === d.court_id && sel.h === h ? "border-lime-400 bg-lime-400 text-ink" : "hover:bg-lime-400/20")}>{h}</button>
                  : <button key={h} title="Ocupado: pulsa para entrar en la lista de espera" onClick={() => { setSel(null); setWait({ court: d.court_id, h }); }}
                      className={"rounded-lg border border-dashed px-3 py-1.5 text-sm text-slate-400 line-through " + (wait?.court === d.court_id && wait.h === h ? "border-lime-400 bg-white/10 text-slate-300" : "")}>{h}</button>)}</div></div>
          </div>); })}</div></Step>
      {sel && chosen && (
        <div className="sticky bottom-3 flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-navy/95 backdrop-blur border border-lime-400/40 p-4 text-white shadow-[0_0_40px_-10px_#a3e635]">
          <div><div className="font-bold">{chosen.name} · {sel.h} · {minutes} min</div><div className="text-lime-300">{eur(chosen.prices[sel.h])} · {PAY[pay]}</div></div>
          <div className="flex flex-wrap items-center gap-2 text-sm"><label className="flex items-center gap-2"><input type="checkbox" checked={open} onChange={e => setOpen(e.target.checked)} />Abrir partida</label>
            {open && <select aria-label="Nivel" className="field !w-auto !py-1" value={level} onChange={e => setLevel(e.target.value)}>
              <option value="all">Todos los niveles</option><option value="beginner">Iniciación</option><option value="intermediate">Intermedio</option><option value="advanced">Avanzado</option></select>}</div>
          <button disabled={busy} onClick={confirmBook} className={btn}>{busy ? "Reservando…" : "Confirmar reserva"}</button>
        </div>)}
      {wait && !sel && (
        <div className="sticky bottom-3 flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-navy/95 backdrop-blur border border-lime-400/40 p-4 text-white shadow-[0_0_40px_-10px_#a3e635]">
          <div><div className="font-bold">{data.find(d => d.court_id === wait.court)?.name} · {wait.h} · {minutes} min</div><div className="text-sm text-slate-300">Ese hueco está ocupado. Te avisamos si se libera.</div></div>
          <button disabled={busy} onClick={joinWait} className={btn}>{busy ? "Anotando…" : "Avisarme si se libera"}</button>
        </div>)}
    </div>
  );
}

export function Bookings({ courts, staff = false }: { courts: Court[]; staff?: boolean }) {
  const [list, setList] = useState<Booking[]>([]);
  const load = () => api<Booking[]>("/bookings").then(setList);
  useEffect(() => { load(); }, []);
  return (
    <div className={card}>
      <h2 className="mb-3 font-bold">Reservas</h2>
      <table className="w-full text-left text-sm"><tbody>
        {list.map(b => (
          <tr key={b.id} className="border-t">
            <td className="py-2">{courts.find(c => c.id === b.court_id)?.name}</td>
            <td>{b.start.replace("T", " ").slice(0, 16)}</td>
            <td className={b.status === "cancelled" ? "text-red-400" : "text-emerald-400"}>{b.status}</td>
            <td>{eur(b.price_cents)} {b.status === "confirmed" && (b.paid ? "✓" : b.pay_method === "stripe"
              ? <button className="underline" onClick={() => api("/bookings/" + b.id + "/checkout", "POST").then(r => { window.location.href = r.url; }).catch(x => alert(x.message))}>Pagar</button>
              : staff ? <button className="underline" onClick={() => api("/bookings/" + b.id + "/paid", "PATCH").then(load)}>Cobrar</button> : "pendiente")}</td>
            <td>{b.status === "confirmed" && <button className="text-red-400 underline" onClick={() => api(`/bookings/${b.id}`, "DELETE").then(load)}>Cancelar</button>}</td>
          </tr>
        ))}
        {list.length === 0 && <tr><td className="text-slate-400">Sin reservas</td></tr>}
      </tbody></table>
    </div>
  );
}

function CourtAdmin({ courts, reload }: { courts: Court[]; reload: () => void }) {
  const [name, setName] = useState(""); const [price, setPrice] = useState(16); const [covered, setCovered] = useState(false); const [err, setErr] = useState("");
  async function add(e: FormEvent) {
    e.preventDefault(); setErr("");
    try { await api("/courts", "POST", { name, covered, price_cents_hour: Math.round(price * 100) }); setName(""); reload(); }
    catch (x) { setErr((x as Error).message); }
  }
  return (
    <div className={card + " space-y-3"}>
      <h2 className="font-bold">Pistas</h2>
      {courts.map(c => (
        <div key={c.id} className="flex items-center justify-between border-t pt-2 text-sm">
          <span className="flex items-center gap-2">
            <CourtPic src={img(c.photo)} name={c.name} className="h-10 w-16 rounded" />{c.name} · {eur(c.price_cents_hour)}/h
            <label className="cursor-pointer text-xs underline">Foto<input type="file" accept="image/png,image/jpeg,image/webp" className="hidden"
              onChange={e => { const f = e.target.files?.[0]; if (f) upload(`/courts/${c.id}/photo`, f).then(reload).catch(x => alert(x.message)); }} /></label>
          </span>
          <select className="field !w-auto !py-1" value={c.status} onChange={e => api(`/courts/${c.id}/status?status=${e.target.value}`, "PATCH").then(reload)}>
            <option value="available">Disponible</option><option value="maintenance">Mantenimiento</option><option value="closed">Cerrada</option>
          </select>
        </div>
      ))}
      <form onSubmit={add} className="flex flex-wrap gap-2">
        <input className={input + " !w-40"} placeholder="Nueva pista" value={name} onChange={e => setName(e.target.value)} required />
        <input className={input + " !w-24"} type="number" min={1} step={0.5} value={price} onChange={e => setPrice(+e.target.value)} />
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={covered} onChange={e => setCovered(e.target.checked)} />Cubierta</label>
        <button className={btn}>Añadir</button>
      </form>
      {err && <p className="text-sm text-red-400">{err}</p>}
    </div>
  );
}

function Economia({ methods }: { methods: string }) {
  const [rules, setRules] = useState<any[]>([]); const [msg, setMsg] = useState("");
  const [r, setR] = useState({ name: "", start_hour: 18, end_hour: 23, day_type: "all", price: 20 });
  const [b, setB] = useState({ user_email: "", kind: "hours", amount: 10, valid_days: 90 });
  const [ms, setMs] = useState(methods.split(","));
  const load = () => api("/price-rules").then(setRules);
  useEffect(() => { load(); }, []);
  const run = (f: () => Promise<unknown>, ok: string) => f().then(() => { setMsg(ok); load(); }).catch(x => setMsg((x as Error).message));
  const toggle = (m: string) => setMs(ms.includes(m) ? ms.filter(x => x !== m) : [...ms, m]);
  return (
    <div className={card + " space-y-3 md:col-span-2"}>
      <h2 className="font-bold">Economía</h2>
      {msg && <p className="rounded-lg bg-lime-400/10 text-lime-200 border border-lime-400/30 px-3 py-2 text-sm">{msg}</p>}
      <div className="flex flex-wrap items-center gap-3 text-sm">Métodos de pago:
        {["onsite", "bono", "stripe"].map(m => <label key={m}><input type="checkbox" checked={ms.includes(m)} onChange={() => toggle(m)} /> {m}</label>)}
        <button className={btn} onClick={() => run(() => api("/club/settings", "PATCH", { payment_methods: ms.join(",") }), "Métodos guardados")}>Guardar</button>
      </div>
      <h3 className="font-semibold">Tarifas por franja</h3>
      {rules.map(x => <div key={x.id} className="flex justify-between border-t pt-1 text-sm"><span>{x.name}: {x.start_hour}-{x.end_hour}h · {x.day_type} · {eur(x.price_cents_hour)}/h</span>
        <button className="text-red-400 underline" onClick={() => run(() => api("/price-rules/" + x.id, "DELETE"), "Tarifa borrada")}>Borrar</button></div>)}
      <form className="flex flex-wrap gap-2" onSubmit={e => { e.preventDefault(); run(() => api("/price-rules", "POST", { name: r.name, start_hour: r.start_hour, end_hour: r.end_hour, day_type: r.day_type, price_cents_hour: Math.round(r.price * 100) }), "Tarifa creada"); }}>
        <input className={input + " !w-36"} placeholder="Nombre" value={r.name} onChange={e => setR({ ...r, name: e.target.value })} required />
        <input className={input + " !w-20"} type="number" min={0} max={23} value={r.start_hour} onChange={e => setR({ ...r, start_hour: +e.target.value })} />
        <input className={input + " !w-20"} type="number" min={1} max={24} value={r.end_hour} onChange={e => setR({ ...r, end_hour: +e.target.value })} />
        <select className={input + " !w-auto"} value={r.day_type} onChange={e => setR({ ...r, day_type: e.target.value })}><option value="all">Todos</option><option value="weekday">L-V</option><option value="weekend">Fin de semana</option></select>
        <input className={input + " !w-24"} type="number" min={1} step={0.5} value={r.price} onChange={e => setR({ ...r, price: +e.target.value })} />
        <button className={btn}>Añadir tarifa</button>
      </form>
      <h3 className="font-semibold">Vender bono</h3>
      <form className="flex flex-wrap gap-2" onSubmit={e => { e.preventDefault(); run(() => api("/bonos", "POST", b), "Bono creado"); }}>
        <input className={input + " !w-56"} type="email" placeholder="Email del jugador" value={b.user_email} onChange={e => setB({ ...b, user_email: e.target.value })} required />
        <select className={input + " !w-auto"} value={b.kind} onChange={e => setB({ ...b, kind: e.target.value })}><option value="hours">Horas</option><option value="reservations">Reservas</option></select>
        <input className={input + " !w-20"} type="number" min={1} value={b.amount} onChange={e => setB({ ...b, amount: +e.target.value })} />
        <input className={input + " !w-24"} type="number" min={1} value={b.valid_days} onChange={e => setB({ ...b, valid_days: +e.target.value })} title="días de validez" />
        <button className={btn}>Crear bono</button>
      </form>
    </div>
  );
}

type ClubRow = { id: number; slug: string; name: string; plan: string; active: boolean; courts: number; players: number; bookings: number };

function SuperAdmin({ onEnter }: { onEnter: (c: ClubRow) => void }) {
  const [clubs, setClubs] = useState<ClubRow[]>([]); const [msg, setMsg] = useState("");
  const [f, setF] = useState({ slug: "", name: "", plan: "basic", admin_email: "", admin_password: "" });
  const load = () => api<ClubRow[]>("/clubs").then(setClubs);
  useEffect(() => { load(); }, []);
  const patch = (id: number, body: object) => api(`/clubs/${id}`, "PATCH", body).then(load).catch(x => setMsg(x.message));
  const set = (k: string) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const sum = (k: "courts" | "players" | "bookings") => clubs.reduce((a, c) => a + c[k], 0);
  const stats: [string, number][] = [["Clubes activos", clubs.filter(c => c.active).length], ["Pistas", sum("courts")], ["Jugadores", sum("players")], ["Reservas", sum("bookings")]];
  return (
    <div className="space-y-4 md:col-span-2">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">{stats.map(([l, v]) => <div key={l} className={card}><div className="text-sm text-slate-400">{l}</div><div className="text-2xl font-extrabold text-white">{v}</div></div>)}</div>
      {msg && <p className="rounded-lg bg-lime-400/10 text-lime-200 border border-lime-400/30 px-3 py-2 text-sm">{msg}</p>}
      <div className={card + " overflow-x-auto"}><h2 className="mb-3 font-bold">Clubes</h2>
        <table className="w-full text-left text-sm"><thead className="text-slate-400"><tr><th>Club</th><th>Plan</th><th>Pistas</th><th>Jugadores</th><th>Reservas</th><th></th></tr></thead><tbody>
          {clubs.map(c => <tr key={c.id} className="border-t"><td className="py-2 font-medium">{c.name}<div className="text-xs text-slate-400">/club/{c.slug}</div></td>
            <td><select className="field !w-auto !py-1" value={c.plan} onChange={e => patch(c.id, { plan: e.target.value })}><option>basic</option><option>professional</option><option>enterprise</option></select></td>
            <td>{c.courts}</td><td>{c.players}</td><td>{c.bookings}</td>
            <td className="space-x-2 whitespace-nowrap"><button className={"rounded-full px-3 py-1 text-xs font-semibold " + (c.active ? "bg-lime-400/20 text-lime-300" : "bg-red-500/15 text-red-300")} onClick={() => patch(c.id, { active: !c.active })}>{c.active ? "Activo" : "Desactivado"}</button>
              <button className="rounded-full border border-lime-400/40 bg-lime-400/10 px-3 py-1 text-xs font-semibold text-lime-300" onClick={() => onEnter(c)}>Gestionar</button></td></tr>)}
        </tbody></table></div>
      <form onSubmit={e => { e.preventDefault(); api("/clubs", "POST", f).then(() => { setMsg("Club creado"); load(); }).catch(x => setMsg(x.message)); }} className={card + " grid gap-2 md:grid-cols-3"}>
        <h2 className="font-bold md:col-span-3">Nuevo club</h2>
        <input className={input} placeholder="slug (padel-central)" value={f.slug} onChange={set("slug")} required />
        <input className={input} placeholder="Nombre" value={f.name} onChange={set("name")} required />
        <select className={input} value={f.plan} onChange={set("plan")}><option>basic</option><option>professional</option><option>enterprise</option></select>
        <input className={input} type="email" placeholder="Email del administrador" value={f.admin_email} onChange={set("admin_email")} required />
        <input className={input} type="password" minLength={8} placeholder="Contraseña (mín. 8)" value={f.admin_password} onChange={set("admin_password")} required />
        <button className={btn}>Crear club</button></form>
    </div>
  );
}

function Stats() {
  const [s, setS] = useState<any>(null);
  useEffect(() => { api("/club/stats").then(setS).catch(() => {}); }, []);
  if (!s) return null;
  const items: [string, string | number][] = [["Reservas hoy", s.today], ["Ocupación hoy", s.occupancy + " %"], ["Ingresos del mes", eur(s.revenue_month_cents)], ["Cancelaciones (mes)", s.cancelled_month], ["Pistas activas", s.courts], ["Jugadores", s.players]];
  return <div className="grid grid-cols-2 gap-3 md:col-span-2 md:grid-cols-3">{items.map(([l, v]) => <div key={l} className={card}><div className="text-sm text-slate-400">{l}</div><div className="text-2xl font-extrabold text-white">{v}</div></div>)}</div>;
}

function AdminPanel({ me, courts, reload }: { me: Me; courts: Court[]; reload: () => void }) {
  const full = me.role === "club_admin";
  const tabs = [["tpv", "TPV"], ["inicio", "Inicio"], ["calendario", "Calendario"], ["reservas", "Reservas"], ...(full ? [["pistas", "Pistas"], ["economia", "Economía"], ["equipo", "Equipo"], ["auditoria", "Actividad"]] : [])];
  const [tab, setTab] = useState(me.role === "receptionist" ? "tpv" : "inicio");
  return (<>
    <nav className="flex gap-2 overflow-x-auto md:col-span-2">{tabs.map(([k, l]) => <button key={k} className={chip(tab === k)} onClick={() => setTab(k)}>{l}</button>)}</nav>
    {tab === "tpv" && <Tpv />}
    {tab === "inicio" && <Stats />}
    {tab === "calendario" && <div className="md:col-span-2"><Calendar /></div>}
    {tab === "reservas" && <div className="md:col-span-2"><Bookings courts={courts} staff /></div>}
    {tab === "pistas" && <div className="md:col-span-2"><CourtAdmin courts={courts} reload={reload} /></div>}
    {tab === "economia" && me.club && <Economia methods={me.club.payment_methods} />}
    {tab === "equipo" && <div className="md:col-span-2"><Team /></div>}
    {tab === "auditoria" && <div className="md:col-span-2"><Audit /></div>}
  </>);
}

function Main() {
  const [me, setMe] = useState<Me | null>(null); const [real, setReal] = useState("");
  const [courts, setCourts] = useState<Court[]>([]); const [auth, setAuth] = useState(!!token);
  const [acting, setActing] = useState<ClubRow | null>(null); const [k, setK] = useState(0);
  const logout = () => { token = ""; actingClub = ""; localStorage.removeItem("t"); setAuth(false); setMe(null); setActing(null); };
  const loadCourts = () => api<Court[]>("/courts").then(setCourts).catch(() => {});
  useEffect(() => {
    if (!auth) return;
    api<Me>("/me").then(m => { setMe(m); if (!actingClub) setReal(m.role); if (m.role !== "superadmin") loadCourts(); }).catch(logout);
  }, [auth, acting]);
  const enter = (c: ClubRow | null) => { actingClub = c ? String(c.id) : ""; setMe(null); setActing(c); };
  if (!auth) return <Login onDone={() => setAuth(true)} />;
  if (!me) return null;
  const isSuper = real === "superadmin", staff = me.role === "club_admin" || me.role === "receptionist";
  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-20 flex items-center justify-between border-b border-white/10 bg-ink/70 px-5 py-3 text-white backdrop-blur-xl">
        <b className="font-display flex items-center gap-2 italic tracking-wide">PADELBOOK <span className="neon-text">PRO</span><PaninoTag />
          {me.club?.logo && <img src={img(me.club.logo)!} alt="logo" className="ml-2 h-8 rounded" />}
          {me.club && <span className="font-normal text-slate-300">{me.club.name}</span>}
          {me.role === "club_admin" && <label className="cursor-pointer text-xs font-normal underline">Logo<input type="file" accept="image/png,image/jpeg,image/webp" className="hidden"
            onChange={e => { const f = e.target.files?.[0]; if (f) upload("/club/logo", f).then(() => api<Me>("/me").then(setMe)).catch(x => alert(x.message)); }} /></label>}</b>
        <button className="text-sm underline" onClick={logout}>Salir ({me.name})</button>
      </header>
      {isSuper && acting && <div className="flex items-center justify-between bg-lime-300 px-5 py-2 text-sm font-semibold text-ink">Gestionando «{acting.name}» como superadministrador
        <button className="rounded-full bg-navy px-3 py-1 text-white" onClick={() => enter(null)}>← Volver al panel global</button></div>}
      <main className="mx-auto grid w-full max-w-5xl flex-1 content-start gap-4 p-4 md:grid-cols-2" key={acting?.id ?? 0}>
        {me.role === "superadmin" ? <SuperAdmin onEnter={enter} />
          : staff ? <AdminPanel me={me} courts={courts} reload={loadCourts} />
          : <PlayerArea me={me} courts={courts} methods={(me.club?.payment_methods ?? "onsite").split(",")} onLogout={logout} />}
      </main>
      <PaninoFooter />
    </div>
  );
}

export default function App() {
  const m = location.pathname.match(/^\/club\/([^/]+)/);  // portal público del club: /club/<slug>
  return m ? <PublicClub slug={decodeURIComponent(m[1])} /> : <Main />;
}
