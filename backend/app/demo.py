"""Datos de demostración · PADELBOOK PRO (Panino Labs). Solo se cargan con DEMO_MODE=1 y es idempotente."""
import datetime as dt
from sqlalchemy import select
from . import main as m

PASS = "Demo1234!"

def seed() -> None:
    with m.SessionLocal() as db:
        if db.scalar(select(m.Club).where(m.Club.slug == "neon-padel")):
            return
        club = m.Club(slug="neon-padel", name="Neon Padel Club", plan="professional", open_hour=9, close_hour=23, payment_methods="onsite,bono")
        db.add(club); db.flush()
        h = m.hash_pw(PASS)
        def user(email, name, role):
            u = m.User(club_id=club.id, email=email, name=name, pw_hash=h, role=role); db.add(u); return u
        user("admin@demo.pro", "Admin Neon", "club_admin"); user("recepcion@demo.pro", "Lucía Recepción", "receptionist")
        players = [user("jugador@demo.pro", "Álex Romero", "player")] + [
            user(f"{n.lower()}@demo.pro", f"{n} {a}", "player") for n, a in
            [("Marta", "Gil"), ("Sergio", "Ruiz"), ("Carla", "Vega"), ("Nico", "Prado"), ("Irene", "Lara"), ("Dani", "Ortega")]]
        courts = [m.Court(club_id=club.id, name=n, covered=c, price_cents_hour=p) for n, c, p in
                  [("Pista Central", True, 2200), ("Pista Neon", True, 2000), ("Pista 3", False, 1600), ("Pista 4", False, 1600)]]
        db.add_all(courts)
        db.add_all([m.PriceRule(club_id=club.id, name="Valle de mañana", start_hour=9, end_hour=14, day_type="weekday", price_cents_hour=1400),
                    m.PriceRule(club_id=club.id, name="Hora punta", start_hour=18, end_hour=22, day_type="weekday", price_cents_hour=2600),
                    m.PriceRule(club_id=club.id, name="Fin de semana", start_hour=9, end_hour=22, day_type="weekend", price_cents_hour=2400)])
        db.flush()
        today = dt.datetime.combine(dt.date.today(), dt.time())
        # (día, pista, hora, minutos, jugador, pagada)
        plan = [(0, 0, 10, 90, 1, True), (0, 0, 18, 90, 2, False), (0, 1, 19.5, 90, 3, False), (0, 2, 11, 60, 4, True), (0, 3, 20, 90, 5, False),
                (1, 0, 18, 90, 1, False), (1, 1, 18, 90, 6, False), (1, 2, 19.5, 90, 2, False), (1, 3, 10, 60, 3, False),
                (2, 0, 17.5, 90, 4, False), (2, 1, 20, 90, 5, False), (2, 2, 9.5, 90, 6, False), (3, 0, 19, 90, 3, False), (3, 3, 18, 90, 1, False)]
        made = {}
        for d, ci, hr, mins, pi, paid in plan:
            s = today + dt.timedelta(days=d, hours=hr); c = courts[ci]
            b = m.Booking(club_id=club.id, court_id=c.id, user_id=players[pi].id, start_at=s, end_at=s + dt.timedelta(minutes=mins),
                          price_cents=m.price_for(db, c, s, mins), pay_method="onsite", paid=paid)
            db.add(b); db.flush(); made[(d, ci, hr)] = b
        # partidas abiertas: (reserva, organizador, nivel, nota, otros jugadores)
        for key, org, lvl, note, others in [((1, 1, 18), 6, "intermediate", "Buscamos pareja para jugar, buen rollo", [2]),
                                            ((2, 0, 17.5), 4, "advanced", "Partido competitivo, 4.0+", [1, 5, 3]),
                                            ((3, 0, 19), 3, "all", "Abierto a todos, ¡venid!", [])]:
            b = made[key]; om = m.OpenMatch(club_id=club.id, booking_id=b.id, creator_id=players[org].id, level=lvl, notes=note)
            db.add(om); db.flush()
            db.add_all([m.MatchPlayer(match_id=om.id, user_id=players[i].id) for i in [org] + others])
        db.add(m.Bono(club_id=club.id, user_id=players[0].id, kind="hours", balance=600, expires_at=dt.datetime.utcnow() + dt.timedelta(days=90)))
        db.commit()
