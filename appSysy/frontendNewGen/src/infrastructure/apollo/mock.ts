// ponytail: datos de ejemplo; se reemplazan por el API de Apollo / backend cuando se conecte.
export type EstadoCorreo = 'sin-enviar' | 'enviado' | 'abierto' | 'respondio' | 'rebotado';

export interface Prospecto { id: string; nombre: string; empresa: string; cargo: string; correo: string; estado: EstadoCorreo; ultimo: string }
export interface Campana { id: string; nombre: string; plantilla: string; prospectos: number; enviados: number; abiertos: number; respuestas: number; estado: 'borrador' | 'activa' | 'completada' }
export interface Respuesta { id: string; de: string; empresa: string; asunto: string; extracto: string; fecha: string; tono: 'interesado' | 'neutral' | 'no-interesado' }
export interface Proyecto { id: string; cliente: string; proyecto: string; etapa: 'prospecto' | 'cotizacion' | 'negociacion' | 'ganado'; monto: number; cobrado: number }

export const ETIQUETA_ESTADO: Record<EstadoCorreo, string> = { 'sin-enviar': 'Sin enviar', enviado: 'Enviado', abierto: 'Abierto', respondio: 'Respondió', rebotado: 'Rebotado' };

export const PROSPECTOS: Prospecto[] = [
  { id: 'p1', nombre: 'Laura Méndez', empresa: 'Banco Regional', cargo: 'Directora de TI', correo: 'lmendez@bancoregional.mx', estado: 'respondio', ultimo: 'Hoy' },
  { id: 'p2', nombre: 'Carlos Ruiz', empresa: 'Telecom Norte', cargo: 'Gerente de Infraestructura', correo: 'cruiz@telecomnorte.mx', estado: 'abierto', ultimo: 'Ayer' },
  { id: 'p3', nombre: 'Ana Torres', empresa: 'Grupo Logístico MX', cargo: 'COO', correo: 'atorres@glmx.com', estado: 'enviado', ultimo: 'Hace 2 días' },
  { id: 'p4', nombre: 'Jorge Salinas', empresa: 'Hospital Ángeles Sur', cargo: 'Jefe de Mantenimiento', correo: 'jsalinas@hasur.mx', estado: 'rebotado', ultimo: 'Hace 3 días' },
  { id: 'p5', nombre: 'Mariana Ortiz', empresa: 'Fintech Andina', cargo: 'CTO', correo: 'mortiz@fintechandina.com', estado: 'sin-enviar', ultimo: '—' },
  { id: 'p6', nombre: 'Luis Herrera', empresa: 'Universidad del Valle', cargo: 'Director de Operaciones', correo: 'lherrera@uvalle.edu.mx', estado: 'sin-enviar', ultimo: '—' },
];

export const CAMPANAS: Campana[] = [
  { id: 'c1', nombre: 'Data Center · Banca', plantilla: 'Intro Data Center', prospectos: 120, enviados: 120, abiertos: 71, respuestas: 14, estado: 'activa' },
  { id: 'c2', nombre: 'UPS y respaldo · Salud', plantilla: 'Respaldo eléctrico', prospectos: 80, enviados: 80, abiertos: 44, respuestas: 6, estado: 'completada' },
  { id: 'c3', nombre: 'Cableado estructurado · Telecom', plantilla: 'Telecom y redes', prospectos: 60, enviados: 0, abiertos: 0, respuestas: 0, estado: 'borrador' },
];

export const RESPUESTAS: Respuesta[] = [
  { id: 'r1', de: 'Laura Méndez', empresa: 'Banco Regional', asunto: 'Re: Infraestructura crítica para su Data Center', extracto: 'Nos interesa una auditoría técnica, ¿podemos agendar el jueves?', fecha: 'Hoy 10:12', tono: 'interesado' },
  { id: 'r2', de: 'Pedro Aguilar', empresa: 'Clínica Santa Fe', asunto: 'Re: Respaldo eléctrico y UPS', extracto: 'Por ahora ya tenemos proveedor, lo revisamos el próximo año.', fecha: 'Ayer', tono: 'neutral' },
  { id: 'r3', de: 'Rosa Vega', empresa: 'Seguros Atlas', asunto: 'Re: Infraestructura crítica para su Data Center', extracto: 'Favor de no volver a contactarnos.', fecha: 'Hace 2 días', tono: 'no-interesado' },
];

export const PROYECTOS: Proyecto[] = [
  { id: 'y1', cliente: 'Banco Regional', proyecto: 'Auditoría técnica Data Center', etapa: 'cotizacion', monto: 480000, cobrado: 0 },
  { id: 'y2', cliente: 'Telecom Norte', proyecto: 'Cableado estructurado sede', etapa: 'negociacion', monto: 920000, cobrado: 0 },
  { id: 'y3', cliente: 'Clínica Santa Fe', proyecto: 'UPS y planta de emergencia', etapa: 'ganado', monto: 1350000, cobrado: 675000 },
  { id: 'y4', cliente: 'Grupo Logístico MX', proyecto: 'Climatización de precisión', etapa: 'prospecto', monto: 0, cobrado: 0 },
];

export const ETAPAS: Proyecto['etapa'][] = ['prospecto', 'cotizacion', 'negociacion', 'ganado'];
