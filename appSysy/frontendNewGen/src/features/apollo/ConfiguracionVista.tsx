import { useCallback, useEffect, useRef, useState } from 'react';
import { CheckCircle2, Copy, KeyRound, Mail, PlugZap, Send, ShieldCheck, Trash2, Unplug, Upload, UserPlus, Users } from 'lucide-react';
import { api, type AjustesApi, type AuthUserApi, type ModoEnvio, type ProveedorCorreo } from '../../infrastructure/apollo/api';
import { BentoItem } from '../../ui/layouts/BentoGrid';
import { Aviso, Ayuda, Boton, Card, Etiqueta, PasswordField, Select, TextField, useToast } from '../../ui/widgets';
import type { VistaProps } from './registro';
import './ConfiguracionVista.css';

const PROVEEDORES: { id: ProveedorCorreo; titulo: string; desc: string }[] = [
  { id: 'outlook_graph', titulo: 'Outlook / Microsoft 365', desc: 'Recomendado para correo de empresa. Se conecta con tu cuenta de Microsoft.' },
  { id: 'gmail_smtp', titulo: 'Gmail', desc: 'Con correo y contraseña de aplicación de Google (SMTP + IMAP).' },
  { id: 'smtp', titulo: 'Otro SMTP / IMAP', desc: 'Para Outlook con SMTP activo u otro servidor propio.' },
];

const ETIQUETA_PROV: Record<ProveedorCorreo, string> = {
  none: 'Sin cuenta conectada',
  outlook_graph: 'Outlook / Microsoft 365',
  gmail_smtp: 'Gmail',
  smtp: 'SMTP personalizado',
};

