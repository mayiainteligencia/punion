import { useCallback, useEffect, useState } from 'react';
import type { Sesion } from '../domain/auth/types';
import { LoginPage } from '../features/login/LoginPage';
import { Shell } from '../features/shell/Shell';
import { api, setOnUnauthorized } from '../infrastructure/apollo/api';

export default function App() {
  const [cargando, setCargando] = useState(true);
  const [configurado, setConfigurado] = useState(true);
  const [sesion, setSesion] = useState<Sesion | null>(null);
  const [errorRed, setErrorRed] = useState('');

  const verificar = useCallback(async () => {
    setErrorRed('');
    try {
      const st = await api.authStatus();
      setConfigurado(st.configured);
      setSesion(st.authenticated && st.user ? { usuario: st.user.email, nombre: st.user.name } : null);
    } catch (e) {
      setErrorRed(e instanceof Error ? e.message : 'No se pudo conectar con el servidor');
    } finally {
      setCargando(false);
    }
  }, []);

  useEffect(() => {
    setOnUnauthorized(() => { setSesion(null); setConfigurado(true); });
    verificar();
    return () => setOnUnauthorized(null);
  }, [verificar]);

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
        onLogin={async (email, password) => {
          const u = await api.authLogin({ email, password });
          setConfigurado(true);
          setSesion({ usuario: u.email, nombre: u.name });
        }}
        onSetup={async (name, email, password) => {
          const u = await api.authSetup({ name, email, password });
          setConfigurado(true);
          setSesion({ usuario: u.email, nombre: u.name });
        }}
      />
    );
  }

  return (
    <Shell
      sesion={sesion}
      onSalir={async () => {
        await api.authLogout().catch(() => {});
        setSesion(null);
      }}
    />
  );
}
