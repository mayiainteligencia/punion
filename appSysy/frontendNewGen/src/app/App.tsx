import { useCallback, useEffect, useState } from 'react';
import type { Sesion } from '../domain/auth/types';
import { LoginPage } from '../features/login/LoginPage';
import { Shell } from '../features/shell/Shell';
import { api, setOnUnauthorized } from '../infrastructure/apollo/api';

const INACTIVIDAD_MS = 20 * 60 * 1000; // 20 minutos

export default function App() {
  const [cargando, setCargando] = useState(true);
  const [configurado, setConfigurado] = useState(true);
  const [sesion, setSesion] = useState<Sesion | null>(null);
  const [avisoSesion, setAvisoSesion] = useState('');
  const [errorRed, setErrorRed] = useState('');

  const verificar = useCallback(async () => {
    setErrorRed('');
    try {
      const st = await api.authStatus();
      setConfigurado(st.configured);
      setSesion(st.authenticated && st.user ? { id: st.user.id, usuario: st.user.email, nombre: st.user.name, rol: st.user.role } : null);
    } catch (e) {
      setErrorRed(e instanceof Error ? e.message : 'No se pudo conectar con el servidor');
    } finally {
      setCargando(false);
    }
  }, []);

  useEffect(() => {
    setOnUnauthorized(() => {
      setSesion(null);
      setConfigurado(true);
      setAvisoSesion('Tu sesión expiró. Vuelve a iniciar sesión para continuar.');
    });
    verificar();
    return () => setOnUnauthorized(null);
  }, [verificar]);

  // Cierre automático tras 20 minutos de inactividad real del usuario
  useEffect(() => {
    if (!sesion) return;
    let timer = window.setTimeout(cerrarPorInactividad, INACTIVIDAD_MS);
    function cerrarPorInactividad() {
      api.authLogout().catch(() => {});
      setSesion(null);
      setAvisoSesion('Tu sesión se cerró automáticamente tras 20 minutos de inactividad.');
    }
    const reiniciar = () => {
      window.clearTimeout(timer);
      timer = window.setTimeout(cerrarPorInactividad, INACTIVIDAD_MS);
    };
    const eventos = ['mousemove', 'mousedown', 'keydown', 'scroll', 'touchstart'] as const;
    eventos.forEach(ev => window.addEventListener(ev, reiniciar, { passive: true }));
    return () => {
      window.clearTimeout(timer);
      eventos.forEach(ev => window.removeEventListener(ev, reiniciar));
    };
  }, [sesion]);

  if (cargando) {
    return <div style={{ minHeight: '100vh', display: 'grid', placeItems: 'center', color: 'var(--text-muted)' }}>Cargando…</div>;
  }

  if (errorRed) {
    return (
      <div style={{ minHeight: '100vh', display: 'grid', placeItems: 'center', padding: 24, textAlign: 'center' }}>
        <div>
          <p style={{ marginBottom: 12, color: 'var(--text)' }}>{errorRed}</p>
          <button type="button" className="w-btn" onClick={verificar}>Reintentar</button>
        </div>
      </div>
    );
  }

  if (!sesion) {
    return (
      <LoginPage
        configurado={configurado}
        aviso={avisoSesion}
        onLogin={async (email, password) => {
          const u = await api.authLogin({ email, password });
          setConfigurado(true);
          setAvisoSesion('');
          setSesion({ id: u.id, usuario: u.email, nombre: u.name, rol: u.role });
        }}
        onSetup={async (name, email, password) => {
          const u = await api.authSetup({ name, email, password });
          setConfigurado(true);
          setAvisoSesion('');
          setSesion({ id: u.id, usuario: u.email, nombre: u.name, rol: u.role });
        }}
      />
    );
  }

  return (
    <Shell
      sesion={sesion}
      onSalir={async () => {
        await api.authLogout().catch(() => {});
        setAvisoSesion('');
        setSesion(null);
      }}
    />
  );
}