export function ConfiguracionVista({ subId }: VistaProps) {
  const toast = useToast();
  const [cfg, setCfg] = useState<AjustesApi | null>(null);
  const [error, setError] = useState('');
  const [avisoOAuth, setAvisoOAuth] = useState<{ tipo: 'ok' | 'alerta'; texto: string } | null>(null);
  const [guardando, setGuardando] = useState(false);

  // Cuenta de correo
  const [provider, setProvider] = useState<ProveedorCorreo>('outlook_graph');
  const [tenantId, setTenantId] = useState('');
  const [clientId, setClientId] = useState('');
  const [clientSecret, setClientSecret] = useState('');
  const [smtpUser, setSmtpUser] = useState('');
  const [smtpPass, setSmtpPass] = useState('');
  const [smtpHost, setSmtpHost] = useState('smtp.office365.com');
  const [smtpPort, setSmtpPort] = useState('587');
  const [imapHost, setImapHost] = useState('outlook.office365.com');
  const [correoPrueba, setCorreoPrueba] = useState('');
  const [probando, setProbando] = useState(false);

  // Envío y firma
  const [mode, setMode] = useState<ModoEnvio>('simulado');
  const [testRecipient, setTestRecipient] = useState('');
  const [perDay, setPerDay] = useState('50');
  const [delaySec, setDelaySec] = useState('30');
  const [syncMin, setSyncMin] = useState('10');
  const [senderName, setSenderName] = useState('');
  const [senderTitle, setSenderTitle] = useState('');
  const [senderPhone, setSenderPhone] = useState('');
  const [companyUrl, setCompanyUrl] = useState('');
  const [logoVer, setLogoVer] = useState(0);
  const logoInput = useRef<HTMLInputElement>(null);

  // Seguridad y usuarios autorizados (lista cerrada de máx. 2)
  const [passActual, setPassActual] = useState('');
  const [passNueva, setPassNueva] = useState('');
  const [passConfirmar, setPassConfirmar] = useState('');
  const [usuarios, setUsuarios] = useState<AuthUserApi[]>([]);
  const [maxUsuarios, setMaxUsuarios] = useState(2);
  const [yo, setYo] = useState<AuthUserApi | null>(null);
  const [nuevoNombre, setNuevoNombre] = useState('');
  const [nuevoCorreo, setNuevoCorreo] = useState('');
  const [nuevaClave, setNuevaClave] = useState('');

  const aplicar = (d: AjustesApi) => {
    setCfg(d);
    setProvider(d.mail_provider === 'none' ? 'outlook_graph' : d.mail_provider);
    setTenantId(d.azure_tenant_id);
    setClientId(d.azure_client_id);
    setClientSecret('');
    setSmtpUser(d.smtp_user);
    setSmtpPass('');
    setSmtpHost(d.smtp_host || 'smtp.office365.com');
    setSmtpPort(String(d.smtp_port || 587));
    setImapHost(d.imap_host || 'outlook.office365.com');
    setMode(d.mode);
    setTestRecipient(d.test_recipient);
    setPerDay(String(d.per_day));
    setDelaySec(String(d.delay_seconds));
    setSyncMin(String(d.sync_minutes));
    setSenderName(d.sender_name);
    setSenderTitle(d.sender_title);
    setSenderPhone(d.sender_phone);
    setCompanyUrl(d.company_url);
  };

  const cargar = useCallback(() => {
    api.ajustes().then(d => { aplicar(d); setError(''); }).catch(e => setError(e.message));
    api.usuariosAutorizados().then(u => { setUsuarios(u.users); setMaxUsuarios(u.max_users); }).catch(() => {});
    api.authStatus().then(st => setYo(st.user)).catch(() => {});
  }, []);

  useEffect(() => {
    cargar();
    const qs = new URLSearchParams(window.location.search);
    const mail = qs.get('mail');
    if (mail === 'ok') {
      const acc = qs.get('account') || '';
      setAvisoOAuth({ tipo: 'ok', texto: `Cuenta de Microsoft conectada${acc ? `: ${acc}` : ''}. Ya puedes probar la conexión y enviar correos.` });
      window.history.replaceState({}, '', window.location.pathname);
    } else if (mail === 'error') {
      setAvisoOAuth({ tipo: 'alerta', texto: qs.get('msg') || 'No se pudo completar la conexión con Microsoft.' });
      window.history.replaceState({}, '', window.location.pathname);
    }
  }, [cargar]);

  const redirectUri = `${window.location.origin}/api/mail/microsoft/callback`;

  const copiarUri = () => {
    navigator.clipboard?.writeText(redirectUri).then(() => toast({ titulo: 'URI copiada', msg: redirectUri })).catch(() => {});
  };

  const guardarCorreo = async (e?: React.FormEvent) => {
    e?.preventDefault();
    setError(''); setGuardando(true);
    try {
      const d = await api.guardarAjustes(
        provider === 'outlook_graph'
          ? { mail_provider: 'outlook_graph', azure_tenant_id: tenantId, azure_client_id: clientId, ...(clientSecret ? { azure_client_secret: clientSecret } : {}) }
          : provider === 'gmail_smtp'
            ? { mail_provider: 'gmail_smtp', smtp_user: smtpUser, ...(smtpPass ? { smtp_password: smtpPass } : {}), smtp_host: 'smtp.gmail.com', smtp_port: 587, imap_host: 'imap.gmail.com' }
            : { mail_provider: 'smtp', smtp_user: smtpUser, ...(smtpPass ? { smtp_password: smtpPass } : {}), smtp_host: smtpHost, smtp_port: Number(smtpPort) || 587, imap_host: imapHost },
      );
      aplicar(d);
      toast({ titulo: 'Configuración guardada', msg: ETIQUETA_PROV[d.mail_provider] });
      return true;
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo guardar');
      return false;
    } finally { setGuardando(false); }
  };

  const conectarMicrosoft = async () => {
    const ok = await guardarCorreo();
    if (!ok) return;
    setError(''); setGuardando(true);
    try {
      const { auth_uri } = await api.iniciarMicrosoft(redirectUri);
      window.location.href = auth_uri;
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo iniciar la conexión con Microsoft');
      setGuardando(false);
    }
  };

  const desconectar = async () => {
    setError('');
    try {
      const d = await api.desconectarCorreo();
      aplicar(d);
      toast({ titulo: 'Cuenta desconectada', msg: 'Ya puedes conectar otra cuenta de Outlook o Gmail.' });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo desconectar');
    }
  };

  const probarConexion = async () => {
    setError(''); setProbando(true);
    try {
      const r = await api.probarCorreo(correoPrueba);
      toast({ titulo: 'Conexión correcta', msg: r.detail });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Falló la prueba de conexión');
    } finally { setProbando(false); }
  };

  const guardarEnvioYFirma = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(''); setGuardando(true);
    try {
      const d = await api.guardarAjustes({
        mode,
        test_recipient: testRecipient,
        per_day: Number(perDay) || 50,
        delay_seconds: Number(delaySec) || 0,
        sync_minutes: Number(syncMin) || 0,
        sender_name: senderName,
        sender_title: senderTitle,
        sender_phone: senderPhone,
        company_url: companyUrl,
      });
      aplicar(d);
      toast({ titulo: 'Ajustes guardados', msg: `Modo ${d.mode} · límite ${d.per_day}/día` });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo guardar');
    } finally { setGuardando(false); }
  };

  const subirLogo = async (f: File | undefined) => {
    if (!f) return;
    setError('');
    try {
      await api.subirLogo(f);
      setLogoVer(v => v + 1);
      cargar();
      toast({ titulo: 'Logo actualizado', msg: f.name });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo subir el logo');
    }
  };

  const quitarLogo = async () => {
    setError('');
    try {
      await api.quitarLogo();
      setLogoVer(v => v + 1);
      cargar();
      toast({ titulo: 'Logo restaurado', msg: 'Se usa el logo predeterminado.' });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo restaurar');
    }
  };

  const actualizarPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (passNueva.length < 8) { setError('La nueva contraseña debe tener al menos 8 caracteres'); return; }
    if (passNueva !== passConfirmar) { setError('Las contraseñas no coinciden'); return; }
    setGuardando(true);
    try {
      await api.cambiarPassword(passActual, passNueva);
      setPassActual(''); setPassNueva(''); setPassConfirmar('');
      toast({ titulo: 'Contraseña actualizada', msg: 'Se cerraron otras sesiones abiertas.' });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo cambiar la contraseña');
    } finally { setGuardando(false); }
  };

  const crearUsuarioCliente = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (!nuevoNombre.trim() || !nuevoCorreo.trim() || nuevaClave.length < 8) {
      setError('Completa nombre, correo válido y una contraseña de al menos 8 caracteres');
      return;
    }
    setGuardando(true);
    try {
      const u = await api.agregarUsuario({ name: nuevoNombre, email: nuevoCorreo, password: nuevaClave, role: 'cliente' });
      setNuevoNombre(''); setNuevoCorreo(''); setNuevaClave('');
      cargar();
      toast({ titulo: 'Usuario agregado', msg: `${u.name} (${u.email}) ya puede iniciar sesión.` });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo agregar el usuario');
    } finally { setGuardando(false); }
  };

  const eliminarUsuario = async (u: AuthUserApi) => {
    setError('');
    try {
      await api.quitarUsuario(u.id);
      cargar();
      toast({ titulo: 'Acceso eliminado', msg: `${u.email} ya no puede entrar.` });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo eliminar el usuario');
    }
  };

  if (subId === 'envio') {
    return (
      <>
        {error && <BentoItem size="bar"><Aviso tipo="alerta">{error}</Aviso></BentoItem>}
        <BentoItem size="lg">
          <Card
            titulo="Modo de envío y límites"
            derecha={
              <Ayuda
                titulo="Modos y límites"
                texto="Empieza en Simulado o Prueba para revisar el diseño sin riesgo. Cuando todo se vea bien, cambia a Real. El límite diario y la pausa protegen la reputación de tu correo."
              />
            }
          >
            <form className="cfg__grid" onSubmit={guardarEnvioYFirma}>
              <label className="w-field">
                <span className="w-label">Modo de envío</span>
                <Select value={mode} onChange={e => setMode(e.target.value as ModoEnvio)}>
                  <option value="simulado">Simulado (no sale ningún correo)</option>
                  <option value="prueba">Prueba (todo va a un solo correo de prueba, máx. 3)</option>
                  <option value="real">Real (envía a los prospectos y sincroniza el buzón)</option>
                </Select>
              </label>
              {mode === 'real' && (
                <Aviso tipo="alerta">En modo REAL las campañas saldrán a los correos reales de los prospectos.</Aviso>
              )}
              {mode === 'prueba' && (
                <TextField label="Correo de prueba" type="email" value={testRecipient} onChange={e => setTestRecipient(e.target.value)} placeholder="pruebas@empresa.com" />
              )}
              <div className="cfg__cols2">
                <TextField label="Límite diario de correos" type="number" min={1} value={perDay} onChange={e => setPerDay(e.target.value)} />
                <TextField label="Pausa entre correos (seg)" type="number" min={0} value={delaySec} onChange={e => setDelaySec(e.target.value)} />
              </div>
              <TextField label="Revisar bandeja automáticamente cada (minutos, 0 = manual)" type="number" min={0} value={syncMin} onChange={e => setSyncMin(e.target.value)} />
              <div className="cfg__acciones">
                <Boton type="submit" disabled={guardando}>{guardando ? 'Guardando…' : 'Guardar ajustes'}</Boton>
              </div>
            </form>
          </Card>
        </BentoItem>

        <BentoItem size="lg">
          <Card
            titulo="Firma y logo de los correos"
            derecha={
              <Ayuda
                titulo="Pie de correo automático"
                texto="Estos datos y tu logo (PNG o JPG) se insertan automáticamente al final de todos los correos de tus campañas."
              />
            }
          >
            <form className="cfg__grid" onSubmit={guardarEnvioYFirma}>
              <div className="cfg__cols2">
                <TextField label="Nombre en firma" value={senderName} onChange={e => setSenderName(e.target.value)} placeholder="Ej. Martín Cortés" />
                <TextField label="Cargo / puesto" value={senderTitle} onChange={e => setSenderTitle(e.target.value)} placeholder="Ej. Director Comercial" />
              </div>
              <div className="cfg__cols2">
                <TextField label="Teléfono" value={senderPhone} onChange={e => setSenderPhone(e.target.value)} placeholder="+52 55 0000 0000" />
                <TextField label="Sitio web" value={companyUrl} onChange={e => setCompanyUrl(e.target.value)} placeholder="https://powerunion.mx" />
              </div>
              <div className="cfg__logo-row">
                {cfg?.has_logo && (
                  <div className="cfg__logo-box">
                    <img src={`/api/assets/logo.png?v=${logoVer}`} alt="Logo firma" />
                  </div>
                )}
                <input ref={logoInput} type="file" accept="image/png,image/jpeg" hidden onChange={e => { subirLogo(e.target.files?.[0]); e.target.value = ''; }} />
                <Boton type="button" variante="borde" onClick={() => logoInput.current?.click()}><Upload size={15} /> Subir logo (PNG/JPG)</Boton>
                <Boton type="button" variante="borde" onClick={quitarLogo}>Restaurar logo</Boton>
              </div>
              <div className="cfg__acciones">
                <Boton type="submit" disabled={guardando}>{guardando ? 'Guardando…' : 'Guardar firma'}</Boton>
              </div>
            </form>
          </Card>
        </BentoItem>
      </>
    );
  }

  if (subId === 'seguridad') {
    const esSoporte = yo?.role === 'soporte';
    return (
      <>
        {error && <BentoItem size="bar"><Aviso tipo="alerta">{error}</Aviso></BentoItem>}
        <BentoItem size="lg">
          <Card titulo={`Usuarios autorizados (${usuarios.length}/${maxUsuarios})`} derecha={<Etiqueta tono="importado"><Users size={13} /> Lista cerrada</Etiqueta>}>
            <div className="cfg__grid">
              <p className="cfg__nota">
                Solo los correos de esta lista pueden iniciar sesión (Soporte + Cliente). Nadie más puede registrarse y la sesión se cierra automáticamente tras 20 minutos de inactividad.
              </p>
              <div className="cfg__users">
                {usuarios.map(u => (
                  <div key={u.id} className="cfg__user-row">
                    <div>
                      <b>{u.name} {yo?.id === u.id ? '(tú)' : ''}</b>
                      <small>{u.email}</small>
                    </div>
                    <div className="cfg__user-actions">
                      <Etiqueta tono={u.role === 'soporte' ? 'importado' : 'ok'}>
                        {u.role === 'soporte' ? 'Soporte' : 'Cliente'}
                      </Etiqueta>
                      {esSoporte && yo?.id !== u.id && (
                        <Boton type="button" variante="borde" title="Quitar acceso" onClick={() => eliminarUsuario(u)}>
                          <Trash2 size={14} /> Quitar
                        </Boton>
                      )}
                    </div>
                  </div>
                ))}
              </div>

              {esSoporte && usuarios.length < maxUsuarios && (
                <form className="cfg__grid" onSubmit={crearUsuarioCliente} style={{ paddingTop: 8, borderTop: '1px solid var(--border)' }}>
                  <strong style={{ fontSize: 13.5, color: 'var(--title)' }}>Agregar 2.º acceso autorizado (Cliente)</strong>
                  <div className="cfg__cols2">
                    <TextField label="Nombre" value={nuevoNombre} onChange={e => setNuevoNombre(e.target.value)} placeholder="Ej. Ventas Empresa" />
                    <TextField label="Correo autorizado" type="email" value={nuevoCorreo} onChange={e => setNuevoCorreo(e.target.value)} placeholder="ventas@empresa.com" />
                  </div>
                  <PasswordField label="Contraseña inicial (mín. 8 caracteres)" value={nuevaClave} onChange={e => setNuevaClave(e.target.value)} autoComplete="new-password" />
                  <div className="cfg__acciones">
                    <Boton type="submit" disabled={guardando}><UserPlus size={15} /> {guardando ? 'Guardando…' : 'Autorizar usuario'}</Boton>
                  </div>
                </form>
              )}
            </div>
          </Card>
        </BentoItem>

        <BentoItem size="lg">
          <Card titulo="Cambiar mi contraseña" derecha={<Etiqueta tono="ok"><ShieldCheck size={13} /> Sesión 20 min</Etiqueta>}>
            <form className="cfg__grid" onSubmit={actualizarPassword}>
              <p className="cfg__nota">Al cambiar tu contraseña se cierran automáticamente tus demás sesiones abiertas.</p>
              <PasswordField label="Contraseña actual" value={passActual} onChange={e => setPassActual(e.target.value)} autoComplete="current-password" />
              <PasswordField label="Nueva contraseña (mín. 8 caracteres)" value={passNueva} onChange={e => setPassNueva(e.target.value)} autoComplete="new-password" />
              <PasswordField label="Confirmar nueva contraseña" value={passConfirmar} onChange={e => setPassConfirmar(e.target.value)} autoComplete="new-password" />
              <div className="cfg__acciones">
                <Boton type="submit" disabled={guardando}><KeyRound size={15} /> {guardando ? 'Actualizando…' : 'Actualizar contraseña'}</Boton>
              </div>
            </form>
          </Card>
        </BentoItem>
      </>
    );
  }

  // Subsección por defecto: Cuenta de correo
  const conectada = Boolean(cfg?.active_account);
  return (
    <>
      {error && <BentoItem size="bar"><Aviso tipo="alerta">{error}</Aviso></BentoItem>}
      {avisoOAuth && <BentoItem size="bar"><Aviso tipo={avisoOAuth.tipo}>{avisoOAuth.texto}</Aviso></BentoItem>}

      <BentoItem size="bar">
        <Aviso tipo={conectada ? 'ok' : 'alerta'}>
          {conectada
            ? `Cuenta activa: ${cfg!.active_account} (${ETIQUETA_PROV[cfg!.mail_provider]}) · Modo actual: ${cfg!.mode.toUpperCase()}.`
            : 'Aún no hay una cuenta de correo conectada. Elige Outlook o Gmail abajo para enviar campañas y leer respuestas.'}
        </Aviso>
      </BentoItem>

      <BentoItem size="huge">
        <Card
          titulo="Proveedor de correo"
          derecha={
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
              <Ayuda
                titulo="¿Cuál proveedor elegir?"
                texto="Usa Outlook / Microsoft 365 para correos corporativos (conexión oficial con Microsoft). Usa Gmail si prefieres enviar con una cuenta Google usando contraseña de aplicación."
              />
              {conectada && (
                <Boton variante="borde" onClick={desconectar}><Unplug size={15} /> Desconectar</Boton>
              )}
            </span>
          }
        >
          <div className="cfg__grid">
            <div className="cfg__proveedores">
              {PROVEEDORES.map(p => (
                <button
                  key={p.id}
                  type="button"
                  className={`cfg__prov ${provider === p.id ? 'cfg__prov--activo' : ''}`}
                  onClick={() => setProvider(p.id)}
                >
                  <strong>{p.titulo}</strong>
                  <span>{p.desc}</span>
                </button>
              ))}
            </div>

            {provider === 'outlook_graph' && (
              <form className="cfg__grid" onSubmit={guardarCorreo}>
                <div className="cfg__cols2">
                  <TextField label="Tenant ID (de Microsoft Entra ID)" value={tenantId} onChange={e => setTenantId(e.target.value)} placeholder="common o el ID de tu empresa" />
                  <TextField label="Client ID (Application ID)" value={clientId} onChange={e => setClientId(e.target.value)} placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx" />
                </div>
                <PasswordField
                  label={cfg?.has_azure_secret ? 'Client Secret (guardado · déjalo vacío para conservarlo)' : 'Client Secret (opcional si la app en Azure es pública)'}
                  value={clientSecret}
                  onChange={e => setClientSecret(e.target.value)}
                  placeholder={cfg?.has_azure_secret ? '••••••••••••' : 'Solo si TI registró una app Web con secreto'}
                />
                <div className="cfg__guia">
                  <strong>Datos para TI (una sola vez en Microsoft Entra ID → Registros de aplicaciones):</strong><br />
                  1. Permisos delegados de Microsoft Graph: <code>Mail.Send</code> y <code>Mail.ReadWrite</code>.<br />
                  2. URI de redirección (plataforma Web):
                  <div className="cfg__uri">
                    <code>{redirectUri}</code>
                    <Boton type="button" variante="borde" onClick={copiarUri}><Copy size={13} /> Copiar</Boton>
                  </div>
                </div>
                {cfg?.microsoft_connected && (
                  <p className="cfg__nota">
                    <CheckCircle2 size={14} style={{ verticalAlign: -2, marginRight: 6 }} />
                    Sesión de Microsoft activa como <strong>{cfg.microsoft_account || 'cuenta conectada'}</strong>. Si cambias de buzón, las respuestas a correos anteriores seguirán llegando a la cuenta vieja.
                  </p>
                )}
                <div className="cfg__acciones">
                  <Boton type="button" onClick={conectarMicrosoft} disabled={guardando}>
                    <Mail size={15} /> {cfg?.microsoft_connected ? 'Cambiar cuenta de Microsoft' : 'Conectar con Microsoft'}
                  </Boton>
                  <Boton type="submit" variante="borde" disabled={guardando}>Solo guardar datos</Boton>
                </div>
              </form>
            )}

            {provider === 'gmail_smtp' && (
              <form className="cfg__grid" onSubmit={guardarCorreo}>
                <div className="cfg__cols2">
                  <TextField label="Correo de Gmail" type="email" value={smtpUser} onChange={e => setSmtpUser(e.target.value)} placeholder="tu.correo@gmail.com" />
                  <PasswordField
                    label={cfg?.has_smtp_password ? 'Contraseña de aplicación (guardada · déjala vacía para conservarla)' : 'Contraseña de aplicación de Google'}
                    value={smtpPass}
                    onChange={e => setSmtpPass(e.target.value)}
                    placeholder={cfg?.has_smtp_password ? '••••••••••••' : '16 caracteres de Google (no tu clave normal)'}
                  />
                </div>
                <p className="cfg__nota">
                  Usa una <strong>contraseña de aplicación</strong> creada en Cuenta de Google → Seguridad → Verificación en dos pasos → Contraseñas de aplicaciones. Se guarda cifrada en la base de datos local.
                </p>
                <div className="cfg__acciones">
                  <Boton type="submit" disabled={guardando}>{guardando ? 'Guardando…' : 'Guardar cuenta Gmail'}</Boton>
                </div>
              </form>
            )}

            {provider === 'smtp' && (
              <form className="cfg__grid" onSubmit={guardarCorreo}>
                <div className="cfg__cols2">
                  <TextField label="Correo" type="email" value={smtpUser} onChange={e => setSmtpUser(e.target.value)} placeholder="ventas@empresa.com" />
                  <PasswordField
                    label={cfg?.has_smtp_password ? 'Contraseña (guardada · déjala vacía para conservarla)' : 'Contraseña / clave de aplicación'}
                    value={smtpPass}
                    onChange={e => setSmtpPass(e.target.value)}
                    placeholder={cfg?.has_smtp_password ? '••••••••••••' : ''}
                  />
                </div>
                <div className="cfg__cols2">
                  <TextField label="Servidor SMTP" value={smtpHost} onChange={e => setSmtpHost(e.target.value)} placeholder="smtp.office365.com" />
                  <TextField label="Puerto SMTP" type="number" value={smtpPort} onChange={e => setSmtpPort(e.target.value)} placeholder="587" />
                </div>
                <TextField label="Servidor IMAP (para leer respuestas)" value={imapHost} onChange={e => setImapHost(e.target.value)} placeholder="outlook.office365.com" />
                <div className="cfg__acciones">
                  <Boton type="submit" disabled={guardando}>{guardando ? 'Guardando…' : 'Guardar configuración SMTP'}</Boton>
                </div>
              </form>
            )}
          </div>
        </Card>
      </BentoItem>

      <BentoItem size="huge">
        <Card titulo="Probar conexión">
          <div className="cfg__grid">
            <p className="cfg__nota">Verifica que las credenciales funcionen antes de enviar campañas. Si escribes un correo abajo, te mandará un mensaje de prueba real.</p>
            <div className="cfg__cols2">
              <TextField label="Enviar correo de prueba a (opcional)" type="email" value={correoPrueba} onChange={e => setCorreoPrueba(e.target.value)} placeholder="tu@empresa.com" />
              <div style={{ display: 'flex', alignItems: 'flex-end' }}>
                <Boton type="button" onClick={probarConexion} disabled={probando}>
                  {correoPrueba.trim() ? <Send size={15} /> : <PlugZap size={15} />}
                  {probando ? 'Probando…' : correoPrueba.trim() ? 'Probar y enviar correo' : 'Probar conexión'}
                </Boton>
              </div>
            </div>
          </div>
        </Card>
      </BentoItem>
    </>
  );
}
