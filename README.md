# FinTrack

Gestor de finanzas personales: registra tus ingresos y gastos, clasíficalos por categoría y consulta un resumen mensual con desglose por categoría. Incluye importación de movimientos desde CSV y exportación a CSV y PDF.

- Backend: FastAPI, SQLAlchemy 2, JWT (PyJWT), PostgreSQL en producción y SQLite en desarrollo.
- Frontend: React, TypeScript, Vite y Tailwind CSS.

## Demo

Cuenta de demostración en el despliegue de Render:

- Usuario: `admin`
- Contraseña: `admin123`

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
| `SECRET_KEY` | Clave para firmar tokens JWT | `dev-secret-change-me` |
| `ADMIN_USERNAME` | Usuario administrador inicial | `admin` |
| `ADMIN_PASSWORD` | Contraseña del usuario administrador | `admin123` |
| `TOKEN_EXPIRE_MINUTES` | Expiración del token | `1440` |
| `CORS_ORIGINS` | Orígenes permitidos (CSV separados por coma) | `*` |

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
| GET | `/api/categories` | Lista categorías |
| POST | `/api/categories` | Crea categoría |
| DELETE | `/api/categories/{id}` | Elimina categoría |
| GET | `/api/transactions` | Lista transacciones (`year`, `month`, `kind`, `category_id`) |
| POST | `/api/transactions` | Crea transacción |
| PATCH | `/api/transactions/{id}` | Edita transacción |
| DELETE | `/api/transactions/{id}` | Elimina transacción |
| GET | `/api/transactions/{id}` | Detalle de una transacción |
| GET | `/api/summary?year=&month=` | Resumen del mes (ingresos, gastos, balance, por categoría) |
| GET | `/api/export/csv?year=&month=` | Exporta el mes a CSV |
| GET | `/api/export/pdf?year=&month=` | Exporta el mes a PDF |
| POST | `/api/import/csv` | Importa movimientos (`multipart/form-data`, campo `file`) |

Doc interactiva en `/docs` una vez desplegado.

## Despliegue en Render

1. Sube este repositorio a GitHub.
2. En Render: **New > Blueprint**, selecciona el repositorio y conecta la instancia de GitHub.
3. Render crea automáticamente los servicios `fintrack-jma-api`, `fintrack-jma-web` y la base de datos
   PostgreSQL `fintrack-db` a partir de `render.yaml`.
4. Cuando el despliegue termine:

   - API: `https://fintrack-jma-api.onrender.com/docs`
   - App: `https://fintrack-jma-web.onrender.com`

La base de datos gratuita de Render expira tras 30 días y el primer arranque en frío tarda
entre 30 y 60 segundos.