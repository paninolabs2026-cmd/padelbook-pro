/* Fase 5 · Panino Labs: partidas abiertas, lista de espera, calendario, equipo, auditoría, RGPD y portal público */
import { useEffect, useState, FormEvent } from "react";
import { api, img, CourtPic, btn, input, card, eur, chip, iso, Reserve, Bookings } from "./App";
import type { Court, Me, Bono } from "./App";
import { PaninoFooter, PaninoMark } from "./panino";

const LEVEL: Record<string, string> = { all: "Todos los niveles", beginner: "Iniciación", intermediate: "Intermedio", advanced: "Avanzado" };
const when = (s: string) => new Date(s).toLocaleDateString("es-ES", { weekday: "long", day: "numeric", month: "short" }) + " · " + s.slice(11, 16);
const Empty = ({ children }: { children: React.ReactNode }) => <p className="rounded-xl border border-dashed p-4 text-sm text-slate-400">{children}</p>;

/* ---------- Partidas abiertas ---------- */
type Match = { id: number; court: string; start: string; end: string; level: string; notes: string; max_players: number; per_player_cents: number;
  players: { id: number; name: string }[]; spots_left: number; mine: boolean; joined: boolean };

export function Matches() {
  const [list, setList] = useState<Match[] | null>(null); const [msg, setMsg] = useState("");
  const load = () => api<Match[]>("/matches").then(setList).catch(() => setList([]));
  useEffect(() => { load(); }, []);
  const act = (m: Match, leave: boolean) => api(`/matches/${m.id}/join`, leave ? "DELETE" : "POST")
    .then(() => { setMsg(leave ? "Te has salido de la partida" : "¡Estás dentro! Nos vemos en la pista"); load(); }).catch(x => setMsg((x as Error).message));
  return (
    <div className="space-y-3">
      <div><h2 className="text-lg font-bold text-white">Partidas abiertas</h2><p className="text-sm text-slate-400">Apúntate a una pista ya reservada y paga solo tu parte.</p></div>
      {msg && <p role="status" className="rounded-lg bg-lime-400/10 text-lime-200 border border-lime-400/30 px-3 py-2 text-sm">{msg}</p>}
      {list === null ? <p className="text-sm text-slate-400">Cargando…</p> : list.length === 0 &&
        <Empty>Aún no hay partidas abiertas. Reserva una pista y marca «Abrir partida» al confirmar para que otros jugadores se apunten.</Empty>}
      <div className="grid gap-3 md:grid-cols-2">
        {list?.map(m => (
          <article key={m.id} className={card + " space-y-3"}>
            <div className="flex items-start justify-between gap-2">
              <div><div className="font-bold capitalize text-white">{when(m.start)}</div><div className="text-sm text-slate-400">{m.court} · hasta las {m.end.slice(11, 16)}</div></div>
              <span className="rounded-full border border-lime-400/40 bg-lime-400/10 px-3 py-1 text-xs font-semibold text-lime-300">{LEVEL[m.level]}</span>
            </div>
            <div className="flex items-center gap-2" aria-label={`${m.players.length} de ${m.max_players} jugadores`}>
              {Array.from({ length: m.max_players }, (_, i) => { const p = m.players[i]; return p
                ? <span key={i} title={p.name} className="grid h-10 w-10 place-items-center rounded-full bg-lime-300 text-sm font-bold text-ink">{p.name[0]}</span>
                : <span key={i} className="grid h-10 w-10 place-items-center rounded-full border-2 border-dashed border-white/20 text-slate-300">+</span>; })}
              <span className="ml-1 text-sm text-slate-300">{m.spots_left === 0 ? "Completa" : m.spots_left === 1 ? "Falta 1 jugador" : `Faltan ${m.spots_left}`}</span>
            </div>
            {m.notes && <p className="text-sm italic text-slate-300">«{m.notes}»</p>}
            <div className="flex items-center justify-between">
              <span className="text-sm font-semibold">{eur(m.per_player_cents)} <span className="font-normal text-slate-400">por jugador</span></span>
              {m.mine ? <span className="text-sm font-semibold text-emerald-400">Organizas tú</span>
                : m.joined ? <button className="text-sm text-red-400 underline" onClick={() => act(m, true)}>Salir de la partida</button>
                : <button className={btn} disabled={m.spots_left === 0} onClick={() => act(m, false)}>{m.spots_left === 0 ? "Completa" : "Apuntarme"}</button>}
            </div>
          </article>))}
      </div>
    </div>
  );
}

