"""PADELBOOK PRO - núcleo MVP: multiclub, roles, pistas, disponibilidad y reservas."""
import os, hashlib, hmac, secrets, datetime as dt
import jwt
from fastapi import FastAPI, Depends, HTTPException, Header
from fastapi.security import HTTPBearer
from pydantic import BaseModel
from sqlalchemy import create_engine, String, Integer, Boolean, DateTime, ForeignKey, select, text, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker, Session

DB_URL = os.getenv("DATABASE_URL", "sqlite:///./padelbook.db")
SECRET = os.getenv("JWT_SECRET", "cambia-esto-en-produccion")
engine = create_engine(DB_URL)
SessionLocal = sessionmaker(engine, expire_on_commit=False)
DURATIONS = (60, 90, 120)
PLANS = {"basic": 4, "professional": 12, "enterprise": 100}  # límite de pistas

class Base(DeclarativeBase): pass

class Club(Base):
    __tablename__ = "clubs"
    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    plan: Mapped[str] = mapped_column(String(20), default="basic")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    open_hour: Mapped[int] = mapped_column(Integer, default=9)
    close_hour: Mapped[int] = mapped_column(Integer, default=23)
    payment_methods: Mapped[str] = mapped_column(String(100), default="onsite,bono,stripe")
    logo: Mapped[str | None] = mapped_column(String(200), nullable=True)

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    club_id: Mapped[int | None] = mapped_column(ForeignKey("clubs.id"), nullable=True)
    email: Mapped[str] = mapped_column(String(200), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    pw_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(20))
    active: Mapped[bool] = mapped_column(Boolean, default=True)

