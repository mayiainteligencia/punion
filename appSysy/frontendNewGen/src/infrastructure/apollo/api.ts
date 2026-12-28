// Cliente tipado del backend (contrato = backend/app/interfaces/api/schemas.py).
export type EstadoProspecto = 'nuevo' | 'enviado' | 'respondio' | 'rebotado' | 'no_interesado' | 'descartado';

export interface ProspectoApi {
  id: number; email: string | null; first_name: string; last_name: string; title: string; company: string;
  country: string; city: string; department: string; list_name: string; catch_all: boolean;
  status: EstadoProspecto; discard_reason: string; source_file: string;
}
export interface ImportacionApi {
  id: number; filename: string; size: number; rows_total: number; rows_imported: number; rows_skipped: number;
  skipped_reasons: Record<string, number>; imported_at: string;
}
export interface ResultadoImport { file: string; rows_total: number; imported: number; skipped: number; reasons: Record<string, number> }

export type TipoPlantilla = 'primer_contacto' | 'seguimiento';
export interface PlantillaIn { name: string; kind: TipoPlantilla; subject: string; body: string }
export interface ArchivoApi { id: number; filename: string; size: number }
export interface PlantillaApi extends PlantillaIn { id: number; files: ArchivoApi[] }
export interface CampanaApi { id: number; name: string; template_id: number; status: 'borrador' | 'enviando' | 'enviada'; created_at: string; sent_at: string | null; prospects: number }
export interface VistaPreviaApi { prospect_id: number; to: string; subject: string; body: string; html: string; attachments: string[] }

export type ModoEnvio = 'simulado' | 'prueba' | 'real';
export type ProveedorCorreo = 'none' | 'outlook_graph' | 'gmail_smtp' | 'smtp';
export interface AjustesApi {
  mode: ModoEnvio; test_recipient: string; per_day: number; delay_seconds: number; sync_minutes: number;
  sender_name: string; sender_title: string; sender_phone: string; company_url: string; has_logo: boolean;
  mail_provider: ProveedorCorreo; smtp_user: string; has_smtp_password: boolean; smtp_host: string; smtp_port: number; imap_host: string;
  azure_tenant_id: string; azure_client_id: string; has_azure_secret: boolean;
  microsoft_connected: boolean; microsoft_account: string; active_account: string;
}
export interface AjustesUpdateIn {
  mode?: ModoEnvio; test_recipient?: string; per_day?: number; delay_seconds?: number; sync_minutes?: number;
  sender_name?: string; sender_title?: string; sender_phone?: string; company_url?: string;
  mail_provider?: ProveedorCorreo; smtp_user?: string; smtp_password?: string; smtp_host?: string; smtp_port?: number; imap_host?: string;
  azure_tenant_id?: string; azure_client_id?: string; azure_client_secret?: string;
}
export interface DestinatarioApi { prospect_id: number; name: string; email: string; company: string; catch_all: boolean }
export interface EnvioApi { mode: ModoEnvio; started: boolean; sent: number; remaining: number; stopped: string; preview: { to: string; subject: string }[] }

export type Tono = 'interesado' | 'neutral' | 'no_interesado';
export interface ActividadApi { id: number; prospect_id: number; name: string; company: string; email: string; type: 'sent' | 'reply' | 'bounce'; snippet: string; tone: Tono | null; campaign_id: number | null; occurred_at: string;
  title: string; source_file: string; campaign_name: string; sent_subject: string; sent_at: string | null }
export interface SyncApi { checked: number; replies: number; bounces: number; ignored: number }

export interface ResumenApi {
  kpis: { prospects: number; enviables: number; enviados: number; respondieron: number; rebotados: number; interesados: number; tasa_respuesta: number; tasa_rebote: number };
  estados: { estado: string; n: number }[];
  campanas: { name: string; enviados: number; respuestas: number }[];
}
export type ReporteSlug = 'respondieron' | 'sin-respuesta' | 'completo';

export type RolUsuario = 'soporte' | 'cliente';
export interface AuthUserApi { id: number; email: string; name: string; role: RolUsuario }
export interface AuthStatusApi { configured: boolean; authenticated: boolean; user: AuthUserApi | null }
export interface UsuariosAutorizadosApi { max_users: number; users: AuthUserApi[] }

let onUnauthorized: (() => void) | null = null;
export const setOnUnauthorized = (fn: (() => void) | null) => { onUnauthorized = fn; };

