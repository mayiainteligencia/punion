import { norm } from '../comun/texto';

export interface SubSeccion { id: string; titulo: string }
export type IconoSeccion = 'inicio' | 'importar' | 'correos' | 'seguimiento' | 'proyectos' | 'reportes' | 'configuracion';
export interface Seccion { id: string; titulo: string; alias: string[]; icono: IconoSeccion; subsecciones: SubSeccion[] }
/** Cualquier lugar al que se puede navegar: una sección ('correos') o una subsección ('correos:plantillas'). */
export interface Destino { id: string; titulo: string; alias: string[] }

const sub = (id: string, titulo: string): SubSeccion => ({ id, titulo });

export const SECCIONES: Seccion[] = [
  { id: 'resumen', titulo: 'Resumen', alias: ['inicio', 'dashboard', 'kpis'], icono: 'inicio', subsecciones: [] },
  { id: 'prospeccion', titulo: 'Prospección', alias: ['apollo', 'excel', 'importar', 'contactos', 'leads'], icono: 'importar',
    subsecciones: [sub('importar', 'Importar de Apollo'), sub('prospectos', 'Prospectos')] },
  { id: 'correos', titulo: 'Correos', alias: ['envio', 'campanas', 'plantillas', 'mailing'], icono: 'correos',
    subsecciones: [sub('campanas', 'Campañas'), sub('plantillas', 'Plantillas')] },
  { id: 'seguimiento', titulo: 'Seguimiento', alias: ['respuestas', 'bandeja', 'actividad'], icono: 'seguimiento',
    subsecciones: [sub('respuestas', 'Respuestas'), sub('estado', 'Estado de envíos')] },
  { id: 'proyectos', titulo: 'Proyectos', alias: ['cotizacion', 'cobranza', 'pipeline', 'cobro'], icono: 'proyectos',
    subsecciones: [sub('pipeline', 'Pipeline'), sub('cotizaciones', 'Cotizaciones'), sub('cobranza', 'Cobranza')] },
  { id: 'reportes', titulo: 'Reportes', alias: ['descargar', 'exportar', 'excel'], icono: 'reportes', subsecciones: [] },
  { id: 'configuracion', titulo: 'Configuración', alias: ['ajustes', 'outlook', 'gmail', 'correo', 'smtp', 'firma', 'clave', 'password'], icono: 'configuracion',
    subsecciones: [sub('correo', 'Cuenta de correo'), sub('envio', 'Envío y firma'), sub('seguridad', 'Seguridad')] },
];

/** Secciones + subsecciones aplanadas, para el buscador. */
export const destinosDe = (secciones: Seccion[]): Destino[] =>
  secciones.flatMap(s => [
    { id: s.id, titulo: s.titulo, alias: s.alias },
    ...s.subsecciones.map(x => ({ id: `${s.id}:${x.id}`, titulo: `${x.titulo} · ${s.titulo}`, alias: [] as string[] })),
  ]);

/** Coincidencia por título o alias, sin acentos ni mayúsculas. */
export function buscarDestino(destinos: Destino[], q: string): Destino[] {
  const t = norm(q).trim();
  if (!t) return [];
  return destinos.filter(s => [s.titulo, ...s.alias].some(a => norm(a).includes(t)));
}
