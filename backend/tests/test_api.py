import os, datetime as dt
os.environ["DATABASE_URL"] = "sqlite:///./test.db"
if os.path.exists("test.db"): os.remove("test.db")
from fastapi.testclient import TestClient
from app.main import app, SessionLocal, User, hash_pw
c = TestClient(app)

def tok(email, pw="password123"):
    return {"Authorization": "Bearer " + c.post("/auth/login", json={"email": email, "password": pw}).json()["access_token"]}

def tomorrow(h): return (dt.datetime.utcnow() + dt.timedelta(days=1)).replace(hour=h, minute=0, second=0, microsecond=0).isoformat()

def setup_module():
    with SessionLocal() as db:
        db.add(User(email="root@pb.com", name="Root", pw_hash=hash_pw("password123"), role="superadmin")); db.commit()
    sa = tok("root@pb.com")
    for slug in ("padel-central", "padel-arena"):
        assert c.post("/clubs", headers=sa, json={"slug": slug, "name": slug, "admin_email": f"a@{slug}.com", "admin_password": "password123"}).status_code == 201
        assert c.post("/courts", headers=tok(f"a@{slug}.com"), json={"name": "Pista 1"}).status_code == 201
        c.post("/auth/register", json={"email": f"j@{slug}.com", "password": "password123", "name": "J", "club_slug": slug})

def test_overlap_hours_and_cancel():
    h = tok("j@padel-central.com"); cid = 1
    assert c.post("/bookings", headers=h, json={"court_id": cid, "start": tomorrow(10), "minutes": 90}).status_code == 201
    assert c.post("/bookings", headers=h, json={"court_id": cid, "start": tomorrow(11), "minutes": 60}).status_code == 409
    assert c.post("/bookings", headers=h, json={"court_id": cid, "start": tomorrow(6), "minutes": 60}).status_code == 400
    assert c.post("/bookings", headers=h, json={"court_id": cid, "start": tomorrow(12), "minutes": 45}).status_code == 422
    assert c.delete("/bookings/1", headers=h).status_code == 200
    assert c.post("/bookings", headers=h, json={"court_id": cid, "start": tomorrow(11), "minutes": 60}).status_code == 201

def test_tenant_isolation_and_roles():
    other = tok("j@padel-arena.com")
    assert c.post("/bookings", headers=other, json={"court_id": 1, "start": tomorrow(10), "minutes": 60}).status_code == 404
    assert c.get("/bookings", headers=other).json() == []
    assert c.post("/courts", headers=other, json={"name": "X"}).status_code == 403
    assert c.get("/bookings").status_code in (401, 403)

def test_availability_and_plan_limit():
    a = tok("a@padel-arena.com")
    day = (dt.date.today() + dt.timedelta(days=1)).isoformat()
    slots = c.get(f"/availability?date={day}&minutes=60", headers=a).json()[0]["slots"]
    assert "09:00" in slots and "22:00" in slots and "23:00" not in slots
    for i in range(3): assert c.post("/courts", headers=a, json={"name": f"P{i+2}"}).status_code == 201
    assert c.post("/courts", headers=a, json={"name": "P5"}).status_code == 402
