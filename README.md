# Power Union · Prospección Apollo

Lee exportaciones de contactos de Apollo (CSV/XLSX), envía campañas de correo y da seguimiento
a respuestas, rebotes y bajas.

- `backend/` — API FastAPI + SQLite (importar, plantillas, campañas, envío SMTP/Graph, sync de inbox, reportes .xlsx).
- `appSysy/frontendNewGen/` — interfaz React + Vite.
- `dataEx/` — archivos de ejemplo de Apollo para probar.

## Cómo correr

```bash
# 1) Backend (puerto 8000)
cd backend
python3 -m venv .venv && source .venv/bin/activate   # solo la primera vez
pip install -r requirements.txt                      # solo la primera vez
cp .env.example .env                                 # solo la primera vez; revisa DRY_RUN / TEST_RECIPIENT
uvicorn app.main:app --port 8000

# 2) Frontend (puerto 5173) — el proxy manda /api/* al backend
cd appSysy/frontendNewGen
npm install                                          # solo la primera vez
npm run dev
```

Abre http://localhost:5173

## Modos de envío (`backend/.env`)
| Modo | Configuración | Qué pasa |
|---|---|---|
| simulado | `DRY_RUN=true` | No sale ningún correo |
| prueba | `DRY_RUN=false` + `TEST_RECIPIENT=tu@correo` | Todo va a tu correo (máx. 3) |
| real | `DRY_RUN=false` y `TEST_RECIPIENT` vacío | Se envía a los prospectos |

## Tests
```bash
cd backend && .venv/bin/python -m pytest -q
cd appSysy/frontendNewGen && npm test
```
