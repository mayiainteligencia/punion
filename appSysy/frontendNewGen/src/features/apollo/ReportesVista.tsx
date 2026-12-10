import { useEffect, useState } from 'react';
import { Download } from 'lucide-react';
import { api, type ProspectoApi, type ReporteSlug } from '../../infrastructure/apollo/api';
import { BentoItem } from '../../ui/layouts/BentoGrid';
import { Aviso, Card, DataTable, Etiqueta } from '../../ui/widgets';
import type { VistaProps } from './registro';

const DESCARGAS: { slug: ReporteSlug; titulo: string; texto: string; cuenta: (p: ProspectoApi[]) => number }[] = [
  { slug: 'respondieron', titulo: 'Quién contestó', texto: 'Respuestas con su tono y mensaje.', cuenta: ps => ps.filter(p => p.status === 'respondio' || p.status === 'no_interesado').length },
  { slug: 'sin-respuesta', titulo: 'Quién no ha contestado', texto: 'Enviados sin respuesta y rebotados.', cuenta: ps => ps.filter(p => p.status === 'enviado' || p.status === 'rebotado').length },
  { slug: 'completo', titulo: 'Reporte completo', texto: 'Todos los prospectos y su estado.', cuenta: ps => ps.length },
];

export function ReportesVista(_: VistaProps) {
  const [ps, setPs] = useState<ProspectoApi[]>([]);
  const [error, setError] = useState('');
  useEffect(() => { api.prospectos().then(setPs).catch(e => setError(e.message)); }, []);

  return (
    <>
      {error && <BentoItem size="bar"><Aviso tipo="alerta">{error}</Aviso></BentoItem>}
      {DESCARGAS.map(d => (
        <BentoItem key={d.slug} size="md">
          <Card titulo={d.titulo}>
            <p style={{ fontSize: 13, marginBottom: 12 }}>{d.texto} <b>{d.cuenta(ps)}</b> filas.</p>
            {/* un solo libro .xlsx con las 3 hojas; abre en la hoja elegida */}
            <a className="w-btn" href={api.urlReporte(d.slug)} download><Download size={16} /> Descargar Excel</a>
          </Card>
        </BentoItem>
      ))}
      <BentoItem size="huge">
        <Card titulo="Vista previa (completo)" flush>
          <DataTable keyOf={p => String(p.id)} vacio="Sin prospectos todavía." filas={ps} columnas={[
            { titulo: 'Nombre', render: p => <b>{`${p.first_name} ${p.last_name}`.trim()}</b> },
            { titulo: 'Empresa', render: p => p.company },
            { titulo: 'Estado', render: p => <Etiqueta tono={p.status === 'respondio' ? 'ok' : p.status === 'rebotado' || p.status === 'descartado' ? 'alerta' : 'simulado'}>{p.status}</Etiqueta> },
          ]} />
        </Card>
      </BentoItem>
    </>
  );
}