/* ---------- Lista de espera ---------- */
type Wait = { id: number; court_id: number; court: string; start: string; minutes: number; available: boolean };

export function WaitlistPanel({ method, version, onBooked }: { method: string; version: number; onBooked: () => void }) {
  const [list, setList] = useState<Wait[]>([]); const [msg, setMsg] = useState("");
  const load = () => api<Wait[]>("/waitlist").then(setList).catch(() => {});
  useEffect(() => { load(); const t = setInterval(load, 30000); return () => clearInterval(t); }, [version]);
  if (list.length === 0 && !msg) return null;
  const book = (w: Wait) => api("/bookings", "POST", { court_id: w.court_id, start: w.start, minutes: w.minutes, pay_method: method })
    .then(() => api("/waitlist/" + w.id, "DELETE")).then(() => { setMsg("✅ Reserva confirmada"); load(); onBooked(); }).catch(x => setMsg("⚠️ " + (x as Error).message));
  return (
    <section className={card + " space-y-2"}>
      <h3 className="font-bold text-white">Lista de espera</h3>
      {msg && <p role="status" className="rounded-lg bg-lime-400/10 text-lime-200 border border-lime-400/30 px-3 py-2 text-sm">{msg}</p>}
      {list.map(w => (
        <div key={w.id} className={"rounded-xl border p-3 text-sm " + (w.available ? "border-lime-500 bg-lime-400/10" : "")}>
          <div className="font-semibold capitalize">{w.court} · {when(w.start)} · {w.minutes} min</div>
          {w.available ? <div className="mt-1 flex items-center justify-between gap-2"><span className="font-semibold text-emerald-400">¡Se ha liberado!</span>
              <span className="space-x-3"><button className={btn + " !px-3 !py-1"} onClick={() => book(w)}>Reservar ya</button>
                <button className="underline" onClick={() => api("/waitlist/" + w.id, "DELETE").then(load)}>Descartar</button></span></div>
            : <div className="mt-1 flex items-center justify-between text-slate-400"><span>Te avisamos aquí en cuanto quede libre.</span>
                <button className="text-red-400 underline" onClick={() => api("/waitlist/" + w.id, "DELETE").then(load)}>Salir</button></div>}
        </div>))}
    </section>
  );
}

/* ---------- Privacidad y cuenta (RGPD) ---------- */
export function PrivacyText() {
  return (
    <div className="space-y-2 text-sm leading-relaxed text-slate-300">
      <p>Usamos tu nombre, correo y reservas únicamente para gestionar tus reservas y pagos en tu club. El responsable del tratamiento es tu club; PADELBOOK PRO, de Panino Labs, actúa como proveedor del software.</p>
      <p>Puedes pedir una copia de tus datos o eliminar tu cuenta cuando quieras desde «Mi cuenta». Al eliminarla se cancelan tus reservas futuras y se anonimizan tus datos personales; el historial económico se conserva sin identificarte.</p>
      <p className="text-xs text-slate-400">Texto orientativo: cada club debe adaptarlo y completarlo con sus datos de contacto.</p>
    </div>
  );
}

