import { useEffect, useMemo, useState } from 'react';
import { Clock, Download, Eye, FileSpreadsheet, MessageSquareCheck, Search } from 'lucide-react';
import { api, type EstadoProspecto, type ProspectoApi, type ReporteSlug } from '../../infrastructure/apollo/api';
import { BentoItem } from '../../ui/layouts/BentoGrid';
import { Aviso, Ayuda, Card, DataTable, Etiqueta } from '../../ui/widgets';
import type { VistaProps } from './registro';
import './ReportesVista.css';

const ESTADO_LABEL: Record<EstadoProspecto, string> = {
  nuevo: 'Sin enviar',
  enviado: 'Enviado',
  respondio: 'Respondió',
  rebotado: 'Rebotado',
  no_interesado: 'No interesado',
  descartado: 'Descartado',
};

const ESTADO_TONO: Record<EstadoProspecto, 'ok' | 'alerta' | 'pend' | 'importado' | 'simulado'> = {
  nuevo: 'simulado',
  enviado: 'importado',
  respondio: 'ok',
  rebotado: 'alerta',
  no_interesado: 'pend',
  descartado: 'alerta',
};

const REPORTES: {
  slug: ReporteSlug;
  titulo: string;
  desc: string;
  variante: 'ok' | 'warn' | 'base';
  icono: typeof Download;
  filtrar: (p: ProspectoApi) => boolean;
}[] = [
  {
    slug: 'respondieron',
    titulo: 'Quién contestó',
    desc: 'Contactos que respondieron, con fecha, tono y extracto del mensaje.',
    variante: 'ok',
    icono: MessageSquareCheck,
    filtrar: p => p.status === 'respondio' || p.status === 'no_interesado',
  },
  {
    slug: 'sin-respuesta',
    titulo: 'Sin respuesta',
    desc: 'Correos enviados pendientes de respuesta y direcciones que rebotaron.',
    variante: 'warn',
    icono: Clock,
    filtrar: p => p.status === 'enviado' || p.status === 'rebotado',
  },
  {
    slug: 'completo',
    titulo: 'Reporte completo',
    desc: 'Libro Excel con las 3 hojas y el historial de todos los prospectos.',
    variante: 'base',
    icono: FileSpreadsheet,
    filtrar: () => true,
  },
];

export function ReportesVista(_: VistaProps) {
  const [ps, setPs] = useState<ProspectoApi[]>([]);
  const [activo, setActivo] = useState<ReporteSlug>('completo');
  const [q, setQ] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    api.prospectos().then(setPs).catch(e => setError(e.message));
  }, []);

  const repActual = REPORTES.find(r => r.slug === activo) ?? REPORTES[2];

  const filas = useMemo(() => {
    const base = ps.filter(repActual.filtrar);
    const term = q.trim().toLowerCase();
    if (!term) return base;
    return base.filter(p =>
      `${p.first_name} ${p.last_name} ${p.company} ${p.email ?? ''} ${p.title}`.toLowerCase().includes(term),
    );
  }, [ps, repActual, q]);

  return (
    <>
      {error && <BentoItem size="bar"><Aviso tipo="alerta">{error}</Aviso></BentoItem>}

      {REPORTES.map(r => {
        const Icono = r.icono;
        const n = ps.filter(r.filtrar).length;
        const esActivo = activo === r.slug;
        return (
          <BentoItem key={r.slug} size="md">
            <Card
              titulo={r.titulo}
              derecha={
                <Ayuda
                  titulo={r.titulo}
                  texto={r.slug === 'respondieron'
                    ? 'Descarga un Excel enfocado en los contactos que ya contestaron, con su tono y mensaje. Ideal para pasar a ventas.'
                    : r.slug === 'sin-respuesta'
                      ? 'Descarga los contactos a los que ya se les envió correo pero aún no responden (y los rebotados) para darles seguimiento.'
                      : 'Descarga el libro completo con 3 pestañas: Respondieron, Sin respuesta y Completo.'}
                />
              }
            >
              <div className="rep-card">
                <div className="rep-card__top">
                  <span className={`rep-card__icon ${r.variante === 'ok' ? 'rep-card__icon--ok' : r.variante === 'warn' ? 'rep-card__icon--warn' : ''}`}>
                    <Icono size={20} />
                  </span>
                  <div className="rep-card__count">
                    <strong>{n}</strong>
                    <span>{n === 1 ? 'contacto' : 'contactos'}</span>
                  </div>
                </div>

                <p className="rep-card__desc">{r.desc}</p>

                <div className="rep-card__actions">
                  <a
                    className="rep-btn rep-btn--primary"
                    href={api.urlReporte(r.slug)}
                    download
                    aria-disabled={n === 0}
                  >
                    <Download size={15} /> Descargar .xlsx
                  </a>
                  <button
                    type="button"
                    className={`rep-btn rep-btn--ghost ${esActivo ? 'rep-btn--active' : ''}`}
                    onClick={() => setActivo(r.slug)}
                    title="Filtrar la tabla inferior con este reporte"
                  >
                    <Eye size={15} /> {esActivo ? 'Viendo' : 'Vista previa'}
                  </button>
                </div>
              </div>
            </Card>
          </BentoItem>
        );
      })}

      <BentoItem size="huge">
        <Card
          titulo={`Vista previa · ${repActual.titulo} (${filas.length})`}
          derecha={
            <div className="rep-toolbar">
              <label className="rep-search">
                <Search size={14} />
                <input
                  value={q}
                  onChange={e => setQ(e.target.value)}
                  placeholder="Buscar nombre, empresa o correo…"
                  aria-label="Buscar en la vista previa"
                />
              </label>
            </div>
          }
          flush
        >
          <DataTable
            keyOf={p => String(p.id)}
            vacio={q ? 'Ningún contacto coincide con la búsqueda.' : 'Sin contactos en este reporte todavía.'}
            filas={filas}
            columnas={[
              {
                titulo: 'Contacto',
                render: p => (
                  <>
                    <b>{`${p.first_name} ${p.last_name}`.trim() || 'Sin nombre'}</b>
                    {p.title && <span className="rep-cell-sub">{p.title}</span>}
                  </>
                ),
              },
              {
                titulo: 'Empresa',
                render: p => (
                  <>
                    <span>{p.company || '—'}</span>
                    {p.country && <span className="rep-cell-sub">{p.country}</span>}
                  </>
                ),
              },
              {
                titulo: 'Correo',
                render: p => <span style={{ fontSize: 13 }}>{p.email || '—'}</span>,
              },
              {
                titulo: 'Estado',
                render: p => <Etiqueta tono={ESTADO_TONO[p.status]}>{ESTADO_LABEL[p.status]}</Etiqueta>,
              },
            ]}
          />
        </Card>
      </BentoItem>
    </>
  );
}
