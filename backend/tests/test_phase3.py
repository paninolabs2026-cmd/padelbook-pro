import os, time, hmac, hashlib, datetime as dt
os.environ["DATABASE_URL"] = "sqlite:///./test.db"
os.environ["STRIPE_WEBHOOK_SECRET"] = "whsec_test"
from fastapi.testclient import TestClient
from sqlalchemy import select
from app.main import app, SessionLocal, User, hash_pw
c = TestClient(app)

def tok(e): return {"Authorization": "Bearer " + c.post("/auth/login", json={"email": e, "password": "password123"}).json()["access_token"]}
def nxt(weekday, h):  # próximo día de la semana (0=lunes) a la hora h
    d = dt.datetime.utcnow().replace(hour=h, minute=0, second=0, microsecond=0) + dt.timedelta(days=2)
    while d.weekday() != weekday: d += dt.timedelta(days=1)
    return d.isoformat()

def setup_module():
    with SessionLocal() as db:
        if not db.scalar(select(User).where(User.email == "root@pb.com")):
            db.add(User(email="root@pb.com", name="R", pw_hash=hash_pw("password123"), role="superadmin")); db.commit()
    assert c.post("/clubs", headers=tok("root@pb.com"), json={"slug": "sol", "name": "Sol", "plan": "professional",
                  "admin_email": "a@sol.com", "admin_password": "password123"}).status_code == 201
    c.post("/auth/register", json={"email": "j@sol.com", "password": "password123", "name": "J", "club_slug": "sol"})

def court(a, name): return c.post("/courts", headers=a, json={"name": name, "price_cents_hour": 1600}).json()["id"]

def test_tarifas_por_franja():
    a, j = tok("a@sol.com"), tok("j@sol.com"); cid = court(a, "T1")
    assert c.post("/price-rules", headers=a, json={"name": "Tarde L-V", "start_hour": 18, "end_hour": 23, "day_type": "weekday", "price_cents_hour": 2400}).status_code == 201
    assert c.post("/price-rules", headers=a, json={"name": "Finde", "start_hour": 9, "end_hour": 23, "day_type": "weekend", "price_cents_hour": 3000}).status_code == 201
    assert c.post("/bookings", headers=j, json={"court_id": cid, "start": nxt(1, 19), "minutes": 60}).json()["price_cents"] == 2400
    assert c.post("/bookings", headers=j, json={"court_id": cid, "start": nxt(1, 10), "minutes": 60}).json()["price_cents"] == 1600
    assert c.post("/bookings", headers=j, json={"court_id": cid, "start": nxt(5, 10), "minutes": 90}).json()["price_cents"] == 4500
    assert c.post("/price-rules", headers=j, json={"name": "x", "start_hour": 9, "end_hour": 10, "price_cents_hour": 1}).status_code == 403

def test_bonos_y_metodos():
    a, j = tok("a@sol.com"), tok("j@sol.com"); cid = court(a, "T2")
    assert c.post("/bonos", headers=a, json={"user_email": "j@sol.com", "amount": 1}).status_code == 201  # 1 hora
    body = lambda h: {"court_id": cid, "start": nxt(2, h), "minutes": 60, "pay_method": "bono"}
    r = c.post("/bookings", headers=j, json=body(10)); assert r.status_code == 201 and r.json()["paid"]
    assert c.post("/bookings", headers=j, json=body(12)).status_code == 402
    c.delete(f"/bookings/{r.json()['id']}", headers=j)
    assert c.post("/bookings", headers=j, json=body(12)).status_code == 201  # saldo devuelto
    assert c.patch("/club/settings", headers=a, json={"payment_methods": "onsite,bono"}).status_code == 200
    assert c.post("/bookings", headers=j, json={"court_id": cid, "start": nxt(3, 10), "minutes": 60, "pay_method": "stripe"}).status_code == 422

def test_webhook_stripe():
    a, j = tok("a@sol.com"), tok("j@sol.com"); cid = court(a, "T3")
    c.patch("/club/settings", headers=a, json={"payment_methods": "onsite,bono,stripe"})
    bid = c.post("/bookings", headers=j, json={"court_id": cid, "start": nxt(4, 10), "minutes": 60, "pay_method": "stripe"}).json()["id"]
    body = ('{"type":"checkout.session.completed","data":{"object":{"metadata":{"booking_id":"%d"}}}}' % bid).encode()
    t = int(time.time()); sig = hmac.new(b"whsec_test", f"{t}.".encode() + body, hashlib.sha256).hexdigest()
    assert c.post("/stripe/webhook", content=body, headers={"stripe-signature": f"t={t},v1=bad"}).status_code == 400
    assert c.post("/stripe/webhook", content=body, headers={"stripe-signature": f"t={t},v1={sig}"}).status_code == 200
    assert [x for x in c.get("/bookings", headers=j).json() if x["id"] == bid][0]["paid"] is True