export function Account({ me, onLogout }: { me: Me; onLogout: () => void }) {
  const [bonos, setBonos] = useState<Bono[]>([]); const [ask, setAsk] = useState(false); const [pw, setPw] = useState(""); const [err, setErr] = useState("");
  useEffect(() => { api<Bono[]>("/bonos").then(setBonos).catch(() => {}); }, []);
  async function download() {
    const d = await api("/me/export");
    const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([JSON.stringify(d, null, 2)], { type: "application/json" }));
    a.download = "mis-datos-padelbook.json"; a.click(); URL.revokeObjectURL(a.href);
  }
  async function remove(e: FormEvent) {
    e.preventDefault(); setErr("");
    try { await api("/me/delete", "POST", { password: pw }); onLogout(); } catch (x) { setErr((x as Error).message); }
  }
  return (
    <div className="grid gap-4 md:grid-cols-2">
      <section className={card + " space-y-2"}>
        <h2 className="font-bold text-white">Mis bonos</h2>
        {bonos.length === 0 && <Empty>No tienes bonos activos. Pídelos en recepción.</Empty>}
        {bonos.map(b => <div key={b.id} className="flex justify-between border-t pt-2 text-sm"><span>{b.kind === "hours" ? `${b.balance / 60} h` : `${b.balance} reservas`}</span>
          <span className="text-slate-400">caduca {b.expires.slice(0, 10)}</span></div>)}
      </section>
      <section className={card + " space-y-3"}>
        <h2 className="font-bold text-white">Mis datos y privacidad</h2>
        <p className="text-sm text-slate-300">{me.name}{me.club ? " · " + me.club.name : ""}</p>
        <details className="rounded-lg border p-3"><summary className="cursor-pointer text-sm font-semibold">Aviso de privacidad</summary><div className="mt-2"><PrivacyText /></div></details>
        <button className={btn} onClick={() => download().catch(x => setErr((x as Error).message))}>Descargar mis datos</button>
        {me.role === "player" && (!ask
          ? <button className="block text-sm text-red-400 underline" onClick={() => setAsk(true)}>Eliminar mi cuenta</button>
          : <form onSubmit={remove} className="space-y-2 rounded-lg bg-red-500/10 p-3">
              <p className="text-sm text-red-300">Se cancelarán tus reservas futuras y no podrás volver a entrar con esta cuenta. Confirma con tu contraseña.</p>
              <input className={input} type="password" autoComplete="current-password" value={pw} onChange={e => setPw(e.target.value)} required />
              <div className="flex gap-3"><button className="rounded-lg bg-red-600 px-4 py-2 font-semibold text-white">Eliminar definitivamente</button>
                <button type="button" className="text-sm underline" onClick={() => { setAsk(false); setPw(""); }}>Cancelar</button></div>
            </form>)}
        {err && <p role="alert" className="text-sm text-red-400">{err}</p>}
      </section>
    </div>
  );
}

/* ---------- Zona del jugador ---------- */
export function PlayerArea({ me, courts, methods, onLogout }: { me: Me; courts: Court[]; methods: string[]; onLogout: () => void }) {
  const [tab, setTab] = useState("reservar"); const [k, setK] = useState(0);
  const hours: [number, number] = [me.club?.open_hour ?? 9, me.club?.close_hour ?? 23];
  const tabs: [string, string][] = [["reservar", "Reservar"], ["partidas", "Partidas abiertas"], ["cuenta", "Mi cuenta"]];
  return (
    <div className="space-y-4 md:col-span-2">
      <nav className="flex gap-2 overflow-x-auto" aria-label="Secciones">{tabs.map(([key, l]) => <button key={key} className={chip(tab === key)} onClick={() => setTab(key)}>{l}</button>)}</nav>
      {tab === "reservar" && <div className="grid gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2"><Reserve courts={courts} methods={methods} hours={hours} onBooked={() => setK(k + 1)} /></div>
        <div className="space-y-4"><div><h2 className="mb-2 font-bold text-white">Mis reservas</h2><Bookings key={k} courts={courts} /></div>
          <WaitlistPanel method={methods[0] ?? "onsite"} version={k} onBooked={() => setK(k + 1)} /></div></div>}
      {tab === "partidas" && <Matches />}
      {tab === "cuenta" && <Account me={me} onLogout={onLogout} />}
    </div>
  );
}