const json = (method: string, body: unknown): RequestInit => ({ method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

async function req<T>(url: string, init?: RequestInit): Promise<T> {
  const r = await fetch(`/api${url}`, { credentials: 'same-origin', ...init }).catch(() => {
    throw new Error('No hay conexión con el servidor. ¿Está corriendo el backend?');
  });
  if (r.status === 401 && !url.startsWith('/auth/')) {
    onUnauthorized?.();
  }
  if (!r.ok) {
    const body = await r.json().catch(() => null);
    if (r.status >= 500 && !body?.detail) {
      throw new Error('No hay conexión con el backend en el puerto 8000. Verifica que uvicorn esté corriendo.');
    }
    throw new Error(body?.detail ?? `Error ${r.status}`);
  }
  return r.json();
}

const del = (url: string) => req<{ deleted: number }>(url, { method: 'DELETE' });

export const api = {
  // auth
  authStatus: () => req<AuthStatusApi>('/auth/status'),
  authSetup: (body: { name: string; email: string; password: string }) => req<AuthUserApi>('/auth/setup', json('POST', body)),
  authLogin: (body: { email: string; password: string }) => req<AuthUserApi>('/auth/login', json('POST', body)),
  authLogout: () => req<{ ok: boolean }>('/auth/logout', { method: 'POST' }),
  cambiarPassword: (current_password: string, new_password: string) => req<{ ok: boolean }>('/auth/password', json('POST', { current_password, new_password })),
  usuariosAutorizados: () => req<UsuariosAutorizadosApi>('/auth/users'),
  agregarUsuario: (body: { name: string; email: string; password: string; role: RolUsuario }) => req<AuthUserApi>('/auth/users', json('POST', body)),
  quitarUsuario: (id: number) => del(`/auth/users/${id}`),

  // ajustes y correo
  ajustes: () => req<AjustesApi>('/settings'),
  guardarAjustes: (body: AjustesUpdateIn) => req<AjustesApi>('/settings', json('PUT', body)),
  subirLogo: (f: File) => { const fd = new FormData(); fd.append('file', f); return req<{ ok: boolean }>('/settings/logo', { method: 'POST', body: fd }); },
  quitarLogo: () => req<{ ok: boolean }>('/settings/logo', { method: 'DELETE' }),
  probarCorreo: (to = '') => req<{ ok: boolean; detail: string }>('/mail/test', json('POST', { to })),
  desconectarCorreo: () => req<AjustesApi>('/mail/disconnect', { method: 'POST' }),
  iniciarMicrosoft: (redirect_uri: string) => req<{ auth_uri: string }>('/mail/microsoft/start', json('POST', { redirect_uri })),

  // prospección, campañas y seguimiento
  eliminarPlantilla: (id: number) => del(`/templates/${id}`),
  eliminarCampana: (id: number) => del(`/campaigns/${id}`),
  eliminarProspecto: (id: number, force = false) => del(`/prospects/${id}${force ? '?force=true' : ''}`),
  eliminarDescartados: () => del('/prospects?status=descartado'),
  eliminarImportacion: (id: number, conProspectos: boolean) => del(`/imports/${id}?with_prospects=${conProspectos}`),
  enviarPrueba: (id: number, to: string) => req<{ mode: ModoEnvio; subject: string; to: string }>(`/campaigns/${id}/test-send`, json('POST', { to })),
  resumen: () => req<ResumenApi>('/dashboard'),
  urlReporte: (slug: ReporteSlug) => `/api/reports/${slug}.xlsx`,
  sincronizar: () => req<SyncApi>('/tracking/sync', { method: 'POST' }),
  respuestas: () => req<ActividadApi[]>('/tracking/replies'),
  actividad: (background = false) => req<ActividadApi[]>('/tracking/activity', background ? { headers: { 'X-Background-Poll': '1' } } : undefined),
  marcarTono: (id: number, tone: Tono) => req<ActividadApi>(`/tracking/replies/${id}`, { ...json('PATCH', { tone }) }),
  destinatarios: (id: number) => req<DestinatarioApi[]>(`/campaigns/${id}/recipients`),
  enviar: (id: number) => req<EnvioApi>(`/campaigns/${id}/send`, json('POST', { confirm: true })),
  plantillas: () => req<PlantillaApi[]>('/templates'),
  crearPlantilla: (t: PlantillaIn) => req<PlantillaApi>('/templates', json('POST', t)),
  editarPlantilla: (id: number, t: PlantillaIn) => req<PlantillaApi>(`/templates/${id}`, json('PUT', t)),
  subirArchivo: (id: number, f: File) => { const fd = new FormData(); fd.append('file', f); return req<PlantillaApi>(`/templates/${id}/files`, { method: 'POST', body: fd }); },
  quitarArchivo: (id: number, fileId: number) => del(`/templates/${id}/files/${fileId}`),
  campanas: () => req<CampanaApi[]>('/campaigns'),
  crearCampana: (c: { name: string; template_id: number; prospect_ids: number[] }) => req<CampanaApi>('/campaigns', json('POST', c)),
  vistaPrevia: (id: number) => req<VistaPreviaApi[]>(`/campaigns/${id}/preview?limit=5`),
  prospectos: () => req<ProspectoApi[]>('/prospects'),
  importaciones: () => req<ImportacionApi[]>('/imports'),
  importar: (f: File) => { const fd = new FormData(); fd.append('file', f); return req<ResultadoImport>('/imports', { method: 'POST', body: fd }); },
};
