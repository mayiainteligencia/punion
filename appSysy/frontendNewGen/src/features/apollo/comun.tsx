import { ETIQUETA_ESTADO, type EstadoCorreo } from '../../infrastructure/apollo/mock';
import { Etiqueta } from '../../ui/widgets';
import { BentoItem } from '../../ui/layouts/BentoGrid';
import { KpiCard } from '../../ui/widgets';
import type { ReactNode } from 'react';

const TONO: Record<EstadoCorreo, 'ok' | 'alerta' | 'pend' | 'importado' | 'simulado'> = {
  'sin-enviar': 'simulado', enviado: 'importado', abierto: 'pend', respondio: 'ok', rebotado: 'alerta',
};
export const EstadoTag = ({ estado }: { estado: EstadoCorreo }) => <Etiqueta tono={TONO[estado]}>{ETIQUETA_ESTADO[estado]}</Etiqueta>;

export const Kpis = ({ items }: { items: { etiqueta: string; valor: string; sub?: string; icono?: ReactNode }[] }) => (
  <>{items.map(i => <BentoItem key={i.etiqueta} size="kpi"><KpiCard {...i} /></BentoItem>)}</>
);

export const pct = (a: number, b: number) => (b ? `${Math.round((a / b) * 100)}%` : '—');
