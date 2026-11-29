import os, datetime as dt
os.environ["DATABASE_URL"] = "sqlite:///./test.db"
from fastapi.testclient import TestClient
from sqlalchemy import select
from app.main import app, SessionLocal, User, hash_pw
c = TestClient(app)

def tok(e): return {"Authorization": "Bearer " + c.post("/auth/login", json={"email": e, "password": "password123"}).json()["access_token"]}
def day(n, h): return (dt.datetime.utcnow() + dt.timedelta(days=n)).replace(hour=h, minute=0, second=0, microsecond=0).isoformat()

def setup_module():
    with SessionLocal() as db:
        if not db.scalar(select(User).where(User.email == "root@pb.com")):
            db.add(User(email="root@pb.com", name="R", pw_hash=hash_pw("password123"), role="superadmin")); db.commit()
    assert c.post("/clubs", headers=tok("root@pb.com"), json={"slug": "panino", "name": "Panino Club", "plan": "professional",
                  "admin_email": "a@panino.com", "admin_password": "password123"}).status_code == 201
    a = tok("a@panino.com")
    assert c.post("/courts", headers=a, json={"name": "Central", "covered": True}).status_code == 201
    for n in ("ana", "beto", "carla", "dani", "eva"):
        assert c.post("/auth/register", json={"email": f"{n}@panino.com", "password": "password123", "name": f"{n.title()} Pérez", "club_slug": "panino"}).status_code == 201

def court_id(h): return c.get("/courts", headers=h).json()[0]["id"]

def test_marca_panino_labs():
    assert c.get("/about").json()["developer"] == "Panino Labs"
    assert c.get("/about").headers["x-powered-by"] == "Panino Labs"
    assert "Panino Labs" in c.get("/openapi.json").json()["info"]["description"]

def test_partida_abierta_completa_y_salida():
    ana, cid = tok("ana@panino.com"), court_id(tok("a@panino.com"))
    r = c.post("/matches", headers=ana, json={"court_id": cid, "start": day(3, 18), "minutes": 90, "level": "intermediate", "notes": "Busco nivel medio"})
    assert r.status_code == 201, r.text; mid = r.json()["id"]
    for n in ("beto", "carla"): assert c.post(f"/matches/{mid}/join", headers=tok(f"{n}@panino.com")).status_code == 200
    assert c.post(f"/matches/{mid}/join", headers=tok("beto@panino.com")).status_code == 409   # ya apuntado
    assert c.post(f"/matches/{mid}/join", headers=tok("dani@panino.com")).status_code == 200
    assert c.post(f"/matches/{mid}/join", headers=tok("eva@panino.com")).status_code == 409    # completa
    m = [x for x in c.get("/matches", headers=ana).json() if x["id"] == mid][0]
    assert m["spots_left"] == 0 and [p["name"] for p in m["players"]] == ["Ana", "Beto", "Carla", "Dani"] and m["mine"]
    assert c.delete(f"/matches/{mid}/join", headers=ana).status_code == 409                     # el organizador no sale
    assert c.delete(f"/matches/{mid}/join", headers=tok("dani@panino.com")).status_code == 200
    assert c.post("/matches", headers=ana, json={"court_id": cid, "start": day(3, 19), "level": "pro"}).status_code == 422
    # al cancelar la reserva la partida desaparece
    bid = [b for b in c.get("/bookings", headers=ana).json() if b["status"] == "confirmed"][0]["id"]
    assert c.delete(f"/bookings/{bid}", headers=ana).status_code == 200
    assert mid not in [x["id"] for x in c.get("/matches", headers=ana).json()]