/* ---------- Calendario del club ---------- */
type Cal = { open_hour: number; close_hour: number; courts: { id: number; name: string; status: string }[];
  bookings: { id: number; court_id: number; start: string; end: string; user: string; price_cents: number; paid: boolean; pay_method: string; open_match: boolean }[] };
const HOUR_PX = 56; const mins = (s: string) => +s.slice(11, 13) * 60 + +s.slice(14, 16);

export function Calendar() {
  const [date, setDate] = useState(iso(new Date())); const [cal, setCal] = useState<Cal | null>(null); const [sel, setSel] = useState<number | null>(null); const [err, setErr] = useState("");
  const load = () => api<Cal>("/club/calendar?date=" + date).then(setCal).catch(x => setErr((x as Error).message));
  useEffect(() => { setSel(null); load(); }, [date]);
  const move = (n: number) => { const d = new Date(date + "T12:00:00"); d.setDate(d.getDate() + n); setDate(iso(d)); };
  if (!cal) return <p className="text-sm text-slate-400">{err || "Cargando calendario…"}</p>;
  const hrs = Array.from({ length: cal.close_hour - cal.open_hour }, (_, i) => cal.open_hour + i); const b = cal.bookings.find(x => x.id === sel);
  return (
    <div className={card + " space-y-3"}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-bold text-white">Calendario</h2>
        <div className="flex items-center gap-2"><button className={chip(false)} onClick={() => move(-1)} aria-label="Día anterior">‹</button>
          <input type="date" className="field !w-auto !py-1.5 text-sm" value={date} onChange={e => e.target.value && setDate(e.target.value)} />
          <button className={chip(false)} onClick={() => move(1)} aria-label="Día siguiente">›</button><button className={chip(false)} onClick={() => setDate(iso(new Date()))}>Hoy</button></div>
      </div>
      <div className="overflow-x-auto"><div className="flex min-w-[520px]">
        <div className="w-12 shrink-0 pt-8">{hrs.map(h => <div key={h} style={{ height: HOUR_PX }} className="pr-2 text-right text-xs text-slate-400">{String(h).padStart(2, "0")}:00</div>)}</div>
        {cal.courts.map(c => (
          <div key={c.id} className="min-w-[110px] flex-1 border-l">
            <div className="h-8 truncate px-2 text-center text-sm font-semibold">{c.name}{c.status !== "available" && <span className="ml-1 text-xs font-normal text-red-400">({c.status === "maintenance" ? "mant." : "cerrada"})</span>}</div>
            <div className={"relative " + (c.status !== "available" ? "bg-white/10" : "")} style={{ height: hrs.length * HOUR_PX, backgroundImage: `linear-gradient(#e2e8f0 1px, transparent 1px)`, backgroundSize: `100% ${HOUR_PX}px` }}>
              {cal.bookings.filter(x => x.court_id === c.id).map(x => (
                <button key={x.id} onClick={() => setSel(x.id)} title={x.user}
                  style={{ top: (mins(x.start) - cal.open_hour * 60) / 60 * HOUR_PX + 1, height: (mins(x.end) - mins(x.start)) / 60 * HOUR_PX - 2 }}
                  className={"absolute inset-x-1 overflow-hidden rounded-lg px-2 py-1 text-left text-xs leading-tight text-ink " + (x.paid ? "bg-lime-300" : "bg-amber-300") + (x.open_match ? " ring-2 ring-cyan-400" : "") + (sel === x.id ? " outline outline-2 outline-offset-1 outline-white" : "")}>
                  <b className="block truncate">{x.user}</b>{x.start.slice(11, 16)}–{x.end.slice(11, 16)}</button>))}
            </div></div>))}
      </div></div>
      <p className="text-xs text-slate-400"><span className="mr-1 inline-block h-2.5 w-2.5 rounded bg-lime-300" />Pagada <span className="ml-3 mr-1 inline-block h-2.5 w-2.5 rounded bg-amber-300" />Pendiente de cobro <span className="ml-3 mr-1 inline-block h-2.5 w-2.5 rounded ring-2 ring-cyan-400" />Partida abierta</p>
      {b && <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-navy p-4 text-white">
        <div><div className="font-bold">{b.user} · {b.start.slice(11, 16)}–{b.end.slice(11, 16)}</div><div className="text-sm text-lime-300">{eur(b.price_cents)} · {b.paid ? "Pagada" : "Pendiente de cobro"}{b.open_match ? " · Partida abierta" : ""}</div></div>
        <div className="flex gap-2">{!b.paid && <button className={btn} onClick={() => api(`/bookings/${b.id}/paid`, "PATCH").then(load)}>Cobrar</button>}
          <button className="rounded-lg border border-white/40 px-4 py-2 font-semibold" onClick={() => api(`/bookings/${b.id}`, "DELETE").then(() => { setSel(null); load(); })}>Cancelar reserva</button></div></div>}
    </div>
  );
}

