# FinTrack

Gestor de finanzas personales: registra tus ingresos y gastos, clasíficalos por categoría y consulta un resumen mensual con desglose por categoría. Incluye importación de movimientos desde CSV y exportación a CSV y PDF.

- Backend: FastAPI, SQLAlchemy 2, JWT (PyJWT), PostgreSQL en producción y SQLite en desarrollo.
- Frontend: React, TypeScript, Vite y Tailwind CSS.
- Monedización: modelo **freemium** (plan gratis + suscripción Premium vía Stripe) con publicidad opcional para usuarios gratuitos.
- PWA: instalable en móvil sin pasar por las stores.

## Demo

El despliegue de Render usa una **cuenta administradora** cuya contraseña debes definir tú en las variables de entorno (`ADMIN_PASSWORD`). No hay contraseñas por defecto en producción. También puedes crear una cuenta propia desde **Registrarme**: cada usuario tiene sus categorías y movimientos aislados.

## Modelo de negocio (freemium)

| Plan | Gratis | Premium (Stripe) |
| --- | --- | --- |
| Transacciones/mes | 50 | Ilimitadas |
| Categorías | 5 | Ilimitadas |
| Historial | últimos 3 meses | Completo |
| Export CSV/PDF | No | Sí |
| Publicidad | Sí (opcional) | No |
| Precio | $0 | $3/mes o $25/año |

## Scripts de desarrollo

Backend:

```bash
cd backend
python -m venv .venv && .venv\Scripts\activate        # Windows (pwsh)
pip install -r requirements.txt
cp .env.example .env
python -m uvicorn app.main:app --reload --port 8001   # API en http://127.0.0.1:8001/docs
```

Frontend:

```bash
cd frontend
npm install
npm run dev          # http://localhost:5174 proxied a /api
```

Tests del backend:

```bash
cd backend
.venv\Scripts\python -m pytest -q
```

## Variables de entorno (backend)

| Variable | Descripción | Default |
| --- | --- | --- |
| `DATABASE_URL` | Cadena de conexión a la base de datos | `sqlite:///./fintrack.db` |
| `SECRET_KEY` | Clave para firmar tokens JWT | `dev-secret-change-me` (¡cámbiala en prod!) |
| `ADMIN_USERNAME` | Usuario administrador inicial | `admin` |
| `ADMIN_PASSWORD` | Contraseña del administrador (obligatoria en producción) | (vacía) |
| `TOKEN_EXPIRE_MINUTES` | Expiración del token | `1440` |
| `CORS_ORIGINS` | Orígenes permitidos (CSV separados por coma) | localhost |
| `ENVIRONMENT` | `development` o `production` | `development` |
| `LOGIN_RATE_LIMIT` | Límite de intentos de login | `20/minute` |
| `REGISTER_RATE_LIMIT` | Límite de registros | `10/hour` |
| `APP_URL` | URL pública de la app (para redirecciones de Stripe) | localhost |
| `STRIPE_SECRET_KEY` | Clave secreta de Stripe | (vacía) |
| `STRIPE_WEBHOOK_SECRET` | Firma del webhook de Stripe | (vacía) |
| `STRIPE_PRICE_ID_MONTHLY` | ID del precio mensual en Stripe | (vacía) |
| `STRIPE_PRICE_ID_YEARLY` | ID del precio anual en Stripe | (vacía) |

Frontend (variables `VITE_*`):

| Variable | Descripción |
| --- | --- |
| `VITE_API_BASE` | URL base de la API |
| `VITE_AD_CLIENT` | ID de cliente de Google AdSense (opcional) |
| `VITE_AD_SLOT` | ID del slot de AdSense (opcional) |

## Importación CSV

El importador acepta comas o puntos y comas como separadores y tolera encabezados con espacios
o acentos. Columnas aceptadas: `fecha`, `descripcion`, `monto` y opcionalmente `categoria`, `tipo`
(`ingreso`/`gasto`). Los montos negativos se tratan como gastos y las categorías nuevas se crean
automáticamente. Ver `backend/samples/ejemplo.csv`.

## API

Toda la API está bajo `/api`. Autenticación: `Authorization: Bearer <token>`.

