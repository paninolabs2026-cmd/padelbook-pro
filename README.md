# PADELBOOK PRO
**Desarrollado por Panino Labs** · v1.0.0

Plataforma multiclub para reservar pistas de pádel y gestionar el club: reservas sin solapes, partidas abiertas, lista de espera, bonos, tarifas por franja, pagos con Stripe, calendario, estadísticas, auditoría y RGPD.

## Arranque rápido

**Windows:** doble clic en `INICIAR.bat` (abre backend, frontend y el navegador). Cambia las claves del archivo antes de usarlo fuera de tu equipo.

**Docker (API + PostgreSQL):**
```bash
JWT_SECRET=una-clave-larga SUPERADMIN_PASSWORD=otra-clave docker compose up --build
```
API y documentación en http://localhost:8000/docs. Las fotos y logos se guardan en el volumen `uploads`.

**Frontend:** `cd frontend && npm install && npm run dev` → http://localhost:5173 (`VITE_API` para otra URL del API).
Producción: `npm run build` y servir `frontend/dist` con una regla de «fallback a index.html» (necesaria para `/club/<slug>`).

Variables en `.env.example`. Para Stripe (solo claves de prueba): `STRIPE_SECRET_KEY=sk_test_...` y `STRIPE_WEBHOOK_SECRET=whsec_...`.

## Qué incluye

| Área | Funcionalidad |
|---|---|
| Multiclub | Aislamiento por club, planes con límite de pistas, activar/desactivar clubes, superadmin que entra a gestionar cualquier club |
| Roles | Superadmin, administrador, recepción y jugador, con permisos separados |
| Reservas | Huecos de 60/90/120 min, validación de horario y solapes (más restricción `EXCLUDE` en PostgreSQL), cancelación |
| Partidas abiertas | El jugador abre su reserva a otros, con nivel y nota; se apuntan hasta completar 4; coste por jugador |
| Lista de espera | En un hueco ocupado el jugador se anota y la app le avisa en cuanto se libera, con reserva en un toque |
| Economía | Tarifas por franja (L-V, fin de semana, por pista), bonos de horas o reservas con caducidad y devolución al cancelar, métodos de pago por club, Stripe Checkout + webhook firmado |
| Calendario | Vista diaria por pista con cobro y cancelación desde la propia reserva |
| Equipo | El administrador crea y desactiva personal de recepción |
| Portal público | `/club/<slug>`: pistas, fotos, horario y tarifas, con acceso directo al registro |
| Auditoría | Registro de toda acción que modifica datos (quién, qué, cuándo, resultado); nunca se guardan cuerpos ni contraseñas |
| RGPD | Descarga de datos personales, eliminación de cuenta con anonimización y cancelación de reservas futuras, aviso de privacidad |
| Marca | Firma «Desarrollado por Panino Labs» en la interfaz, el portal, la API (`/about`, cabecera `X-Powered-By`) y la documentación |

## Pruebas
```bash
cd backend && pip install -r requirements.txt && python -m pytest -q    # 19 tests
cd frontend && npm run build                                            # tsc + vite
```

## Migraciones (Alembic)
```bash
cd backend
alembic upgrade head                      # base nueva o ya existente (el baseline es idempotente)
alembic revision --autogenerate -m "..."  # para cambios futuros del esquema
```
La aplicación sigue creando tablas y columnas al arrancar; Alembic es el camino para los cambios nuevos.

## Antes de salir a producción
- Define `JWT_SECRET`, `SUPERADMIN_PASSWORD` y `CORS_ORIGINS` propios, y sirve todo bajo HTTPS.
- El límite de intentos de login vive en memoria: con varias réplicas del API, muévelo a Redis.
- Tailwind se carga por CDN en `frontend/index.html`; compílalo con PostCSS para producción.
- El aviso de privacidad es un texto orientativo: cada club debe revisarlo con su asesoría legal.
- Los avisos de la lista de espera son dentro de la app; el envío de correos queda como ampliación.