/* ---------- Equipo ---------- */
export function Team() {
  const [list, setList] = useState<{ id: number; name: string; email: string; active: boolean }[]>([]);
  const [f, setF] = useState({ name: "", email: "", password: "" }); const [msg, setMsg] = useState("");
  const load = () => api("/staff").then(setList);
  useEffect(() => { load(); }, []);
  return (
    <div className={card + " space-y-3"}>
      <div><h2 className="font-bold text-white">Equipo de recepción</h2><p className="text-sm text-slate-400">Pueden ver reservas y calendario, cobrar y vender bonos. No gestionan pistas ni tarifas.</p></div>
      {msg && <p role="status" className="rounded-lg bg-lime-400/10 text-lime-200 border border-lime-400/30 px-3 py-2 text-sm">{msg}</p>}
      {list.length === 0 && <Empty>Todavía no hay personal de recepción.</Empty>}
      {list.map(x => <div key={x.id} className="flex items-center justify-between border-t pt-2 text-sm"><span>{x.name} <span className="text-slate-400">· {x.email}</span></span>
        {x.active ? <button className="text-red-400 underline" onClick={() => api("/staff/" + x.id, "DELETE").then(load)}>Desactivar</button> : <span className="text-slate-400">Desactivado</span>}</div>)}
      <form className="flex flex-wrap gap-2" onSubmit={e => { e.preventDefault(); api("/staff", "POST", f).then(() => { setMsg("Recepcionista creado"); setF({ name: "", email: "", password: "" }); load(); }).catch(x => setMsg((x as Error).message)); }}>
        <input className={input + " !w-40"} placeholder="Nombre" value={f.name} onChange={e => setF({ ...f, name: e.target.value })} required />
        <input className={input + " !w-56"} type="email" placeholder="Correo" value={f.email} onChange={e => setF({ ...f, email: e.target.value })} required />
        <input className={input + " !w-44"} type="password" minLength={8} placeholder="Contraseña (mín. 8)" value={f.password} onChange={e => setF({ ...f, password: e.target.value })} required />
        <button className={btn}>Añadir</button>
      </form>
    </div>
  );
}

