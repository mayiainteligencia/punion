import { useState, type FormEvent } from 'react';
import { AuthLayout } from '../../ui/layouts/AuthLayout';
import { Button, ErrorText, PasswordField, TextField } from '../../ui/widgets';
import './LoginPage.css';

interface Props {
  configurado: boolean;
  aviso?: string;
  onLogin: (correo: string, password: string) => Promise<void>;
  onSetup: (nombre: string, correo: string, password: string) => Promise<void>;
}

export function LoginPage({ configurado, aviso, onLogin, onSetup }: Props) {
  const [nombre, setNombre] = useState('');
  const [correo, setCorreo] = useState('');
  const [password, setPassword] = useState('');
  const [confirmar, setConfirmar] = useState('');
  const [error, setError] = useState('');
  const [cargando, setCargando] = useState(false);

  const enviar = async (e: FormEvent) => {
    e.preventDefault();
    setError('');
    if (!configurado) {
      if (!nombre.trim() || !correo.trim() || !password) { setError('Completa todos los campos'); return; }
      if (password.length < 8) { setError('La contraseña debe tener al menos 8 caracteres'); return; }
      if (password !== confirmar) { setError('Las contraseñas no coinciden'); return; }
    } else if (!correo.trim() || !password) {
      setError('Ingresa correo y contraseña');
      return;
    }
    setCargando(true);
    try {
      if (configurado) await onLogin(correo, password);
      else await onSetup(nombre, correo, password);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo continuar');
    } finally {
      setCargando(false);
    }
  };

  return (
    <AuthLayout>
      <form className="login" onSubmit={enviar}>
        <h1 className="login__title">{configurado ? 'Iniciar sesión' : 'Crear acceso inicial (Soporte)'}</h1>
        {aviso && <p className="login__aviso">{aviso}</p>}
        {configurado && !aviso && (
          <p className="login__aviso">Inicia sesión con tu correo autorizado.</p>
        )}
        {!configurado && (
          <p className="login__aviso">
            Primera configuración: crea la cuenta de soporte. Después podrás agregar al usuario del cliente en Configuración → Seguridad (máximo 2 accesos autorizados).
          </p>
        )}
        {!configurado && (
          <TextField label="Nombre" value={nombre} onChange={e => setNombre(e.target.value)} autoComplete="name" placeholder="Ej. Martín Cortés" />
        )}
        <TextField label="Correo electrónico" type="email" value={correo} onChange={e => setCorreo(e.target.value)} autoComplete="username" placeholder="correo@empresa.com" />
        <PasswordField label="Contraseña" value={password} onChange={e => setPassword(e.target.value)} autoComplete={configurado ? 'current-password' : 'new-password'} />
        {!configurado && (
          <PasswordField label="Confirmar contraseña" value={confirmar} onChange={e => setConfirmar(e.target.value)} autoComplete="new-password" />
        )}
        {error && <ErrorText>{error}</ErrorText>}
        <Button type="submit" disabled={cargando}>
          {cargando ? 'Verificando…' : configurado ? 'Entrar' : 'Guardar y entrar'}
        </Button>
      </form>
    </AuthLayout>
  );
}
