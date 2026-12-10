import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle, Clock, FileText, Inbox, MailCheck, Megaphone, MessageSquare,
  MinusCircle, RefreshCw, Reply, Search, Send, ThumbsDown, ThumbsUp,
} from 'lucide-react';
import { api, type ActividadApi, type ProspectoApi, type Tono } from '../../infrastructure/apollo/api';
import { BentoItem } from '../../ui/layouts/BentoGrid';
import { BarList } from '../../ui/charts/charts';
import { Aviso, Ayuda, Boton, Card, DataTable, Etiqueta, useToast } from '../../ui/widgets';
import { Kpis } from './comun';
import './SeguimientoVista.css';
import type { VistaProps } from './registro';

const TIPO = { sent: 'Enviado', reply: 'Respondió', bounce: 'Rebotó' } as const;
const fecha = (iso: string) => new Date(iso).toLocaleString('es-MX', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' });
const iniciales = (nombre: string) => nombre.split(/\s+/).filter(Boolean).slice(0, 2).map(p => p[0]).join('') || '?';

type FiltroTono = 'todas' | 'sin_clasificar' | Tono;
type FiltroEvento = 'todo' | 'sent' | 'reply' | 'bounce';

const TONOS: { id: Tono; label: string; icono: typeof ThumbsUp }[] = [
  { id: 'interesado', label: 'Interesado', icono: ThumbsUp },
  { id: 'neutral', label: 'Neutral', icono: MinusCircle },
  { id: 'no_interesado', label: 'No interesado', icono: ThumbsDown },
];

export function SeguimientoVista({ subId }: VistaProps) {
  const toast = useToast();
  const [actividad, setActividad] = useState<ActividadApi[]>([]);
  const [prospectos, setProspectos] = useState<ProspectoApi[]>([]);
  const [error, setError] = useState('');
  const [sincronizando, setSincronizando] = useState(false);
  const [filtroTono, setFiltroTono] = useState<FiltroTono>('todas');
  const [filtroEvento, setFiltroEvento] = useState<FiltroEvento>('todo');
  const [q, setQ] = useState('');

  const cargar = useCallback(() => {
    Promise.all([api.actividad(), api.prospectos()])
      .then(([a, p]) => { setActividad(a); setProspectos(p); setError(''); })
      .catch(e => setError(e.message));
  }, []);
  useEffect(cargar, [cargar]);

  const sincronizar = async () => {
    setSincronizando(true);
    setError('');
    try {
      const r = await api.sincronizar();
      toast({ titulo: 'Bandeja sincronizada', msg: `${r.replies} respuestas · ${r.bounces} rebotes · ${r.ignored} sin asociar` });
      cargar();
    } catch (e) { setError(e instanceof Error ? e.message : 'No se pudo sincronizar'); }
    finally { setSincronizando(false); }
  };

  const cambiarTono = async (id: number, tono: Tono) => {
    try {
      await api.marcarTono(id, tono);
      toast({ titulo: 'Tono actualizado', msg: TONOS.find(t => t.id === tono)?.label ?? tono });
      cargar();
    } catch (e) { setError(e instanceof Error ? e.message : 'No se pudo guardar'); }
  };

  const cuenta = (s: ProspectoApi['status']) => prospectos.filter(p => p.status === s).length;
  const contactados = prospectos.filter(p => p.status !== 'nuevo' && p.status !== 'descartado').length;
  const totalResp = cuenta('respondio') + cuenta('no_interesado');
  const pct = (n: number) => (contactados ? `${Math.round((100 * n) / contactados)}%` : '0%');

  const botonSync = (
    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
      <Ayuda
        titulo="Sincronizar bandeja"
        texto="Lee los correos nuevos de tu Outlook o Gmail conectado, detecta respuestas, rebotes y solicitudes de BAJA, y actualiza los estados automáticamente."
      />
      <Boton disabled={sincronizando} onClick={sincronizar}>
        <RefreshCw size={14} className={sincronizando ? 'seg-spin' : ''} />
        {sincronizando ? 'Sincronizando…' : 'Sincronizar bandeja'}
      </Boton>
    </span>
  );
  const errorBar = error && <BentoItem size="bar"><Aviso tipo="alerta">{error}</Aviso></BentoItem>;

  const actividadFiltrada = useMemo(() => {
    if (filtroEvento === 'todo') return actividad;
    return actividad.filter(a => a.type === filtroEvento);
  }, [actividad, filtroEvento]);

  if (subId === 'estado') return (
    <>
      <Kpis items={[
        { etiqueta: 'Contactados', valor: String(contactados), sub: 'Correos enviados', icono: <Send size={16} /> },
        { etiqueta: 'Respondieron', valor: String(totalResp), sub: `${pct(totalResp)} tasa de respuesta`, icono: <MailCheck size={16} /> },
        { etiqueta: 'Rebotados', valor: String(cuenta('rebotado')), sub: `${pct(cuenta('rebotado'))} rebote`, icono: <AlertTriangle size={16} /> },
        { etiqueta: 'Sin respuesta', valor: String(cuenta('enviado')), sub: 'En espera', icono: <Clock size={16} /> },
      ]} />
      {errorBar}
      <BentoItem size="lg">
        <Card titulo="Embudo de envíos">
          <BarList items={[
            { label: 'Enviados', valor: contactados },
            { label: 'Respondieron', valor: totalResp },
            { label: 'Sin respuesta', valor: cuenta('enviado') },
            { label: 'No interesados', valor: cuenta('no_interesado') },
            { label: 'Rebotados', valor: cuenta('rebotado') },
          ]} />
        </Card>
      </BentoItem>
      <BentoItem size="lg">
        <Card titulo={`Actividad reciente (${actividadFiltrada.length})`} derecha={botonSync} flush>
          <div style={{ padding: '12px 16px 0' }}>
            <div className="seg-pills">
              {([
                ['todo', 'Todo', actividad.length],
                ['sent', 'Enviados', actividad.filter(a => a.type === 'sent').length],
                ['reply', 'Respuestas', actividad.filter(a => a.type === 'reply').length],
                ['bounce', 'Rebotes', actividad.filter(a => a.type === 'bounce').length],
              ] as const).map(([id, label, n]) => (
                <button
                  key={id}
                  type="button"
                  className={`seg-pill ${filtroEvento === id ? 'seg-pill--on' : ''}`}
                  onClick={() => setFiltroEvento(id)}
                >
                  {label} <span className="seg-pill__n">{n}</span>
                </button>
              ))}
            </div>
          </div>
          <DataTable
            keyOf={a => `${a.type}${a.id}`}
            vacio="Sin actividad en esta categoría todavía."
            filas={actividadFiltrada}
            columnas={[
              {
                titulo: 'Prospecto',
                render: a => (
                  <>
                    <b>{a.name}</b>
                    <span className="seg-act-sub">{a.company || a.email}</span>
                  </>
                ),
              },
              {
                titulo: 'Evento',
                render: a => (
                  <>
                    <Etiqueta tono={a.type === 'reply' ? 'ok' : a.type === 'bounce' ? 'alerta' : 'importado'}>{TIPO[a.type]}</Etiqueta>
                    {(a.campaign_name || a.snippet) && <span className="seg-act-sub">{a.campaign_name || a.snippet}</span>}
                  </>
                ),
              },
              { titulo: 'Cuándo', derecha: true, render: a => <span style={{ whiteSpace: 'nowrap', fontSize: 12.5 }}>{fecha(a.occurred_at)}</span> },
            ]}
          />
        </Card>
      </BentoItem>
    </>
  );

  const respuestas = useMemo(() => actividad.filter(a => a.type === 'reply'), [actividad]);
  const nInteresados = respuestas.filter(r => r.tone === 'interesado').length;
  const nSinClasificar = respuestas.filter(r => !r.tone).length;
  const nNeutral = respuestas.filter(r => r.tone === 'neutral').length;
  const nNoInteresado = respuestas.filter(r => r.tone === 'no_interesado').length;

  const visibles = useMemo(() => {
    const term = q.trim().toLowerCase();
    return respuestas.filter(r => {
      if (filtroTono === 'sin_clasificar' && r.tone) return false;
      if (filtroTono !== 'todas' && filtroTono !== 'sin_clasificar' && r.tone !== filtroTono) return false;
      if (!term) return true;
      return `${r.name} ${r.company} ${r.email} ${r.snippet} ${r.campaign_name}`.toLowerCase().includes(term);
    });
  }, [respuestas, filtroTono, q]);

  return (
    <>
      <Kpis items={[
        { etiqueta: 'Respuestas', valor: String(respuestas.length), sub: `${pct(totalResp)} de contactados`, icono: <MessageSquare size={16} /> },
        { etiqueta: 'Interesados', valor: String(nInteresados), sub: 'Oportunidades activas', icono: <ThumbsUp size={16} /> },
        { etiqueta: 'Sin clasificar', valor: String(nSinClasificar), sub: 'Pendientes de revisar', icono: <Inbox size={16} /> },
        { etiqueta: 'No interesados', valor: String(nNoInteresado), sub: 'Excluidos de envíos', icono: <ThumbsDown size={16} /> },
      ]} />
      {errorBar}
      <BentoItem size="huge">
        <Card titulo={`Bandeja de respuestas (${visibles.length})`} derecha={botonSync}>
          {respuestas.length > 0 && (
            <div className="seg-toolbar">
              <div className="seg-pills">
                {([
                  ['todas', 'Todas', respuestas.length],
                  ['sin_clasificar', 'Sin clasificar', nSinClasificar],
                  ['interesado', 'Interesados', nInteresados],
                  ['neutral', 'Neutrales', nNeutral],
                  ['no_interesado', 'No interesados', nNoInteresado],
                ] as const).map(([id, label, n]) => (
                  <button
                    key={id}
                    type="button"
                    className={`seg-pill ${filtroTono === id ? 'seg-pill--on' : ''}`}
                    onClick={() => setFiltroTono(id)}
                  >
                    {label} <span className="seg-pill__n">{n}</span>
                  </button>
                ))}
              </div>
              <label className="seg-search">
                <Search size={14} />
                <input
                  value={q}
                  onChange={e => setQ(e.target.value)}
                  placeholder="Buscar respuesta o empresa…"
                  aria-label="Buscar respuesta"
                />
              </label>
            </div>
          )}

          {respuestas.length === 0 ? (
            <div className="seg-empty">
              <span className="seg-empty__ico"><Inbox size={22} /></span>
              <h4>Aún no hay respuestas registradas</h4>
              <p>Cuando tus prospectos contesten a una campaña, aparecerán aquí para que puedas clasificarlos con un clic.</p>
              {botonSync}
            </div>
          ) : visibles.length === 0 ? (
            <Aviso>Ninguna respuesta coincide con el filtro actual.</Aviso>
          ) : (
            <div className="resp">
              {visibles.map(r => (
                <article key={r.id} className={`resp__item ${r.tone ? `resp__item--${r.tone}` : ''}`}>
                  <header className="resp__head">
                    <div className="resp__who">
                      <span className="resp__avatar">{iniciales(r.name)}</span>
                      <div className="resp__meta">
                        <b>{r.name}</b>
                        <span>{[r.title, r.company].filter(Boolean).join(' · ')}</span>
                        <small>{r.email}</small>
                      </div>
                    </div>
                    <time className="resp__time"><Clock size={12} /> {fecha(r.occurred_at)}</time>
                  </header>

                  <p className="resp__quote">{r.snippet || '(sin texto visible)'}</p>

                  <footer className="resp__foot">
                    <div className="resp__ctx">
                      <span title="Correo nuestro al que contestó">
                        <Reply size={13} /> {r.sent_subject ? `Re: «${r.sent_subject}»` : 'Respuesta a campaña'}{r.sent_at && ` · ${fecha(r.sent_at)}`}
                      </span>
                      {r.campaign_name && <span title="Campaña"><Megaphone size={13} /> {r.campaign_name}</span>}
                      {r.source_file && <span title="Lista / archivo"><FileText size={13} /> {r.source_file}</span>}
                    </div>

                    <div className="resp__tones" role="group" aria-label="Clasificar respuesta">
                      {TONOS.map(t => {
                        const Icono = t.icono;
                        const seleccionado = r.tone === t.id;
                        return (
                          <button
                            key={t.id}
                            type="button"
                            className={`tone-btn ${seleccionado ? `tone-btn--${t.id}` : ''}`}
                            aria-pressed={seleccionado}
                            onClick={() => cambiarTono(r.id, t.id)}
                          >
                            <Icono size={13} /> {t.label}
                          </button>
                        );
                      })}
                    </div>
                  </footer>
                </article>
              ))}
            </div>
          )}
        </Card>
      </BentoItem>
    </>
  );
}