/* ---------- Auditoría ---------- */
export function Audit() {
  const [rows, setRows] = useState<{ id: number; ts: string; user: string; action: string; status: number }[]>([]);
  useEffect(() => { api("/club/audit?limit=200").then(setRows).catch(() => {}); }, []);
  return (
    <div className={card + " overflow-x-auto"}>
      <h2 className="mb-1 font-bold text-white">Registro de actividad</h2><p className="mb-3 text-sm text-slate-400">Quién hizo qué y cuándo. Solo se guardan acciones que modifican datos, nunca contraseñas.</p>
      <table className="w-full text-left text-sm"><thead className="text-slate-400"><tr><th className="pb-2">Fecha</th><th>Usuario</th><th>Acción</th><th>Resultado</th></tr></thead><tbody>
        {rows.map(r => <tr key={r.id} className="border-t"><td className="whitespace-nowrap py-1.5">{new Date(r.ts + "Z").toLocaleString("es-ES", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" })}</td>
          <td>{r.user}</td><td>{r.action}</td><td className={r.status < 400 ? "text-emerald-400" : "text-red-400"}>{r.status < 400 ? "Correcto" : "Rechazado"}</td></tr>)}
        {rows.length === 0 && <tr><td colSpan={4} className="py-3 text-slate-400">Aún no hay actividad registrada.</td></tr>}
      </tbody></table>
    </div>
  );
}

/* ---------- Portal público /club/slug ---------- */
type Pub = { name: string; slug: string; logo: string | null; open_hour: number; close_hour: number;
  courts: { id: number; name: string; covered: boolean; photo: string | null; price_cents_hour: number }[];
  rules: { name: string; start_hour: number; end_hour: number; day_type: string; price_cents_hour: number }[] };
const DAY: Record<string, string> = { all: "Todos los días", weekday: "Lunes a viernes", weekend: "Fin de semana" };

export function PublicClub({ slug }: { slug: string }) {
  const [c, setC] = useState<Pub | null>(null); const [missing, setMissing] = useState(false);
  useEffect(() => { api<Pub>("/public/clubs/" + encodeURIComponent(slug)).then(x => { setC(x); document.title = x.name + " · Reserva de pistas"; }).catch(() => setMissing(true)); }, [slug]);
  if (missing) return <div className="grid min-h-screen place-items-center p-6 text-center"><div><h1 className="text-2xl font-extrabold text-white">No encontramos este club</h1>
    <p className="mt-2 text-slate-300">Revisa el enlace o entra en la plataforma.</p><a href="/" className={btn + " mt-4 inline-block"}>Ir a PADELBOOK PRO</a></div></div>;
  if (!c) return null;
  const from = Math.min(...c.courts.map(x => x.price_cents_hour), ...c.rules.map(r => r.price_cents_hour));
  return (
    <div className="min-h-screen">
      <header className="scan border-b border-white/10 bg-gradient-to-br from-navy via-ink to-ink px-6 py-14 text-white"><div className="mx-auto flex max-w-5xl flex-wrap items-center gap-6">
        {c.logo && <img src={img(c.logo)!} alt={"Logo de " + c.name} className="h-20 w-20 rounded-2xl bg-white object-contain p-1" />}
        <div className="flex-1"><h1 className="text-3xl font-bold italic md:text-5xl neon-text">{c.name}</h1>
          <p className="mt-2 text-slate-300">{c.courts.length} {c.courts.length === 1 ? "pista" : "pistas"} · abierto de {c.open_hour}:00 a {c.close_hour}:00{Number.isFinite(from) && ` · desde ${eur(from)}/h`}</p></div>
        <div className="flex flex-wrap gap-3"><a className={btn} href={"/?registro=" + c.slug}>Crear cuenta y reservar</a>
          <a className="rounded-full border border-white/30 px-5 py-2 text-sm font-semibold hover:border-lime-400 hover:text-lime-300" href="/">Ya tengo cuenta</a></div>
      </div></header>
      <main className="mx-auto max-w-5xl space-y-8 p-6">
        <section><h2 className="mb-3 text-xl font-bold text-white">Nuestras pistas</h2>
          {c.courts.length === 0 ? <Empty>El club está preparando sus pistas. Vuelve pronto.</Empty> :
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{c.courts.map(x => <article key={x.id} className="glass overflow-hidden rounded-2xl">
              <CourtPic src={img(x.photo)} name={x.name} className="h-36 w-full" /><div className="p-4"><div className="font-bold text-white">{x.name}</div>
                <div className="text-sm text-slate-400">{x.covered ? "Cubierta" : "Exterior"} · {eur(x.price_cents_hour)}/h</div></div></article>)}</div>}</section>
        {c.rules.length > 0 && <section><h2 className="mb-3 text-xl font-bold text-white">Tarifas por franja</h2>
          <div className={card + " divide-y"}>{c.rules.map((r, i) => <div key={i} className="flex justify-between py-2 text-sm"><span>{r.name} <span className="text-slate-400">· {DAY[r.day_type]} · {r.start_hour}:00–{r.end_hour}:00</span></span><b>{eur(r.price_cents_hour)}/h</b></div>)}</div></section>}
        <section className={card + " flex flex-wrap items-center justify-between gap-4"}><div className="flex items-center gap-3"><PaninoMark size={36} />
          <p className="max-w-md text-slate-300">Reserva en menos de un minuto, apúntate a partidas abiertas y paga con tarjeta, bono o en el club.</p></div>
          <a className={btn} href={"/?registro=" + c.slug}>Reservar mi pista</a></section>
      </main>
      <PaninoFooter />
    </div>
  );
}

/* ---------- TPV de recepción: cobro y venta rápida en mostrador ---------- */
type Avail = { court_id: number; name: string; slots: string[]; prices: Record<string, number> };

export function Tpv() {
  const today = iso(new Date());
  const [cal, setCal] = useState<Cal | null>(null); const [av, setAv] = useState<Avail[]>([]); const [minutes, setMinutes] = useState(90);
  const [sel, setSel] = useState<{ court: number; h: string } | null>(null); const [payNow, setPayNow] = useState(true);
  const [msg, setMsg] = useState(""); const [busy, setBusy] = useState(false);
  const [b, setB] = useState({ user_email: "", kind: "hours", amount: 10, valid_days: 90 });
  const load = () => {
    api<Cal>("/club/calendar?date=" + today).then(setCal).catch(x => setMsg("⚠️ " + (x as Error).message));
    api<Avail[]>(`/availability?date=${today}&minutes=${minutes}`).then(setAv).catch(() => setAv([]));
  };
  useEffect(() => { setSel(null); load(); const t = setInterval(load, 30000); return () => clearInterval(t); }, [minutes]);
  const run = async (f: () => Promise<unknown>, ok: string) => {
    setBusy(true);
    try { await f(); setMsg("✅ " + ok); setSel(null); load(); } catch (x) { setMsg("⚠️ " + (x as Error).message); }
    setBusy(false);
  };
  const list = [...(cal?.bookings ?? [])].sort((a, c) => a.start.localeCompare(c.start));
  const sum = (a: typeof list) => a.reduce((s, x) => s + x.price_cents, 0);
  const pending = list.filter(x => !x.paid), paid = list.filter(x => x.paid);
  const court = (id: number) => cal?.courts.find(c => c.id === id)?.name ?? "";
  const nowHM = new Date().toTimeString().slice(0, 5);
  const chosen = sel ? av.find(a => a.court_id === sel.court) : undefined;
  const kpis: [string, string, string][] = [["Por cobrar", eur(sum(pending)), "text-amber-300"], ["Cobrado hoy", eur(sum(paid)), "text-lime-300"], ["Reservas hoy", String(list.length), "text-cyan-300"]];
  return (
    <div className="space-y-4 md:col-span-2">
      <div className="grid grid-cols-3 gap-3">{kpis.map(([l, v, c]) => <div key={l} className={card + " !p-4 text-center"}><div className="text-xs uppercase tracking-widest text-slate-400">{l}</div><div className={"font-display text-3xl font-bold " + c}>{v}</div></div>)}</div>
      {msg && <p role="status" className="rounded-lg border border-lime-400/30 bg-lime-400/10 px-3 py-2 text-sm">{msg}</p>}
      <div className="grid gap-4 lg:grid-cols-5">
        <section className={card + " space-y-2 lg:col-span-3"}>
          <h2 className="font-bold">Caja de hoy</h2>
          {list.length === 0 && <Empty>No hay reservas hoy.</Empty>}
          {list.map(x => (
            <div key={x.id} className={"flex flex-wrap items-center justify-between gap-3 rounded-xl border p-3 " + (x.paid ? "border-lime-400/30 bg-lime-400/5" : "border-amber-300/40 bg-amber-300/5")}>
              <div><div className="font-display text-lg font-bold">{x.start.slice(11, 16)}–{x.end.slice(11, 16)} <span className="text-sm font-normal text-slate-400">· {court(x.court_id)}</span></div>
                <div className="text-sm text-slate-300">{x.user}{x.open_match ? " · partida abierta" : ""}</div></div>
              <div className="flex items-center gap-3"><span className="font-display text-xl font-bold">{eur(x.price_cents)}</span>
                {x.paid ? <span className="rounded-full bg-lime-400/20 px-3 py-1 text-xs font-bold uppercase text-lime-300">Pagada</span>
                  : <button disabled={busy} className={btn + " !px-7 !py-3 text-base"} onClick={() => run(() => api(`/bookings/${x.id}/paid`, "PATCH"), "Cobro registrado")}>Cobrar</button>}
                <button className="text-xs text-red-400 underline" onClick={() => confirm("¿Cancelar esta reserva?") && run(() => api(`/bookings/${x.id}`, "DELETE"), "Reserva cancelada")}>Cancelar</button></div>
            </div>))}
        </section>
        <div className="space-y-4 lg:col-span-2">
          <section className={card + " space-y-3"}>
            <h2 className="font-bold">Reserva rápida · hoy</h2>
            <div className="flex gap-2">{[60, 90, 120].map(m => <button key={m} className={chip(m === minutes)} onClick={() => setMinutes(m)}>{m} min</button>)}</div>
            <div className="max-h-56 space-y-2 overflow-y-auto pr-1">{av.map(a => (
              <div key={a.court_id}><div className="mb-1 text-xs uppercase tracking-wider text-slate-400">{a.name}</div>
                <div className="flex flex-wrap gap-1.5">{a.slots.filter(h => h >= nowHM).map(h => <button key={h} onClick={() => setSel({ court: a.court_id, h })}
                  className={"rounded-lg border px-2.5 py-1 text-sm font-semibold " + (sel?.court === a.court_id && sel.h === h ? "border-lime-400 bg-lime-400 text-ink" : "hover:border-lime-400/70")}>{h}</button>)}
                  {a.slots.filter(h => h >= nowHM).length === 0 && <span className="text-sm text-slate-500">Sin huecos</span>}</div></div>))}</div>
            {sel && chosen && <div className="space-y-2 rounded-xl border border-lime-400/40 bg-lime-400/5 p-3">
              <div className="font-bold">{chosen.name} · {sel.h} · {minutes} min · <span className="text-lime-300">{eur(chosen.prices[sel.h])}</span></div>
              <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={payNow} onChange={e => setPayNow(e.target.checked)} />Cobrar ahora</label>
              <button disabled={busy} className={btn + " w-full"} onClick={() => run(async () => {
                const r = await api("/bookings", "POST", { court_id: sel.court, start: `${today}T${sel.h}:00`, minutes, pay_method: "onsite" });
                if (payNow) await api(`/bookings/${r.id}/paid`, "PATCH");
              }, "Reserva de mostrador creada" + (payNow ? " y cobrada" : ""))}>Confirmar</button></div>}
          </section>
          <section className={card + " space-y-3"}>
            <h2 className="font-bold">Vender bono</h2>
            <form className="grid grid-cols-2 gap-2" onSubmit={e => { e.preventDefault(); run(() => api("/bonos", "POST", b), "Bono vendido"); }}>
              <input className={input + " col-span-2"} type="email" placeholder="Email del jugador" value={b.user_email} onChange={e => setB({ ...b, user_email: e.target.value })} required />
              <select className={input} value={b.kind} onChange={e => setB({ ...b, kind: e.target.value })}><option value="hours">Horas</option><option value="reservations">Reservas</option></select>
              <input className={input} type="number" min={1} value={b.amount} onChange={e => setB({ ...b, amount: +e.target.value })} aria-label="Cantidad" />
              <button disabled={busy} className={btn + " col-span-2"}>Vender bono</button>
            </form>
          </section>
        </div>
      </div>
    </div>
  );
}
