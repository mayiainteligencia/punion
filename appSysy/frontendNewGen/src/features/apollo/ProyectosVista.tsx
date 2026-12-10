import { fmtMXN, fmtMXNCorto } from '../../domain/comun/formato';
import { ETAPAS, PROYECTOS } from '../../infrastructure/apollo/mock';
import { BentoItem } from '../../ui/layouts/BentoGrid';
import { Aviso, Card, DataTable } from '../../ui/widgets';
import { Progreso } from '../../ui/charts/charts';
import { Kpis } from './comun';
import type { VistaProps } from './registro';

export function ProyectosVista({ subId }: VistaProps) {
  const total = PROYECTOS.reduce((s, p) => s + p.monto, 0);
  const cobrado = PROYECTOS.reduce((s, p) => s + p.cobrado, 0);

  if (subId === 'cotizaciones') return (
    <BentoItem size="full">
      <Card titulo="Cotizaciones" flush>
        <DataTable keyOf={p => p.id} vacio="Sin cotizaciones." filas={PROYECTOS.filter(p => p.monto > 0)} columnas={[
          { titulo: 'Cliente', render: p => <b>{p.cliente}</b> },
          { titulo: 'Proyecto', render: p => p.proyecto },
          { titulo: 'Etapa', render: p => p.etapa },
          { titulo: 'Monto', derecha: true, render: p => fmtMXN(p.monto) },
        ]} />
      </Card>
    </BentoItem>
  );

  if (subId === 'cobranza') return (
    <>
      <Kpis items={[
        { etiqueta: 'Contratado', valor: fmtMXNCorto(PROYECTOS.filter(p => p.etapa === 'ganado').reduce((s, p) => s + p.monto, 0)) },
        { etiqueta: 'Cobrado', valor: fmtMXNCorto(cobrado) },
        { etiqueta: 'Por cobrar', valor: fmtMXNCorto(PROYECTOS.filter(p => p.etapa === 'ganado').reduce((s, p) => s + p.monto - p.cobrado, 0)) },
        { etiqueta: 'Proyectos ganados', valor: String(PROYECTOS.filter(p => p.etapa === 'ganado').length) },
      ]} />
      <BentoItem size="full">
        <Card titulo="Avance de cobro" flush>
          <DataTable keyOf={p => p.id} vacio="Sin proyectos ganados." filas={PROYECTOS.filter(p => p.etapa === 'ganado')} columnas={[
            { titulo: 'Cliente', render: p => <b>{p.cliente}</b> },
            { titulo: 'Proyecto', render: p => p.proyecto },
            { titulo: 'Cobrado', derecha: true, render: p => `${fmtMXN(p.cobrado)} / ${fmtMXN(p.monto)}` },
            { titulo: 'Avance', render: p => <Progreso valor={p.cobrado} total={p.monto} /> },
          ]} />
        </Card>
      </BentoItem>
    </>
  );

  return (
    <>
      <Kpis items={ETAPAS.map(e => ({ etiqueta: e, valor: String(PROYECTOS.filter(p => p.etapa === e).length), sub: fmtMXNCorto(PROYECTOS.filter(p => p.etapa === e).reduce((s, p) => s + p.monto, 0)) }))} />
      <BentoItem size="full">
        <Card titulo="Proyectos" flush>
          <DataTable keyOf={p => p.id} filas={PROYECTOS} columnas={[
            { titulo: 'Cliente', render: p => <b>{p.cliente}</b> },
            { titulo: 'Proyecto', render: p => p.proyecto },
            { titulo: 'Etapa', render: p => p.etapa },
            { titulo: 'Monto', derecha: true, render: p => (p.monto ? fmtMXN(p.monto) : '—') },
          ]} />
        </Card>
      </BentoItem>
      <BentoItem size="bar"><Aviso>Total en pipeline: {fmtMXN(total)}. Datos de ejemplo hasta conectar el API.</Aviso></BentoItem>
    </>
  );
}
