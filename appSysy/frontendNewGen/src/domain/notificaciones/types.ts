export interface Notificacion {
  id: number;
  tipo: 'urgente' | 'alerta' | 'exito' | 'info';
  titulo: string;
  mensaje: string;
  tiempo: string;
  leida: boolean;
  /** Destino de navegación al abrirla (p. ej. 'seguimiento:respuestas'). */
  destino?: string;
}
