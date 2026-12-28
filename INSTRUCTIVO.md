# Instructivo de uso · Power Union Prospección

Herramienta para **importar contactos de Apollo, enviar campañas de correo y dar seguimiento a respuestas**. Todo se hace desde el navegador.

## 1. Entrar

1. Abre la dirección que te compartieron.
2. Inicia sesión con el **correo y contraseña** que te asignaron. No hay registro: solo entran los usuarios autorizados (máx. 2: *Soporte* y *Cliente*).
3. La sesión se cierra sola tras **20 minutos sin actividad**. Si te saca, vuelve a entrar.
4. Cambia tu contraseña la primera vez: **Configuración → Seguridad → Cambiar mi contraseña** (mín. 8 caracteres).

> Cada usuario ve **solo sus propios datos** (prospectos, plantillas, campañas y correo conectado).

## 2. Flujo recomendado (de principio a fin)

### Paso 1 · Conectar tu cuenta de correo (una sola vez)
**Configuración → Cuenta de correo**. Elige:
- **Outlook / Microsoft 365:** pega Tenant ID y Client ID (y Client Secret si aplica) → **Conectar con Microsoft** e inicia sesión.
- **Gmail:** tu correo + una **contraseña de aplicación** de Google (Cuenta de Google → Seguridad → Verificación en dos pasos → Contraseñas de aplicaciones). No es tu contraseña normal.
- **Otro SMTP/IMAP:** datos de tu servidor.

Pulsa **Probar conexión** para confirmar que funciona.

### Paso 2 · Firma y modo de envío
**Configuración → Envío y firma**:
- **Firma:** nombre, cargo, teléfono, sitio web y logo (PNG/JPG). Se agrega solo al final de cada correo, con el aviso *"Si no deseas recibir más correos, responde BAJA"*.
- **Modo de envío** (empieza siempre en Simulado):

| Modo | Qué hace |
|---|---|
| **Simulado** | No sale ningún correo. Solo para ver cómo funciona. |
| **Prueba** | Todo se manda a *un solo correo de prueba* (máx. 3). Sirve para ver cómo llega el diseño. |
| **Real** | Envía a los prospectos de verdad. **No se puede deshacer.** |

- **Límite diario** (por defecto 50) y **pausa entre correos** (30 s): protegen la reputación de tu correo. Si la campaña supera el límite, el resto sale los días siguientes.
- **Revisar bandeja cada N minutos** (0 = manual).

Guarda con **Guardar ajustes**.

### Paso 3 · Importar prospectos
**Prospección → Importar de Apollo** → **Seleccionar archivo** (Excel o CSV exportado de Apollo).
- Se importan solo contactos **con correo verificado**. Se omiten los que no tienen correo, no verificado, descalificados o duplicados; el resultado te dice cuántos y por qué.
- **Prospectos** muestra la lista. Los marcados *catch-all* pueden rebotar.
- Puedes eliminar prospectos, borrar los descartados o borrar una importación completa (papelera).

### Paso 4 · Crear una plantilla
**Correos → Plantillas → Nueva**:
- **Tipo:** *Primer contacto* o *Seguimiento*.
- **Asunto y cuerpo:** puedes usar `{nombre}`, `{empresa}` y `{cargo}` (botones "+ variable"); se reemplazan por los datos de cada contacto.
- **No escribas tu firma:** se añade automáticamente.
- **Imágenes y PDF:** adjúntalos en la misma ventana. Las imágenes se ven dentro del correo (después del texto, antes de la firma) y los PDF van como archivo adjunto. Máximo 3 MB en total.

### Paso 5 · Crear la campaña (borrador)
**Correos → Campañas → Nueva**: nombre, plantilla y **archivo de prospectos** (solo entran los *enviables*: con correo verificado y aún no contactados).

Usa **Vista previa** para ver cada correo tal como llegará. Ahí mismo puedes **Enviarme una prueba a…** tu propio correo.

### Paso 6 · Enviar
Botón **Enviar** → revisa la lista de destinatarios y el aviso del modo activo → **Sí, enviar**.
- En modo Real el envío corre en segundo plano y verás el avance en la tabla (*enviando → enviada*). Puedes seguir usando la app.
- Si se detiene por el límite diario, usa **Continuar** al día siguiente.

> **Antes del primer envío real:** prueba en *Simulado*, luego en *Prueba* con tu propio correo, revisa el diseño y solo entonces cambia a *Real*.

### Paso 7 · Seguimiento
**Seguimiento** (también hay campana de notificaciones arriba):
- **Sincronizar bandeja:** lee tu buzón y detecta **respuestas, rebotes y solicitudes de BAJA**. Si pones una frecuencia en Configuración, se hace sola.
- **Respuestas:** muestra quién contestó, de qué campaña/lista, a qué correo, el texto limpio y el tono. Quien responde **BAJA** pasa a *No interesado* y no se le vuelve a escribir.
- **Estado de envíos:** embudo y actividad reciente.

### Paso 8 · Reportes
**Reportes** → descarga en Excel:
- **Quién contestó** · **Sin respuesta** (enviados pendientes + rebotados) · **Reporte completo** (3 hojas con todo el historial).

**Resumen** (inicio) muestra los totales y gráficas.

## 3. Estados de un prospecto
`Sin enviar` → `Enviado` → `Respondió` / `Rebotado` / `No interesado` (pidió BAJA) · `Descartado` (no se puede enviar).

## 4. Buenas prácticas
- No pases del límite diario sugerido; correos masivos de golpe arriesgan que te marquen como spam.
- Revisa la vista previa siempre antes de enviar.
- Respeta las bajas: nunca re-importes a quien pidió BAJA (si lo eliminas y reimportas, vuelve a quedar enviable).
- Gmail: usa contraseña de aplicación, no la normal.

## 5. Problemas frecuentes
| Síntoma | Qué hacer |
|---|---|
| "Correo o contraseña incorrectos" | Revisa los datos. Tras 8 intentos fallidos hay que esperar unos 5 min. |
| Me saca de la sesión | Es normal a los 20 min sin actividad; vuelve a entrar. |
| *Probar conexión* falla con Gmail | Usa contraseña de aplicación (16 letras) y verificación en 2 pasos activa. |
| No puedo enviar | Debe existir plantilla + archivo importado con prospectos *enviables* y cuenta de correo conectada. |
| No aparecen respuestas | Pulsa **Sincronizar bandeja**. |
| Olvidé mi contraseña | Pídele a Soporte que la restablezca. |

## 6. Nota
La sección **Proyectos** (pipeline/cotizaciones/cobranza) usa **datos de ejemplo**; aún no está conectada a datos reales.