class Court(Base):
    __tablename__ = "courts"
    id: Mapped[int] = mapped_column(primary_key=True)
    club_id: Mapped[int] = mapped_column(ForeignKey("clubs.id"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    covered: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(20), default="available")
    price_cents_hour: Mapped[int] = mapped_column(Integer, default=1600)
    photo: Mapped[str | None] = mapped_column(String(200), nullable=True)

class Booking(Base):
    __tablename__ = "bookings"
    id: Mapped[int] = mapped_column(primary_key=True)
    club_id: Mapped[int] = mapped_column(ForeignKey("clubs.id"), index=True)
    court_id: Mapped[int] = mapped_column(ForeignKey("courts.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    start_at: Mapped[dt.datetime] = mapped_column(DateTime)
    end_at: Mapped[dt.datetime] = mapped_column(DateTime)
    price_cents: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="confirmed")
    pay_method: Mapped[str] = mapped_column(String(20), default="onsite")
    paid: Mapped[bool] = mapped_column(Boolean, default=False)
    bono_id: Mapped[int | None] = mapped_column(Integer, nullable=True)

class PriceRule(Base):
    __tablename__ = "price_rules"
    id: Mapped[int] = mapped_column(primary_key=True)
    club_id: Mapped[int] = mapped_column(ForeignKey("clubs.id"), index=True)
    court_id: Mapped[int | None] = mapped_column(ForeignKey("courts.id"), nullable=True)
    name: Mapped[str] = mapped_column(String(80))
    start_hour: Mapped[int] = mapped_column(Integer)
    end_hour: Mapped[int] = mapped_column(Integer)
    day_type: Mapped[str] = mapped_column(String(10), default="all")
    price_cents_hour: Mapped[int] = mapped_column(Integer)

class Bono(Base):
    __tablename__ = "bonos"
    id: Mapped[int] = mapped_column(primary_key=True)
    club_id: Mapped[int] = mapped_column(ForeignKey("clubs.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # hours (saldo en minutos) | reservations
    balance: Mapped[int] = mapped_column(Integer)
    expires_at: Mapped[dt.datetime] = mapped_column(DateTime)

PAY_METHODS = ("onsite", "bono", "stripe")

def ensure_columns():  # migración ligera hasta añadir Alembic
    from sqlalchemy import inspect
    insp = inspect(engine)
    want = {"bookings": {"pay_method": "VARCHAR(20) DEFAULT 'onsite'", "paid": "BOOLEAN DEFAULT FALSE", "bono_id": "INTEGER"},
            "clubs": {"payment_methods": "VARCHAR(100) DEFAULT 'onsite,bono,stripe'", "logo": "VARCHAR(200)"},
            "courts": {"photo": "VARCHAR(200)"}}
    with engine.begin() as c:
        for t, cols in want.items():
            have = {x["name"] for x in insp.get_columns(t)}
            for n, ddl in cols.items():
                if n not in have: c.execute(text(f"ALTER TABLE {t} ADD COLUMN {n} {ddl}"))

def init_db():
    Base.metadata.create_all(engine)
    ensure_columns()
    if engine.dialect.name == "postgresql":  # barrera real anti-solapamiento
        with engine.begin() as c:
            c.execute(text("CREATE EXTENSION IF NOT EXISTS btree_gist"))
            c.execute(text("""DO $$ BEGIN
              ALTER TABLE bookings ADD CONSTRAINT no_overlap EXCLUDE USING gist
              (court_id WITH =, tsrange(start_at, end_at) WITH &&) WHERE (status = 'confirmed');
              EXCEPTION WHEN duplicate_object THEN NULL; END $$;"""))

def hash_pw(p: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    return salt + "$" + hashlib.pbkdf2_hmac("sha256", p.encode(), salt.encode(), 200_000).hex()

def check_pw(p: str, stored: str) -> bool:
    return hmac.compare_digest(hash_pw(p, stored.split("$")[0]), stored)

def get_db():
    with SessionLocal() as db:
        yield db

def current(creds=Depends(HTTPBearer()), db: Session = Depends(get_db), x_club_id: int | None = Header(None)) -> User:
    try:
        uid = int(jwt.decode(creds.credentials, SECRET, algorithms=["HS256"])["sub"])
    except Exception:
        raise HTTPException(401, "Token inválido")
    u = db.get(User, uid)
    if not u or not u.active:
        raise HTTPException(401, "Usuario no válido")
    if u.role == "superadmin" and x_club_id:  # el superadmin gestiona cualquier club (copia fuera de sesión: nada se persiste)
        club = db.get(Club, x_club_id)
        if not club: raise HTTPException(404, "Club no encontrado")
        db.expunge(u); u.role, u.club_id = "club_admin", club.id
    elif u.club_id and not db.get(Club, u.club_id).active:
        raise HTTPException(403, "Club desactivado")
    return u

def require(*roles):
    def dep(u: User = Depends(current)) -> User:
        if u.role not in roles:
            raise HTTPException(403, "Permiso denegado")
        return u
    return dep

VERSION = "1.0.0"
BRAND = "Panino Labs"
app = FastAPI(title="PADELBOOK PRO", version=VERSION,
              description="Plataforma de gestión y reservas de clubes de pádel.\n\n**Desarrollado por Panino Labs.**",
              contact={"name": BRAND})
init_db()

class Login(BaseModel): email: str; password: str
class Register(BaseModel): email: str; password: str; name: str; club_slug: str
class NewClub(BaseModel):
    slug: str; name: str; plan: str = "basic"; admin_email: str; admin_password: str
class NewCourt(BaseModel): name: str; covered: bool = False; price_cents_hour: int = 1600
class NewBooking(BaseModel): court_id: int; start: dt.datetime; minutes: int = 90; pay_method: str = "onsite"

FAILS: dict[str, list[float]] = {}

@app.post("/auth/login")
def login(b: Login, db: Session = Depends(get_db)):
    k, now = b.email.lower(), time.time()
    recent = [t for t in FAILS.get(k, []) if now - t < 300]
    if len(recent) >= 5: raise HTTPException(429, "Demasiados intentos. Espera 5 minutos.")
    u = db.scalar(select(User).where(User.email == k))
    if not u or not u.active or not check_pw(b.password, u.pw_hash):
        FAILS[k] = recent + [now]; raise HTTPException(401, "Email o contraseña incorrectos")
    FAILS.pop(k, None)
    tok = jwt.encode({"sub": str(u.id), "exp": dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=8)}, SECRET, "HS256")
    return {"access_token": tok, "role": u.role}

@app.post("/auth/register", status_code=201)
def register(b: Register, db: Session = Depends(get_db)):
    club = db.scalar(select(Club).where(Club.slug == b.club_slug, Club.active == True))  # noqa: E712
    if not club: raise HTTPException(404, "Club no encontrado")
    if len(b.password) < 8: raise HTTPException(422, "Contraseña mínima de 8 caracteres")
    db.add(User(club_id=club.id, email=b.email.lower(), name=b.name, pw_hash=hash_pw(b.password), role="player"))
    try: db.commit()
    except IntegrityError: raise HTTPException(409, "Email ya registrado")
    return {"ok": True}

@app.post("/clubs", status_code=201)
def create_club(b: NewClub, _=Depends(require("superadmin")), db: Session = Depends(get_db)):
    if b.plan not in PLANS: raise HTTPException(422, "Plan no válido")
    club = Club(slug=b.slug, name=b.name, plan=b.plan); db.add(club)
    try:
        db.flush()
        db.add(User(club_id=club.id, email=b.admin_email.lower(), name="Admin", pw_hash=hash_pw(b.admin_password), role="club_admin"))
        db.commit()
    except IntegrityError:
        db.rollback(); raise HTTPException(409, "Slug o email ya existen")
    return {"id": club.id, "slug": club.slug}

@app.post("/courts", status_code=201)
def create_court(b: NewCourt, u=Depends(require("club_admin")), db: Session = Depends(get_db)):
    n = len(db.scalars(select(Court).where(Court.club_id == u.club_id)).all())
    club = db.get(Club, u.club_id)
    if n >= PLANS[club.plan]: raise HTTPException(402, "Límite de pistas del plan alcanzado")
    c = Court(club_id=u.club_id, name=b.name, covered=b.covered, price_cents_hour=b.price_cents_hour)
    db.add(c); db.commit()
    return {"id": c.id}

@app.patch("/courts/{cid}/status")
def court_status(cid: int, status: str, u=Depends(require("club_admin")), db: Session = Depends(get_db)):
    c = db.scalar(select(Court).where(Court.id == cid, Court.club_id == u.club_id))
    if not c or status not in ("available", "maintenance", "closed"): raise HTTPException(404, "No encontrada")
    c.status = status; db.commit(); return {"ok": True}

def overlaps(db, court_id, s, e) -> bool:
    return db.scalar(select(Booking.id).where(Booking.court_id == court_id, Booking.status == "confirmed",
                                              Booking.start_at < e, Booking.end_at > s)) is not None

@app.get("/availability")
def availability(date: dt.date, minutes: int = 90, u=Depends(current), db: Session = Depends(get_db)):
    club = db.get(Club, u.club_id)
    out = []
    for c in db.scalars(select(Court).where(Court.club_id == u.club_id, Court.status == "available")):
        slots, prices, t = [], {}, dt.datetime.combine(date, dt.time(club.open_hour))
        end_day = dt.datetime.combine(date, dt.time(club.close_hour))
        while t + dt.timedelta(minutes=minutes) <= end_day:
            if not overlaps(db, c.id, t, t + dt.timedelta(minutes=minutes)):
                h = t.strftime("%H:%M"); slots.append(h); prices[h] = price_for(db, c, t, minutes)
            t += dt.timedelta(minutes=30)
        out.append({"court_id": c.id, "name": c.name, "slots": slots, "prices": prices})
    return out

class NewRule(BaseModel):
    name: str; start_hour: int; end_hour: int; price_cents_hour: int
    day_type: str = "all"; court_id: int | None = None
class NewBono(BaseModel): user_email: str; amount: int; kind: str = "hours"; valid_days: int = 90
class Settings(BaseModel): payment_methods: str

def need_for(kind: str, minutes: int) -> int:
    return minutes if kind == "hours" else 1

def price_for(db, court, start, minutes) -> int:
    wk = "weekend" if start.weekday() >= 5 else "weekday"
    best = None
    for r in db.scalars(select(PriceRule).where(PriceRule.club_id == court.club_id)):
        if r.court_id not in (None, court.id) or r.day_type not in ("all", wk): continue
        if not (r.start_hour <= start.hour < r.end_hour): continue
        score = (r.court_id is not None, r.day_type != "all")
        if best is None or score > best[0]: best = (score, r)
    return (best[1].price_cents_hour if best else court.price_cents_hour) * minutes // 60

@app.post("/price-rules", status_code=201)
def add_rule(b: NewRule, u=Depends(require("club_admin")), db: Session = Depends(get_db)):
    if not (0 <= b.start_hour < b.end_hour <= 24) or b.price_cents_hour <= 0 or b.day_type not in ("all", "weekday", "weekend"):
        raise HTTPException(422, "Tarifa no válida")
    if b.court_id and not db.scalar(select(Court.id).where(Court.id == b.court_id, Court.club_id == u.club_id)):
        raise HTTPException(404, "Pista no encontrada")
    r = PriceRule(club_id=u.club_id, **b.model_dump()); db.add(r); db.commit(); return {"id": r.id}

@app.get("/price-rules")
def list_rules(u=Depends(require("club_admin", "receptionist")), db: Session = Depends(get_db)):
    return [{"id": r.id, "name": r.name, "start_hour": r.start_hour, "end_hour": r.end_hour, "day_type": r.day_type,
             "court_id": r.court_id, "price_cents_hour": r.price_cents_hour}
            for r in db.scalars(select(PriceRule).where(PriceRule.club_id == u.club_id))]

@app.delete("/price-rules/{rid}")
def del_rule(rid: int, u=Depends(require("club_admin")), db: Session = Depends(get_db)):
    r = db.scalar(select(PriceRule).where(PriceRule.id == rid, PriceRule.club_id == u.club_id))
    if not r: raise HTTPException(404, "No encontrada")
    db.delete(r); db.commit(); return {"ok": True}

@app.post("/bonos", status_code=201)
def create_bono(b: NewBono, u=Depends(require("club_admin", "receptionist")), db: Session = Depends(get_db)):
    if b.kind not in ("hours", "reservations") or b.amount <= 0 or b.valid_days <= 0: raise HTTPException(422, "Bono no válido")
    p = db.scalar(select(User).where(User.email == b.user_email.lower(), User.club_id == u.club_id, User.role == "player"))
    if not p: raise HTTPException(404, "Jugador no encontrado en este club")
    bn = Bono(club_id=u.club_id, user_id=p.id, kind=b.kind, balance=b.amount * 60 if b.kind == "hours" else b.amount,
              expires_at=dt.datetime.utcnow() + dt.timedelta(days=b.valid_days))
    db.add(bn); db.commit(); return {"id": bn.id}

@app.get("/bonos")
def list_bonos(u=Depends(current), db: Session = Depends(get_db)):
    q = select(Bono).where(Bono.club_id == u.club_id)
    if u.role == "player": q = q.where(Bono.user_id == u.id)
    return [{"id": x.id, "user_id": x.user_id, "kind": x.kind, "balance": x.balance, "expires": x.expires_at}
            for x in db.scalars(q)]

@app.patch("/club/settings")
def club_settings(b: Settings, u=Depends(require("club_admin")), db: Session = Depends(get_db)):
    ms = [m for m in b.payment_methods.split(",") if m]
    if not ms or any(m not in PAY_METHODS for m in ms): raise HTTPException(422, "Métodos no válidos")
    db.get(Club, u.club_id).payment_methods = ",".join(ms); db.commit(); return {"ok": True}

@app.post("/bookings", status_code=201)
def book(b: NewBooking, u=Depends(require("player", "receptionist", "club_admin")), db: Session = Depends(get_db)):
    if b.minutes not in DURATIONS: raise HTTPException(422, "Duración no permitida")
    court = db.scalar(select(Court).where(Court.id == b.court_id, Court.club_id == u.club_id))
    if not court: raise HTTPException(404, "Pista no encontrada")
    if court.status != "available": raise HTTPException(409, "Pista no disponible")
    club = db.get(Club, u.club_id)
    if b.pay_method not in (club.payment_methods or "onsite").split(","): raise HTTPException(422, "Método de pago no aceptado por el club")
    s, e = b.start, b.start + dt.timedelta(minutes=b.minutes)
    if s < dt.datetime.utcnow(): raise HTTPException(400, "No se puede reservar en el pasado")
    if s.hour < club.open_hour or e > dt.datetime.combine(s.date(), dt.time(club.close_hour)):
        raise HTTPException(400, "Fuera del horario del club")
    if overlaps(db, court.id, s, e): raise HTTPException(409, "Horario ya reservado")
    bk = Booking(club_id=u.club_id, court_id=court.id, user_id=u.id, start_at=s, end_at=e,
                 price_cents=price_for(db, court, s, b.minutes), pay_method=b.pay_method, paid=False)
    if b.pay_method == "bono":
        now = dt.datetime.utcnow()
        bono = next((x for x in db.scalars(select(Bono).where(Bono.user_id == u.id, Bono.club_id == u.club_id, Bono.expires_at >= now)
                     .order_by(Bono.expires_at)) if x.balance >= need_for(x.kind, b.minutes)), None)
        if not bono: raise HTTPException(402, "Sin saldo de bono suficiente")
        bono.balance -= need_for(bono.kind, b.minutes); bk.bono_id = bono.id; bk.paid = True
    db.add(bk)
    try: db.commit()
    except IntegrityError:
        db.rollback(); raise HTTPException(409, "Horario ya reservado")
    return {"id": bk.id, "price_cents": bk.price_cents, "paid": bk.paid}

@app.get("/bookings")
def list_bookings(u=Depends(current), db: Session = Depends(get_db)):
    q = select(Booking).where(Booking.club_id == u.club_id)
    if u.role == "player": q = q.where(Booking.user_id == u.id)
    return [{"id": x.id, "court_id": x.court_id, "start": x.start_at, "end": x.end_at, "status": x.status,
             "price_cents": x.price_cents, "paid": bool(x.paid), "pay_method": x.pay_method}
            for x in db.scalars(q.order_by(Booking.start_at))]

@app.delete("/bookings/{bid}")
def cancel(bid: int, u=Depends(current), db: Session = Depends(get_db)):
    x = db.scalar(select(Booking).where(Booking.id == bid, Booking.club_id == u.club_id))
    if not x or (u.role == "player" and x.user_id != u.id): raise HTTPException(404, "Reserva no encontrada")
    if x.status == "confirmed" and x.bono_id:
        bn = db.get(Bono, x.bono_id)
        if bn: bn.balance += need_for(bn.kind, int((x.end_at - x.start_at).total_seconds() // 60))
    x.status = "cancelled"; db.commit(); return {"ok": True}

@app.patch("/bookings/{bid}/paid")
def mark_paid(bid: int, u=Depends(require("club_admin", "receptionist")), db: Session = Depends(get_db)):
    x = db.scalar(select(Booking).where(Booking.id == bid, Booking.club_id == u.club_id))
    if not x: raise HTTPException(404, "Reserva no encontrada")
    x.paid = True; db.commit(); return {"ok": True}

# ---- Stripe (solo claves de PRUEBA sk_test_) ----
import time, httpx
from fastapi import Request
STRIPE_KEY = os.getenv("STRIPE_SECRET_KEY", "")
FRONT = os.getenv("FRONTEND_URL", "http://localhost:5173")

@app.post("/bookings/{bid}/checkout")
def checkout(bid: int, u=Depends(current), db: Session = Depends(get_db)):
    if not STRIPE_KEY.startswith("sk_test_"): raise HTTPException(503, "Stripe en modo pruebas no configurado (STRIPE_SECRET_KEY=sk_test_...)")
    x = db.scalar(select(Booking).where(Booking.id == bid, Booking.club_id == u.club_id))
    if not x or (u.role == "player" and x.user_id != u.id) or x.status != "confirmed": raise HTTPException(404, "Reserva no encontrada")
    if x.paid: raise HTTPException(409, "Ya pagada")
    r = httpx.post("https://api.stripe.com/v1/checkout/sessions", auth=(STRIPE_KEY, ""), timeout=15, data={
        "mode": "payment", "success_url": FRONT + "/?pagado=1", "cancel_url": FRONT,
        "line_items[0][quantity]": 1, "line_items[0][price_data][currency]": "eur",
        "line_items[0][price_data][unit_amount]": x.price_cents,
        "line_items[0][price_data][product_data][name]": "Reserva de pista de pádel",
        "metadata[booking_id]": x.id})
    if r.status_code != 200: raise HTTPException(502, "Stripe rechazó la petición")
    return {"url": r.json()["url"]}

@app.post("/stripe/webhook")
async def stripe_webhook(request: Request, db: Session = Depends(get_db)):
    body, hdr = await request.body(), request.headers.get("stripe-signature", "")
    parts = dict(p.split("=", 1) for p in hdr.split(",") if "=" in p)
    wh = os.getenv("STRIPE_WEBHOOK_SECRET", "")
    try:
        t = int(parts.get("t", "0"))
        good = hmac.new(wh.encode(), f"{t}.".encode() + body, hashlib.sha256).hexdigest()
        ok = bool(wh) and abs(time.time() - t) < 300 and hmac.compare_digest(good, parts.get("v1", ""))
    except Exception: ok = False
    if not ok: raise HTTPException(400, "Firma no válida")
    ev = __import__("json").loads(body)
    if ev.get("type") == "checkout.session.completed":
        x = db.get(Booking, int(ev["data"]["object"]["metadata"]["booking_id"]))
        if x: x.paid = True; db.commit()
    return {"received": True}

# ---- Fase 2: soporte para el frontend ----
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","),
                   allow_methods=["*"], allow_headers=["*"])

@app.get("/me")
def me(u=Depends(current), db: Session = Depends(get_db)):
    club = db.get(Club, u.club_id) if u.club_id else None
    return {"name": u.name, "role": u.role, "club": club and {"name": club.name, "slug": club.slug, "payment_methods": club.payment_methods, "logo": club.logo,
                                                                       "open_hour": club.open_hour, "close_hour": club.close_hour}}

@app.get("/courts")
def courts(u=Depends(require("club_admin", "receptionist", "player")), db: Session = Depends(get_db)):
    return [{"id": c.id, "name": c.name, "covered": c.covered, "status": c.status, "price_cents_hour": c.price_cents_hour, "photo": c.photo}
            for c in db.scalars(select(Court).where(Court.club_id == u.club_id))]

@app.get("/public/clubs/{slug}")
def public_club(slug: str, db: Session = Depends(get_db)):
    c = db.scalar(select(Club).where(Club.slug == slug, Club.active == True))  # noqa: E712
    if not c: raise HTTPException(404, "Club no encontrado")
    courts = db.scalars(select(Court).where(Court.club_id == c.id, Court.status == "available").order_by(Court.id)).all()
    rules = db.scalars(select(PriceRule).where(PriceRule.club_id == c.id, PriceRule.court_id.is_(None))).all()
    return {"name": c.name, "slug": c.slug, "logo": c.logo, "open_hour": c.open_hour, "close_hour": c.close_hour,
            "payment_methods": c.payment_methods,
            "courts": [{"id": x.id, "name": x.name, "covered": x.covered, "photo": x.photo, "price_cents_hour": x.price_cents_hour} for x in courts],
            "rules": [{"name": r.name, "start_hour": r.start_hour, "end_hour": r.end_hour, "day_type": r.day_type, "price_cents_hour": r.price_cents_hour} for r in rules]}

def bootstrap_superadmin():
    e, p = os.getenv("SUPERADMIN_EMAIL"), os.getenv("SUPERADMIN_PASSWORD")
    if not e or not p: return
    with SessionLocal() as db:
        if not db.scalar(select(User).where(User.email == e.lower())):
            db.add(User(email=e.lower(), name="Superadmin", pw_hash=hash_pw(p), role="superadmin")); db.commit()
bootstrap_superadmin()

# ---- Fase 3b: imágenes (fotos de pistas y logo del club) ----
import pathlib
from fastapi.staticfiles import StaticFiles
UPLOAD_DIR = pathlib.Path(os.getenv("UPLOAD_DIR", "./uploads")); UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=str(UPLOAD_DIR)), name="media")

def detect_ext(d: bytes):
    if d[:3] == b"\xff\xd8\xff": return "jpg"
    if d[:8] == b"\x89PNG\r\n\x1a\n": return "png"
    if d[:4] == b"RIFF" and d[8:12] == b"WEBP": return "webp"

async def save_image(request: Request) -> str:
    data = await request.body()
    if len(data) > 2_000_000: raise HTTPException(413, "Imagen demasiado grande (máx. 2 MB)")
    ext = detect_ext(data)  # se valida el contenido real, no la extensión
    if not ext: raise HTTPException(415, "Solo JPG, PNG o WEBP")
    name = secrets.token_hex(16) + "." + ext
    (UPLOAD_DIR / name).write_bytes(data)
    return "/media/" + name

def drop_old(url: str | None):
    if url and url.startswith("/media/"): (UPLOAD_DIR / pathlib.Path(url).name).unlink(missing_ok=True)

@app.put("/courts/{cid}/photo")
async def court_photo(cid: int, request: Request, u=Depends(require("club_admin")), db: Session = Depends(get_db)):
    c = db.scalar(select(Court).where(Court.id == cid, Court.club_id == u.club_id))
    if not c: raise HTTPException(404, "Pista no encontrada")
    url = await save_image(request); drop_old(c.photo); c.photo = url; db.commit()
    return {"photo": url}

@app.put("/club/logo")
async def club_logo(request: Request, u=Depends(require("club_admin")), db: Session = Depends(get_db)):
    club = db.get(Club, u.club_id)
    url = await save_image(request); drop_old(club.logo); club.logo = url; db.commit()
    return {"logo": url}

# ---- Fase 4: superadmin, panel de gestión y login ----
class ClubPatch(BaseModel): active: bool | None = None; plan: str | None = None

@app.get("/public/clubs")
def public_clubs(db: Session = Depends(get_db)):
    return [{"name": c.name, "slug": c.slug} for c in db.scalars(select(Club).where(Club.active == True).order_by(Club.name))]  # noqa: E712

@app.get("/clubs")
def list_clubs(_=Depends(require("superadmin")), db: Session = Depends(get_db)):
    n = lambda m, *w: db.scalar(select(func.count()).select_from(m).where(*w))
    return [{"id": c.id, "slug": c.slug, "name": c.name, "plan": c.plan, "active": c.active,
             "courts": n(Court, Court.club_id == c.id), "players": n(User, User.club_id == c.id, User.role == "player"),
             "bookings": n(Booking, Booking.club_id == c.id, Booking.status == "confirmed")}
            for c in db.scalars(select(Club).order_by(Club.id))]

@app.patch("/clubs/{cid}")
def patch_club(cid: int, b: ClubPatch, _=Depends(require("superadmin")), db: Session = Depends(get_db)):
    c = db.get(Club, cid)
    if not c: raise HTTPException(404, "Club no encontrado")
    if b.plan is not None:
        if b.plan not in PLANS: raise HTTPException(422, "Plan no válido")
        c.plan = b.plan
    if b.active is not None: c.active = b.active
    db.commit(); return {"ok": True}

@app.get("/club/stats")
def club_stats(u=Depends(require("club_admin", "receptionist")), db: Session = Depends(get_db)):
    d0 = dt.datetime.combine(dt.date.today(), dt.time()); d1 = d0 + dt.timedelta(days=1); m0 = d0.replace(day=1)
    club = db.get(Club, u.club_id)
    today = db.scalars(select(Booking).where(Booking.club_id == u.club_id, Booking.status == "confirmed", Booking.start_at >= d0, Booking.start_at < d1)).all()
    ncourts = db.scalar(select(func.count()).select_from(Court).where(Court.club_id == u.club_id, Court.status == "available"))
    cap = ncourts * (club.close_hour - club.open_hour) * 60
    mins = sum((x.end_at - x.start_at).total_seconds() / 60 for x in today)
    month = db.scalars(select(Booking).where(Booking.club_id == u.club_id, Booking.start_at >= m0)).all()
    return {"today": len(today), "occupancy": round(100 * mins / cap) if cap else 0, "courts": ncourts,
            "revenue_month_cents": sum(x.price_cents for x in month if x.paid and x.status == "confirmed"),
            "cancelled_month": sum(1 for x in month if x.status == "cancelled"),
            "players": db.scalar(select(func.count()).select_from(User).where(User.club_id == u.club_id, User.role == "player"))}


# ======================================================================================
# Fase 5 · Panino Labs — partidas abiertas, lista de espera, calendario, equipo,
# RGPD y auditoría. Todo es aditivo: no modifica el comportamiento de las fases 1-4.
# ======================================================================================
import re
import logging
from fastapi.responses import JSONResponse
from sqlalchemy import UniqueConstraint

class OpenMatch(Base):
    __tablename__ = "open_matches"
    id: Mapped[int] = mapped_column(primary_key=True)
    club_id: Mapped[int] = mapped_column(ForeignKey("clubs.id"), index=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey("bookings.id"), unique=True)
    creator_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    level: Mapped[str] = mapped_column(String(20), default="all")
    notes: Mapped[str] = mapped_column(String(200), default="")
    max_players: Mapped[int] = mapped_column(Integer, default=4)

class MatchPlayer(Base):
    __tablename__ = "match_players"
    __table_args__ = (UniqueConstraint("match_id", "user_id", name="uq_match_player"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    match_id: Mapped[int] = mapped_column(ForeignKey("open_matches.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))

class Waitlist(Base):
    __tablename__ = "waitlist"
    id: Mapped[int] = mapped_column(primary_key=True)
    club_id: Mapped[int] = mapped_column(ForeignKey("clubs.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    court_id: Mapped[int] = mapped_column(ForeignKey("courts.id"))
    start_at: Mapped[dt.datetime] = mapped_column(DateTime)
    minutes: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=dt.datetime.utcnow)

class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    ts: Mapped[dt.datetime] = mapped_column(DateTime, default=dt.datetime.utcnow, index=True)
    club_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    method: Mapped[str] = mapped_column(String(8))
    path: Mapped[str] = mapped_column(String(200))
    status: Mapped[int] = mapped_column(Integer)
    label: Mapped[str] = mapped_column(String(80))

Base.metadata.create_all(engine)  # crea las tablas nuevas (las anteriores ya existen)
LEVELS = ("all", "beginner", "intermediate", "advanced")
PLAYERS = ("player", "receptionist", "club_admin")
log = logging.getLogger("uvicorn")
log.info("PADELBOOK PRO %s · desarrollado por %s", VERSION, BRAND)

@app.get("/about", tags=["Panino Labs"])
def about():
    return {"product": "PADELBOOK PRO", "version": VERSION, "developer": BRAND}

# ---- Partidas abiertas ----
class NewMatch(BaseModel):
    court_id: int; start: dt.datetime; minutes: int = 90
    level: str = "all"; notes: str = ""; pay_method: str = "onsite"

def _live_match(db, u, mid) -> tuple[OpenMatch, Booking]:
    m = db.scalar(select(OpenMatch).where(OpenMatch.id == mid, OpenMatch.club_id == u.club_id))
    bk = m and db.get(Booking, m.booking_id)
    if not m or bk.status != "confirmed" or bk.start_at < dt.datetime.utcnow():
        raise HTTPException(404, "Partida no disponible")
    return m, bk

@app.post("/matches", status_code=201)
def create_match(b: NewMatch, u=Depends(require(*PLAYERS)), db: Session = Depends(get_db)):
    if b.level not in LEVELS: raise HTTPException(422, "Nivel no válido")
    r = book(NewBooking(court_id=b.court_id, start=b.start, minutes=b.minutes, pay_method=b.pay_method), u, db)
    m = OpenMatch(club_id=u.club_id, booking_id=r["id"], creator_id=u.id, level=b.level, notes=b.notes.strip()[:200])
    db.add(m); db.flush(); db.add(MatchPlayer(match_id=m.id, user_id=u.id)); db.commit()
    return {"id": m.id, "booking_id": r["id"], "price_cents": r["price_cents"]}

@app.get("/matches")
def list_matches(u=Depends(current), db: Session = Depends(get_db)):
    rows = db.execute(select(OpenMatch, Booking, Court).join(Booking, Booking.id == OpenMatch.booking_id)
                      .join(Court, Court.id == Booking.court_id)
                      .where(OpenMatch.club_id == u.club_id, Booking.status == "confirmed", Booking.start_at >= dt.datetime.utcnow())
                      .order_by(Booking.start_at)).all()
    out = []
    for m, bk, c in rows:
        ps = db.execute(select(User.id, User.name).join(MatchPlayer, MatchPlayer.user_id == User.id)
                        .where(MatchPlayer.match_id == m.id).order_by(MatchPlayer.id)).all()
        out.append({"id": m.id, "court": c.name, "start": bk.start_at, "end": bk.end_at, "level": m.level, "notes": m.notes,
                    "max_players": m.max_players, "price_cents": bk.price_cents,
                    "per_player_cents": -(-bk.price_cents // m.max_players),
                    "players": [{"id": i, "name": (n.split() or ["Jugador"])[0]} for i, n in ps],
                    "spots_left": max(m.max_players - len(ps), 0), "mine": m.creator_id == u.id,
                    "joined": any(i == u.id for i, _ in ps)})
    return out

@app.post("/matches/{mid}/join")
def join_match(mid: int, u=Depends(require(*PLAYERS)), db: Session = Depends(get_db)):
    m, _ = _live_match(db, u, mid)
    joined = db.scalars(select(MatchPlayer).where(MatchPlayer.match_id == m.id)).all()
    if any(p.user_id == u.id for p in joined): raise HTTPException(409, "Ya estás apuntado")
    if len(joined) >= m.max_players: raise HTTPException(409, "Partida completa")
    db.add(MatchPlayer(match_id=m.id, user_id=u.id))
    try: db.commit()
    except IntegrityError:
        db.rollback(); raise HTTPException(409, "Ya estás apuntado")
    return {"ok": True}

@app.delete("/matches/{mid}/join")
def leave_match(mid: int, u=Depends(require(*PLAYERS)), db: Session = Depends(get_db)):
    m, _ = _live_match(db, u, mid)
    if m.creator_id == u.id: raise HTTPException(409, "Eres el organizador: cancela la reserva para anular la partida")
    p = db.scalar(select(MatchPlayer).where(MatchPlayer.match_id == m.id, MatchPlayer.user_id == u.id))
    if not p: raise HTTPException(404, "No estás apuntado")
    db.delete(p); db.commit(); return {"ok": True}

# ---- Lista de espera (el aviso es en la app: "available" se calcula en vivo) ----
class NewWait(BaseModel): court_id: int; start: dt.datetime; minutes: int = 90

@app.post("/waitlist", status_code=201)
def wait_add(b: NewWait, u=Depends(require(*PLAYERS)), db: Session = Depends(get_db)):
    if b.minutes not in DURATIONS: raise HTTPException(422, "Duración no permitida")
    court = db.scalar(select(Court).where(Court.id == b.court_id, Court.club_id == u.club_id))
    if not court: raise HTTPException(404, "Pista no encontrada")
    if b.start < dt.datetime.utcnow(): raise HTTPException(400, "No se puede esperar un hueco pasado")
    if not overlaps(db, court.id, b.start, b.start + dt.timedelta(minutes=b.minutes)):
        raise HTTPException(409, "Ese hueco está libre: puedes reservarlo ya")
    if db.scalar(select(Waitlist.id).where(Waitlist.user_id == u.id, Waitlist.court_id == court.id,
                                           Waitlist.start_at == b.start, Waitlist.minutes == b.minutes)):
        raise HTTPException(409, "Ya estás en la lista de espera de ese hueco")
    w = Waitlist(club_id=u.club_id, user_id=u.id, court_id=court.id, start_at=b.start, minutes=b.minutes)
    db.add(w); db.commit(); return {"id": w.id}

@app.get("/waitlist")
def wait_list(u=Depends(current), db: Session = Depends(get_db)):
    out = []
    for w in db.scalars(select(Waitlist).where(Waitlist.user_id == u.id, Waitlist.start_at >= dt.datetime.utcnow()).order_by(Waitlist.start_at)):
        c = db.get(Court, w.court_id)
        free = c.status == "available" and not overlaps(db, c.id, w.start_at, w.start_at + dt.timedelta(minutes=w.minutes))
        out.append({"id": w.id, "court_id": c.id, "court": c.name, "start": w.start_at, "minutes": w.minutes, "available": free})
    return out

@app.delete("/waitlist/{wid}")
def wait_remove(wid: int, u=Depends(current), db: Session = Depends(get_db)):
    w = db.scalar(select(Waitlist).where(Waitlist.id == wid, Waitlist.user_id == u.id))
    if not w: raise HTTPException(404, "No encontrada")
    db.delete(w); db.commit(); return {"ok": True}

# ---- Calendario del club ----
@app.get("/club/calendar")
def club_calendar(date: dt.date, u=Depends(require("club_admin", "receptionist")), db: Session = Depends(get_db)):
    club = db.get(Club, u.club_id); d0 = dt.datetime.combine(date, dt.time()); d1 = d0 + dt.timedelta(days=1)
    matches = {m.booking_id for m in db.scalars(select(OpenMatch).where(OpenMatch.club_id == u.club_id))}
    rows = db.execute(select(Booking, User.name).join(User, User.id == Booking.user_id)
                      .where(Booking.club_id == u.club_id, Booking.status == "confirmed", Booking.start_at >= d0, Booking.start_at < d1)
                      .order_by(Booking.start_at)).all()
    return {"open_hour": club.open_hour, "close_hour": club.close_hour,
            "courts": [{"id": c.id, "name": c.name, "status": c.status} for c in db.scalars(select(Court).where(Court.club_id == u.club_id).order_by(Court.id))],
            "bookings": [{"id": b.id, "court_id": b.court_id, "start": b.start_at, "end": b.end_at, "user": n, "price_cents": b.price_cents,
                          "paid": bool(b.paid), "pay_method": b.pay_method, "open_match": b.id in matches} for b, n in rows]}

# ---- Equipo del club (recepcionistas) ----
class NewStaff(BaseModel): email: str; name: str; password: str

@app.post("/staff", status_code=201)
def add_staff(b: NewStaff, u=Depends(require("club_admin")), db: Session = Depends(get_db)):
    if len(b.password) < 8: raise HTTPException(422, "Contraseña mínima de 8 caracteres")
    db.add(User(club_id=u.club_id, email=b.email.lower(), name=b.name.strip() or "Recepción", pw_hash=hash_pw(b.password), role="receptionist"))
    try: db.commit()
    except IntegrityError:
        db.rollback(); raise HTTPException(409, "Email ya registrado")
    return {"ok": True}

@app.get("/staff")
def list_staff(u=Depends(require("club_admin")), db: Session = Depends(get_db)):
    return [{"id": x.id, "name": x.name, "email": x.email, "active": x.active}
            for x in db.scalars(select(User).where(User.club_id == u.club_id, User.role == "receptionist").order_by(User.id))]

@app.delete("/staff/{uid}")
def deactivate_staff(uid: int, u=Depends(require("club_admin")), db: Session = Depends(get_db)):
    x = db.scalar(select(User).where(User.id == uid, User.club_id == u.club_id, User.role == "receptionist"))
    if not x: raise HTTPException(404, "No encontrado")
    x.active = False; db.commit(); return {"ok": True}

# ---- RGPD: acceso/portabilidad y supresión (anonimización) ----
@app.get("/me/export")
def export_me(u=Depends(current), db: Session = Depends(get_db)):
    club = db.get(Club, u.club_id) if u.club_id else None
    iso_ = lambda v: v.isoformat() if v else None
    return {"generated_by": "PADELBOOK PRO · " + BRAND, "generated_at": dt.datetime.utcnow().isoformat(),
            "profile": {"name": u.name, "email": u.email, "role": u.role, "club": club.name if club else None},
            "bookings": [{"id": x.id, "court_id": x.court_id, "start": iso_(x.start_at), "end": iso_(x.end_at), "status": x.status,
                          "price_cents": x.price_cents, "paid": bool(x.paid), "pay_method": x.pay_method}
                         for x in db.scalars(select(Booking).where(Booking.user_id == u.id).order_by(Booking.start_at))],
            "bonos": [{"kind": x.kind, "balance": x.balance, "expires": iso_(x.expires_at)} for x in db.scalars(select(Bono).where(Bono.user_id == u.id))],
            "waitlist": [{"court_id": x.court_id, "start": iso_(x.start_at), "minutes": x.minutes} for x in db.scalars(select(Waitlist).where(Waitlist.user_id == u.id))],
            "open_matches_joined": [x.match_id for x in db.scalars(select(MatchPlayer).where(MatchPlayer.user_id == u.id))]}

class DeleteMe(BaseModel): password: str

@app.post("/me/delete")
def delete_me(b: DeleteMe, u=Depends(require("player")), db: Session = Depends(get_db)):
    if not check_pw(b.password, u.pw_hash): raise HTTPException(403, "Contraseña incorrecta")
    for bk in db.scalars(select(Booking).where(Booking.user_id == u.id, Booking.status == "confirmed", Booking.start_at >= dt.datetime.utcnow())).all():
        cancel(bk.id, u, db)  # libera el hueco y devuelve el saldo de bono
    for w in db.scalars(select(Waitlist).where(Waitlist.user_id == u.id)).all(): db.delete(w)
    for p in db.scalars(select(MatchPlayer).where(MatchPlayer.user_id == u.id)).all(): db.delete(p)
    u.name, u.email, u.pw_hash, u.active = "Usuario eliminado", f"eliminado-{u.id}@anon.invalid", hash_pw(secrets.token_hex(16)), False
    db.merge(u); db.commit()
    return {"ok": True}

# ---- Auditoría: registra toda acción que modifica datos (sin cuerpos ni contraseñas) ----
AUDIT_LABELS = [
    (r"POST /auth/login", "Inicio de sesión"), (r"POST /auth/register", "Registro de jugador"),
    (r"POST /bookings", "Reserva creada"), (r"DELETE /bookings/\d+", "Reserva cancelada"),
    (r"PATCH /bookings/\d+/paid", "Reserva cobrada"), (r"POST /bookings/\d+/checkout", "Pago con tarjeta iniciado"),
    (r"POST /courts", "Pista creada"), (r"PATCH /courts/\d+/status", "Estado de pista cambiado"), (r"PUT /courts/\d+/photo", "Foto de pista actualizada"),
    (r"PUT /club/logo", "Logo actualizado"), (r"PATCH /club/settings", "Métodos de pago cambiados"),
    (r"POST /price-rules", "Tarifa creada"), (r"DELETE /price-rules/\d+", "Tarifa eliminada"), (r"POST /bonos", "Bono creado"),
    (r"POST /matches", "Partida abierta creada"), (r"POST /matches/\d+/join", "Jugador apuntado a partida"), (r"DELETE /matches/\d+/join", "Jugador fuera de partida"),
    (r"POST /waitlist", "Alta en lista de espera"), (r"DELETE /waitlist/\d+", "Baja de lista de espera"),
    (r"POST /staff", "Miembro del equipo creado"), (r"DELETE /staff/\d+", "Miembro del equipo desactivado"),
    (r"POST /clubs", "Club creado"), (r"PATCH /clubs/\d+", "Club modificado"),
    (r"POST /me/delete", "Cuenta eliminada (RGPD)"), (r"POST /stripe/webhook", "Webhook de Stripe"),
]

def audit_label(method: str, path: str) -> str:
    for pat, lab in AUDIT_LABELS:
        if re.fullmatch(pat, f"{method} {path}"): return lab
    return f"{method} {path}"[:80]

def write_audit(request: Request, status: int):
    uid = club = None
    h = request.headers.get("authorization", "")
    if h.startswith("Bearer "):
        try: uid = int(jwt.decode(h[7:], SECRET, algorithms=["HS256"])["sub"])
        except Exception: uid = None
    with SessionLocal() as db:
        u = db.get(User, uid) if uid else None
        if u:
            club = u.club_id
            if u.role == "superadmin":
                x = request.headers.get("x-club-id"); club = int(x) if x and x.isdigit() else None
        path = request.url.path
        db.add(AuditLog(club_id=club, user_id=u.id if u else None, method=request.method, path=path[:200], status=status,
                        label=audit_label(request.method, path)))
        db.commit()

@app.middleware("http")
async def panino_middleware(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["X-Powered-By"] = BRAND
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        try: write_audit(request, resp.status_code)
        except Exception: log.exception("No se pudo escribir la auditoría")
    return resp

def _audit_rows(db, q, limit):
    rows = db.execute(q.order_by(AuditLog.id.desc()).limit(max(1, min(limit, 500)))).all()
    return [{"id": a.id, "ts": a.ts, "user": n or "—", "action": a.label, "method": a.method, "path": a.path, "status": a.status, "club_id": a.club_id}
            for a, n in rows]

@app.get("/club/audit")
def club_audit(limit: int = 100, u=Depends(require("club_admin")), db: Session = Depends(get_db)):
    return _audit_rows(db, select(AuditLog, User.name).outerjoin(User, User.id == AuditLog.user_id).where(AuditLog.club_id == u.club_id), limit)

@app.get("/audit")
def global_audit(limit: int = 200, _=Depends(require("superadmin")), db: Session = Depends(get_db)):
    return _audit_rows(db, select(AuditLog, User.name).outerjoin(User, User.id == AuditLog.user_id), limit)
