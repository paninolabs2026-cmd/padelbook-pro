# Publicar la demo online · PADELBOOK PRO

La demo es **un solo contenedor** (web + API + datos de ejemplo). Cuentas de acceso con 1 clic en la pantalla de login
(contraseña común `Demo1234!`): `jugador@demo.pro`, `recepcion@demo.pro`, `admin@demo.pro`, `root@demo.pro` (superadmin).

## Opción A · Render (gratis, la más rápida)
1. Sube esta carpeta a un repositorio de GitHub.
2. En render.com → **New → Blueprint** → elige el repositorio. Lee `render.yaml` y crea el servicio.
3. Cuando termine (3-5 min) tendrás una URL `https://padelbook-pro-demo.onrender.com`.
   El plan gratis duerme tras 15 min sin uso (el primer acceso tarda ~30 s) y **los datos vuelven al estado inicial en cada reinicio**: ideal para demo.

## Opción B · Railway / Fly.io / cualquier host con Docker
Apunta al `Dockerfile` de la raíz (usa la variable `PORT` si el host la define).

## Probar en local
```bash
docker build -t padelbook-demo . && docker run --rm -p 8000:8000 padelbook-demo
# http://localhost:8000   ·   documentación del API: http://localhost:8000/docs
```

## Importante
- Es una **demo**: las credenciales son públicas. Para producción usa `docker-compose.yml` (PostgreSQL), con `JWT_SECRET` y `SUPERADMIN_PASSWORD` propios y sin `DEMO_MODE`.
- Tailwind y las fuentes se cargan desde CDN, por lo que la web necesita conexión a internet en el navegador.
- Stripe no está activo en la demo (métodos de pago: en el club y bono).
