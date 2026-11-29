import os
os.environ["DATABASE_URL"] = "sqlite:///./test.db"
from fastapi.testclient import TestClient
from sqlalchemy import select
from app.main import app, SessionLocal, User, hash_pw
c = TestClient(app)
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 100

def tok(e): return {"Authorization": "Bearer " + c.post("/auth/login", json={"email": e, "password": "password123"}).json()["access_token"]}

def setup_module():
    with SessionLocal() as db:
        if not db.scalar(select(User).where(User.email == "root@pb.com")):
            db.add(User(email="root@pb.com", name="R", pw_hash=hash_pw("password123"), role="superadmin")); db.commit()
    for s in ("luna", "mar"):
        assert c.post("/clubs", headers=tok("root@pb.com"), json={"slug": s, "name": s, "admin_email": f"a@{s}.com", "admin_password": "password123"}).status_code == 201

def test_foto_pista_y_logo():
    a = tok("a@luna.com"); cid = c.post("/courts", headers=a, json={"name": "Central"}).json()["id"]
    r = c.put(f"/courts/{cid}/photo", headers={**a, "Content-Type": "image/png"}, content=PNG)
    assert r.status_code == 200
    assert c.get(r.json()["photo"]).content == PNG
    assert [x for x in c.get("/courts", headers=a).json() if x["id"] == cid][0]["photo"] == r.json()["photo"]
    assert c.put("/club/logo", headers=a, content=PNG).status_code == 200
    assert c.get("/me", headers=a).json()["club"]["logo"].startswith("/media/")

def test_rechazos():
    a, m = tok("a@luna.com"), tok("a@mar.com"); cid = c.post("/courts", headers=a, json={"name": "Dos"}).json()["id"]
    assert c.put(f"/courts/{cid}/photo", headers=a, content=b"<script>alert(1)</script>").status_code == 415
    assert c.put(f"/courts/{cid}/photo", headers=a, content=PNG + b"0" * 2_000_000).status_code == 413
    assert c.put(f"/courts/{cid}/photo", headers=m, content=PNG).status_code == 404  # otro club
    assert c.put(f"/courts/{cid}/photo", content=PNG).status_code in (401, 403)