| Método | Ruta | Descripción |
| --- | --- | --- |
| POST | `/api/auth/login` | Inicia sesión y devuelve un token |
| POST | `/api/auth/register` | Crea una cuenta |
| GET | `/api/me` | Datos del usuario actual (incluye `is_premium`) |
| GET | `/api/categories` | Lista categorías |
| POST | `/api/categories` | Crea categoría |
| DELETE | `/api/categories/{id}` | Elimina categoría |
| GET | `/api/transactions` | Lista transacciones (`year`, `month`, `kind`, `category_id`) |
| POST | `/api/transactions` | Crea transacción |
| PATCH | `/api/transactions/{id}` | Edita transacción |
| DELETE | `/api/transactions/{id}` | Elimina transacción |
| GET | `/api/transactions/{id}` | Detalle de una transacción |
| GET | `/api/summary?year=&month=` | Resumen del mes (ingresos, gastos, balance, por categoría) |
| GET | `/api/export/csv?year=&month=` | Exporta el mes a CSV (Premium) |
| GET | `/api/export/pdf?year=&month=` | Exporta el mes a PDF (Premium) |
| POST | `/api/import/csv` | Importa movimientos (`multipart/form-data`, campo `file`) |
| POST | `/api/billing/checkout` | Crea sesión de pago Stripe | 
| GET | `/api/billing/status` | Estado de la suscripción |
| POST | `/api/billing/webhook` | Webhook de Stripe (firmado) |

Doc interactiva en `/docs` una vez desplegado.

## Puesta en produccion (Stripe + publicidad)

1. **Stripe**: crea una cuenta, genera las claves en *Developers*, crea dos *Precios* (mensual y anual, modo suscripción) y copia sus IDs.
2. Agrega las variables `STRIPE_SECRET_KEY`, `STRIPE_PRICE_ID_MONTHLY`, `STRIPE_PRICE_ID_YEARLY` al servicio **fintrack-jma-api** en Render.
3. **Webhook**: en Stripe, agrega un endpoint webhook para `checkout.session.completed`, `customer.subscription.updated` y `customer.subscription.deleted` apuntando a `https://fintrack-jma-api.onrender.com/api/billing/webhook`. Copia el *Signing secret* en `STRIPE_WEBHOOK_SECRET`.
4. **Publicidad (opcional)**: solicita una cuenta de AdSense. Cuando la aprueben, agrega `VITE_AD_CLIENT` y `VITE_AD_SLOT` al servicio **fintrack-jma-web** y redespliega.

## Despliegue en Render

1. Sube este repositorio a GitHub.
2. En Render: **New > Blueprint**, selecciona el repositorio y conecta la instancia de GitHub.
3. Render crea los servicios `fintrack-jma-api` y `fintrack-jma-web` a partir de `render.yaml`.
   El blueprint **no** provisiona una base de datos: Render solo permite una Postgres free por
   workspace. FinTrack puede **reutilizar esa misma base**, aislando sus tablas en el esquema `fintrack`.
4. Configura la base de datos del API:
   - Si hay otro servicio con Postgres (ej. NoteSync), copia su `DATABASE_URL` y pégalo en el
     **fintrack-jma-api** > *Environment* como `DATABASE_URL`, y redepliega.
   - **Importante para monetizar:** considera contratar un [Postgres dedicado de pago](https://render.com/docs/databases)
     (a partir de ~$7/mes). El plan free expira a los 30 días y los datos de usuarios que pagan
     no deben vivir en una BD efímera/compartida.
5. Define `ADMIN_PASSWORD` (no la dejes vacía) en el servicio API.
6. Cuando el despliegue termine:

   - API: `https://fintrack-jma-api.onrender.com/docs`
   - App: `https://fintrack-jma-web.onrender.com`

La base de datos gratuita de Render expira tras 30 días y el primer arranque en frío tarda entre
30 y 60 segundos. Para una app productiva que cobra, se recomienda una base dedicada y, si el
tráfico lo amerita, pasar el servicio web de plan free a pago.

## Seguridad

- Contraseñas con PBKDF2-HMAC-SHA256 (120.000 iteraciones) y salt aleatorio.
- Tokens JWT firmados, expiración configurable y aislamiento de datos por usuario verificado por tests.
- Rate limiting en login/registro (habilitado en producción) contra fuerza bruta.
- Headers de seguridad (nosniff, X-Frame-Options, etc.) aplicados por middleware.
- Logging estructurado de eventos de seguridad (login, registro, webhooks).
- Validación de entrada con Pydantic v2.
