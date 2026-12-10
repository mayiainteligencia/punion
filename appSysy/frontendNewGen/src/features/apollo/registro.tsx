import type { ComponentType } from 'react';
import { ConfiguracionVista } from './ConfiguracionVista';
import { CorreosVista } from './CorreosVista';
import { ProspeccionVista } from './ProspeccionVista';
import { ProyectosVista } from './ProyectosVista';
import { ReportesVista } from './ReportesVista';
import { ResumenVista } from './ResumenVista';
import { SeguimientoVista } from './SeguimientoVista';

export interface VistaProps { subId: string; onNavegar: (destino: string) => void }

/** id de sección → vista. Sección nueva = una línea aquí + su entrada en domain/navegacion. */
export const VISTAS: Record<string, ComponentType<VistaProps>> = {
  resumen: ResumenVista, prospeccion: ProspeccionVista, correos: CorreosVista,
  seguimiento: SeguimientoVista, proyectos: ProyectosVista, reportes: ReportesVista,
  configuracion: ConfiguracionVista,
};
