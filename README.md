# Power Union · Prospección Apollo

Lee exportaciones de contactos de Apollo (CSV/XLSX), envía campañas de correo (por **Outlook / Microsoft 365** o **Gmail / SMTP**) y da seguimiento a respuestas, rebotes y bajas.

- `backend/` — API FastAPI + SQLite (acceso único con contraseña, configuración cifrada en BD, importar, plantillas, campañas, envío Outlook Graph / SMTP, sync de inbox, reportes `.xlsx`).
- `appSysy/frontendNewGen/` — interfaz React + Vite.
- `dataEx/` — archivos de ejemplo de Apollo para probar.

## Cómo correr

```bash
# 1) Backend (puerto 8000)
cd backend
python3 -m venv .venv && source .venv/bin/activate   # solo la primera vez
pip install -r requirements.txt                      # solo la primera vez
uvicorn app.main:app --port 8000

# 2) Frontend (puerto 5173) — el proxy manda /api/* al backend
cd appSysy/frontendNewGen
npm install                                          # solo la primera vez
npm run dev
```

Abre http://localhost:5173

## Primer uso
1. La primera vez la app te pedirá crear la **cuenta única de administrador** (nombre, correo y contraseña).
2. Entra a **Configuración → Cuenta de correo** para elegir:
   - **Outlook / Microsoft 365:** pega el `Tenant ID` y `Client ID` (y `Client Secret` si aplica) de Microsoft Entra ID y haz clic en **Conectar con Microsoft**.
   - **Gmail:** ingresa tu correo y una contraseña de aplicación de Google.
   - **Otro SMTP / IMAP:** configura tu servidor SMTP/IMAP.
3. Usa **Probar conexión** y ajusta el modo de envío (**Simulado / Prueba / Real**), límites, firma y logo en **Configuración → Envío y firma**.

## Si se olvida la contraseña de administrador
Desde la computadora donde corre el backend:
```bash
cd backend
.venv/bin/python -m app.infrastructure.reset_admin
```
Al recargar el navegador podrás crear una nueva contraseña.

## Tests
```bash
cd backend && .venv/bin/python -m pytest -q
cd appSysy/frontendNewGen && npm run build
```
