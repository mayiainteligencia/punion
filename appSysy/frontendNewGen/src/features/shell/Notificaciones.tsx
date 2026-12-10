import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type { Notificacion } from '../../domain/notificaciones/types';
import { api, type ActividadApi } from '../../infrastructure/apollo/api';
import { NotificationsMenu, useToast } from '../../ui/widgets';

const KEY = 'powerunion:notif';
const CADA_MS = 15_000;
type Guardado = { leidasHasta: number; leidas: number[]; quitadas: number[] };
const leer = (): Guardado => { try { return { leidasHasta: 0, leidas: [], quitadas: [], ...JSON.parse(localStorage.getItem(KEY) ?? '{}') }; } catch { return { leidasHasta: 0, leidas: [], quitadas: [] }; } };

const hace = (iso: string) => {
  const m = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60_000));
  return m < 1 ? 'Ahora' : m < 60 ? `Hace ${m} min` : m < 1440 ? `Hace ${Math.round(m / 60)} h` : `Hace ${Math.round(m / 1440)} d`;
};
const corto = (t: string, n = 110) => (t.length > n ? `${t.slice(0, n - 1)}…` : t);

function aNotificacion(a: ActividadApi, g: Guardado): Notificacion {
  const base = { id: a.id, tiempo: hace(a.occurred_at), leida: a.id <= g.leidasHasta || g.leidas.includes(a.id) };
  if (a.type === 'reply') return { ...base, tipo: a.tone === 'no_interesado' ? 'alerta' : 'exito', destino: 'seguimiento:respuestas',
    titulo: `${a.name} respondió`, mensaje: `${a.company}${a.campaign_name ? ` · campaña «${a.campaign_name}»` : ''}: «${corto(a.snippet)}»` };
  if (a.type === 'bounce') return { ...base, tipo: 'urgente', destino: 'seguimiento:estado',
    titulo: `Rebote: ${a.name}`, mensaje: `${a.email} no recibió el correo (${a.company}). Conviene revisar la dirección.` };
  return { ...base, tipo: 'info', destino: 'seguimiento:estado',
    titulo: `Correo enviado a ${a.name}`, mensaje: `${a.company}${a.campaign_name ? ` · campaña «${a.campaign_name}»` : ''}` };
}

/** Campana de la cabecera + avisos emergentes con la actividad real (enviados, respuestas, rebotes). */
export function Notificaciones({ onNavegar }: { onNavegar: (destino: string) => void }) {
  const toast = useToast();
  const [actividad, setActividad] = useState<ActividadApi[]>([]);
  const [guardado, setGuardado] = useState<Guardado>(leer);
  const ultimoAviso = useRef<number | null>(null); // null = aún no hay línea base: el historial no dispara avisos

  const guardar = (g: Guardado) => { setGuardado(g); try { localStorage.setItem(KEY, JSON.stringify(g)); } catch { /* sin storage */ } };

  const consultar = useCallback(() => {
    api.actividad(true).then(a => {
      setActividad(a);
      const maxId = a.reduce((m, x) => Math.max(m, x.id), 0);
      if (ultimoAviso.current === null) { ultimoAviso.current = maxId; return; }
      const nuevas = a.filter(x => x.id > ultimoAviso.current!).sort((x, y) => x.id - y.id);
      ultimoAviso.current = Math.max(ultimoAviso.current, maxId);
      const enviados = nuevas.filter(x => x.type === 'sent');
      if (enviados.length) toast({ titulo: enviados.length === 1 ? `Correo enviado a ${enviados[0].name}` : `${enviados.length} correos enviados`, msg: enviados.length === 1 ? enviados[0].company : 'Avance en Seguimiento' });
      for (const x of nuevas.filter(x => x.type !== 'sent').slice(0, 3)) {
        const n = aNotificacion(x, { leidasHasta: 0, leidas: [], quitadas: [] });
        toast({ titulo: n.titulo, msg: n.mensaje });
      }
    }).catch(() => { /* sin conexión: se reintenta en el siguiente ciclo */ });
  }, [toast]);

  useEffect(() => { consultar(); const t = setInterval(consultar, CADA_MS); return () => clearInterval(t); }, [consultar]);

  const items = useMemo(
    () => actividad.filter(a => !guardado.quitadas.includes(a.id)).slice(0, 30).map(a => aNotificacion(a, guardado)),
    [actividad, guardado],
  );

  return (
    <NotificationsMenu
      items={items}
      onLeer={id => guardar(id === undefined ? { ...guardado, leidasHasta: Math.max(guardado.leidasHasta, ...actividad.map(a => a.id)) } : { ...guardado, leidas: [...guardado.leidas, id] })}
      onQuitar={id => guardar({ ...guardado, quitadas: [...guardado.quitadas, id] })}
      onAbrir={n => n.destino && onNavegar(n.destino)}
    />
  );
}
