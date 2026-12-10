import { useState } from 'react';
import { CalendarDays, LogOut, Moon, Sun } from 'lucide-react';
import type { Sesion } from '../../domain/auth/types';
import { buscarDestino, destinosDe, SECCIONES } from '../../domain/navegacion/secciones';
import { VISTAS } from '../apollo/registro';
import { BentoGrid } from '../../ui/layouts/BentoGrid';
import { DashboardLayout } from '../../ui/layouts/DashboardLayout';
import { useTema } from '../../ui/theme/useTema';
import { Notificaciones } from './Notificaciones';
import { Avatar, Boton, Chip, IconButton, Modal, SearchBox, Tabs, ToastProvider } from '../../ui/widgets';

interface Props { sesion: Sesion; onSalir: () => void }

const fecha = new Date().toLocaleDateString('es-MX', { day: '2-digit', month: 'short', year: 'numeric' });
const destinos = destinosDe(SECCIONES);

/** Contenedor único (sin roles): cabecera, sidebar, pestañas de subsección y rejilla bento. */
export function Shell({ sesion, onSalir }: Props) {
  const { tema, alternar } = useTema();
  const inicial = (() => {
    const p = new URLSearchParams(window.location.search).get('seccion');
    const sec = SECCIONES.find(s => s.id === p) ?? SECCIONES[0];
    return { sec: sec.id, sub: sec.subsecciones[0]?.id ?? '' };
  })();
  const [seccionId, setSeccionId] = useState(inicial.sec);
  const [subId, setSubId] = useState(inicial.sub);
  const [confirmarSalir, setConfirmarSalir] = useState(false);
  const seccion = SECCIONES.find(s => s.id === seccionId) ?? SECCIONES[0];
  const Vista = VISTAS[seccion.id];

  /** 'correos' o 'correos:plantillas'. */
  const navegar = (destino: string) => {
    const [s, sub] = destino.split(':');
    const sec = SECCIONES.find(x => x.id === s);
    if (!sec) return;
    setSeccionId(sec.id);
    setSubId(sub ?? sec.subsecciones[0]?.id ?? '');
  };

  return (
    <ToastProvider>
      <DashboardLayout
        items={SECCIONES}
        activo={seccion.id}
        titulo={seccion.titulo}
        onNavegar={navegar}
        buscador={<SearchBox placeholder="Buscar sección…" buscar={q => buscarDestino(destinos, q)} onElegir={navegar} />}
        subnav={seccion.subsecciones.length > 0 && <Tabs items={seccion.subsecciones} activo={subId} onChange={setSubId} />}
        acciones={<>
          <span className="dash__ocultar-movil"><Chip icono={<CalendarDays size={14} />}>{fecha}</Chip></span>
          <IconButton label={tema === 'claro' ? 'Modo oscuro' : 'Modo claro'} onClick={alternar}>
            {tema === 'claro' ? <Moon size={18} /> : <Sun size={18} />}
          </IconButton>
          <Notificaciones onNavegar={navegar} />
          <span className="dash__ocultar-movil"><Avatar iniciales={sesion.nombre.slice(0, 2).toUpperCase()} titulo={`${sesion.nombre} · ${sesion.usuario}`} /></span>
          <IconButton label="Salir" onClick={() => setConfirmarSalir(true)}><LogOut size={18} /></IconButton>
        </>}
      >
        <BentoGrid>
          {Vista && <Vista key={`${seccion.id}:${subId}`} subId={subId} onNavegar={navegar} />}
        </BentoGrid>
      </DashboardLayout>
      {confirmarSalir && (
        <Modal titulo="Cerrar sesión" onCerrar={() => setConfirmarSalir(false)}>
          <p>¿Seguro que quieres cerrar sesión?</p>
          <div style={{ display: 'flex', gap: 8, justifyContent: 'flex-end', marginTop: 16 }}>
            <Boton variante="borde" onClick={() => setConfirmarSalir(false)}>Cancelar</Boton>
            <Boton onClick={onSalir}>Cerrar sesión</Boton>
          </div>
        </Modal>
      )}
    </ToastProvider>
  );
}