def test_lista_de_espera_se_activa_al_liberarse():
    eva, ana, cid = tok("eva@panino.com"), tok("ana@panino.com"), court_id(tok("a@panino.com"))
    start = day(4, 20)
    assert c.post("/waitlist", headers=eva, json={"court_id": cid, "start": start, "minutes": 60}).status_code == 409   # libre: reserva ya
    bid = c.post("/bookings", headers=ana, json={"court_id": cid, "start": start, "minutes": 60}).json()["id"]
    w = c.post("/waitlist", headers=eva, json={"court_id": cid, "start": start, "minutes": 60}); assert w.status_code == 201
    assert c.post("/waitlist", headers=eva, json={"court_id": cid, "start": start, "minutes": 60}).status_code == 409   # duplicado
    assert c.get("/waitlist", headers=eva).json()[0]["available"] is False
    assert c.get("/waitlist", headers=ana).json() == []                                                                 # privada
    c.delete(f"/bookings/{bid}", headers=ana)
    assert c.get("/waitlist", headers=eva).json()[0]["available"] is True
    assert c.delete(f"/waitlist/{w.json()['id']}", headers=ana).status_code == 404
    assert c.delete(f"/waitlist/{w.json()['id']}", headers=eva).status_code == 200

def test_calendario_y_equipo():
    a, cid = tok("a@panino.com"), court_id(tok("a@panino.com"))
    c.post("/bookings", headers=tok("beto@panino.com"), json={"court_id": cid, "start": day(5, 10), "minutes": 90})
    d = (dt.date.today() + dt.timedelta(days=5)).isoformat()
    cal = c.get(f"/club/calendar?date={d}", headers=a).json()
    assert cal["open_hour"] == 9 and cal["bookings"][0]["user"] == "Beto Pérez"
    assert c.get(f"/club/calendar?date={d}", headers=tok("beto@panino.com")).status_code == 403
    assert c.post("/staff", headers=a, json={"email": "rec@panino.com", "name": "Recepción", "password": "password123"}).status_code == 201
    assert c.post("/staff", headers=a, json={"email": "rec@panino.com", "name": "X", "password": "password123"}).status_code == 409
    assert c.get(f"/club/calendar?date={d}", headers=tok("rec@panino.com")).status_code == 200
    sid = c.get("/staff", headers=a).json()[0]["id"]
    assert c.delete(f"/staff/{sid}", headers=a).status_code == 200
    assert c.post("/auth/login", json={"email": "rec@panino.com", "password": "password123"}).status_code == 401

def test_portal_publico():
    p = c.get("/public/clubs/panino").json()
    assert p["name"] == "Panino Club" and p["courts"][0]["name"] == "Central" and p["open_hour"] == 9
    assert c.get("/public/clubs/no-existe").status_code == 404

def test_rgpd_exportar_y_borrar():
    dani, cid = tok("dani@panino.com"), court_id(tok("a@panino.com"))
    c.post("/bookings", headers=dani, json={"court_id": cid, "start": day(6, 12), "minutes": 60})
    exp = c.get("/me/export", headers=dani).json()
    assert exp["profile"]["email"] == "dani@panino.com" and len(exp["bookings"]) == 1 and "Panino Labs" in exp["generated_by"]
    assert c.post("/me/delete", headers=dani, json={"password": "mala"}).status_code == 403
    assert c.post("/me/delete", headers=dani, json={"password": "password123"}).status_code == 200
    assert c.post("/auth/login", json={"email": "dani@panino.com", "password": "password123"}).status_code == 401
    assert [b for b in c.get("/bookings", headers=tok("a@panino.com")).json() if b["start"].startswith(day(6, 12)[:13])][0]["status"] == "cancelled"
    assert c.post("/me/delete", headers=tok("a@panino.com"), json={"password": "password123"}).status_code == 403   # el admin no se autoelimina

def test_auditoria():
    a = tok("a@panino.com")
    log = c.get("/club/audit", headers=a).json()
    acciones = {x["action"] for x in log}
    assert {"Reserva creada", "Partida abierta creada", "Reserva cancelada", "Miembro del equipo creado"} <= acciones
    assert all("password" not in str(x).lower() for x in log)
    assert c.get("/club/audit", headers=tok("beto@panino.com")).status_code == 403
    assert c.get("/audit", headers=a).status_code == 403
    assert len(c.get("/audit", headers=tok("root@pb.com")).json()) >= len(log)
