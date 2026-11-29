import os
os.environ["DATABASE_URL"] = "sqlite:///./test.db"
from fastapi.testclient import TestClient
from sqlalchemy import select
from app.main import app, SessionLocal, User, hash_pw
c = TestClient(app)
def tok(e): return {"Authorization": "Bearer " + c.post("/auth/login", json={"email": e, "password": "password123"}).json()["access_token"]}

def setup_module():
    with SessionLocal() as db:
        if not db.scalar(select(User).where(User.email == "root@pb.com")):
            db.add(User(email="root@pb.com", name="R", pw_hash=hash_pw("password123"), role="superadmin")); db.commit()
    assert c.post("/clubs", headers=tok("root@pb.com"), json={"slug": "nube", "name": "Nube", "admin_email": "a@nube.com", "admin_password": "password123"}).status_code == 201
    c.post("/auth/register", json={"email": "j@nube.com", "password": "password123", "name": "J", "club_slug": "nube"})

def club_id(sa): return [x for x in c.get("/clubs", headers=sa).json() if x["slug"] == "nube"][0]["id"]

def test_superadmin_gestiona_cualquier_club():
    sa = tok("root@pb.com"); h = {**sa, "X-Club-Id": str(club_id(sa))}
    assert c.post("/courts", headers=h, json={"name": "S1"}).status_code == 201
    assert c.get("/club/stats", headers=h).json()["courts"] == 1
    assert c.get("/me", headers=sa).json()["role"] == "superadmin"  # sin cabecera sigue siendo superadmin
    other = {**tok("a@nube.com"), "X-Club-Id": "1"}  # un admin NO puede suplantar otro club
    assert len(c.get("/courts", headers=other).json()) == 1

def test_roles_y_estadisticas():
    assert c.get("/club/stats", headers=tok("j@nube.com")).status_code == 403
    assert c.get("/club/stats", headers=tok("a@nube.com")).status_code == 200
    assert c.get("/clubs", headers=tok("a@nube.com")).status_code == 403

def test_desactivar_club():
    sa = tok("root@pb.com"); cid = club_id(sa); j = tok("j@nube.com")
    assert c.patch(f"/clubs/{cid}", headers=j, json={"active": False}).status_code == 403
    assert c.patch(f"/clubs/{cid}", headers=sa, json={"active": False}).status_code == 200
    assert c.get("/me", headers=j).status_code == 403
    assert "nube" not in [x["slug"] for x in c.get("/public/clubs").json()]
    c.patch(f"/clubs/{cid}", headers=sa, json={"active": True})
    assert c.get("/me", headers=j).status_code == 200

def test_limite_intentos_login():
    codes = [c.post("/auth/login", json={"email": "x@nube.com", "password": "mala"}).status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]
