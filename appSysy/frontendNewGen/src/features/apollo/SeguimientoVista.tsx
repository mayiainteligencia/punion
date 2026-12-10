import { useCallback, useEffect, useState } from 'react';
import { FileText, Megaphone, RefreshCw, Reply } from 'lucide-react';
import { api, type ActividadApi, type ProspectoApi, type Tono } from '../../infrastructure/apollo/api';
import { BentoItem } from '../../ui/layouts/BentoGrid';
import { BarList } from '../../ui/charts/charts';
import { Aviso, Boton, Card, DataTable, Etiqueta, Select, useToast } from '../../ui/widgets';
import { Kpis } from './comun';
import './SeguimientoVista.css';
import type { VistaProps } from './registro';

const TIPO = { sent: 'Enviado', reply: 'Respondió', bounce: 'Rebotó' } as const;
const fecha = (iso: string) => new Date(iso).toLocaleString('es-MX', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' });

export function SeguimientoVista({ subId }: VistaProps) {
  const toast = useToast();
  const [actividad, setActividad] = useState<ActividadApi[]>([]);
  const [prospectos, setProspectos] = useState<ProspectoApi[]>([]);
  const [error, setError] = useState('');
  const [sincronizando, setSincronizando] = useState(false);

  const cargar = useCallback(() => {
    Promise.all([api.actividad(), api.prospectos()])
      .then(([a, p]) => { setActividad(a); setProspectos(p); setError(''); })
      .catch(e => setError(e.message));
  }, []);
  useEffect(cargar, [cargar]);

  const sincronizar = async () => {
    setSincronizando(true);
    try {
      const r = await api.sincronizar();
      toast({ titulo: 'Bandeja sincronizada', msg: `${r.replies} respuestas · ${r.bounces} rebotes · ${r.ignored} sin asociar` });
      cargar();
    } catch (e) { setError(e instanceof Error ? e.message : 'No se pudo sincronizar'); }
    finally { setSincronizando(false); }
  };

  const cambiarTono = async (id: number, tono: Tono) => {
    try { await api.marcarTono(id, tono); cargar(); } catch (e) { setError(e instanceof Error ? e.message : 'No se pudo guardar'); }
  };

  const cuenta = (s: ProspectoApi['status']) => prospectos.filter(p => p.status === s).length;
  const enviados = prospectos.filter(p => p.status !== 'nuevo' && p.status !== 'descartado').length;
  const botonSync = <Boton disabled={sincronizando} onClick={sincronizar}><RefreshCw size={14} /> {sincronizando ? 'Sincronizando…' : 'Sincronizar'}</Boton>;
  const errorBar = error && <BentoItem size="bar"><Aviso tipo="alerta">{error}</Aviso></BentoItem>;

  if (subId === 'estado') return (
    <>
      <Kpis items={[
        { etiqueta: 'Enviados', valor: String(enviados) },
        { etiqueta: 'Respondieron', valor: String(cuenta('respondio') + cuenta('no_interesado')) },
        { etiqueta: 'Rebotados', valor: String(cuenta('rebotado')) },
        { etiqueta: 'Sin respuesta', valor: String(cuenta('enviado')) },
      ]} />
      {errorBar}
      <BentoItem size="lg">
        <Card titulo="Embudo de envíos">
          <BarList items={[
            { label: 'Enviados', valor: enviados }, { label: 'Respondieron', valor: cuenta('respondio') + cuenta('no_interesado') },
            { label: 'No interesados', valor: cuenta('no_interesado') }, { label: 'Rebotados', valor: cuenta('rebotado') },
          ]} />
        </Card>
      </BentoItem>
      <BentoItem size="lg">
        <Card titulo="Actividad reciente" derecha={botonSync} flush>
          <DataTable keyOf={a => `${a.type}${a.id}`} vacio="Sin actividad todavía." filas={actividad} columnas={[
            { titulo: 'Prospecto', render: a => <><b>{a.name}</b><br />{a.company}</> },
            { titulo: 'Evento', render: a => <Etiqueta tono={a.type === 'reply' ? 'ok' : a.type === 'bounce' ? 'alerta' : 'importado'}>{TIPO[a.type]}</Etiqueta> },
            { titulo: 'Cuándo', render: a => fecha(a.occurred_at) },
          ]} />
        </Card>
      </BentoItem>
    </>
  );

  const respuestas = actividad.filter(a => a.type === 'reply');
  return (
    <>
      {errorBar}
      <BentoItem size="huge">
        <Card titulo={`Respuestas recibidas (${respuestas.length})`} derecha={botonSync}>
          {respuestas.length === 0 && <Aviso>Aún no hay respuestas. Pulsa Sincronizar para leer tu bandeja.</Aviso>}
          <div className="resp">
            {respuestas.map(r => (
              <article key={r.id} className="resp__item">
                <header className="resp__head">
                  <div>
                    <b>{r.name}</b>
                    <span>{[r.title, r.company].filter(Boolean).join(' · ')}</span>
                    <small>{r.email}</small>
                  </div>
                  <time>{fecha(r.occurred_at)}</time>
                </header>
                <p className="resp__quote">{r.snippet || '(sin texto)'}</p>
                <footer className="resp__ctx">
                  <span title="Correo nuestro al que contestó"><Reply size={13} /> {r.sent_subject ? `Contestó a «${r.sent_subject}»` : 'Contestó a un correo nuestro'}{r.sent_at && ` · enviado ${fecha(r.sent_at)}`}</span>
                  {r.campaign_name && <span title="Campaña"><Megaphone size={13} /> {r.campaign_name}</span>}
                  {r.source_file && <span title="De dónde salió el contacto"><FileText size={13} /> {r.source_file}</span>}
                  <Select value={r.tone ?? ''} onChange={e => cambiarTono(r.id, e.target.value as Tono)} aria-label="Tono de la respuesta">
                    <option value="" disabled>Clasificar…</option>
                    <option value="interesado">Interesado</option><option value="neutral">Neutral</option><option value="no_interesado">No interesado</option>
                  </Select>
                </footer>
              </article>
            ))}
          </div>
        </Card>
      </BentoItem>
    </>
  );
}
