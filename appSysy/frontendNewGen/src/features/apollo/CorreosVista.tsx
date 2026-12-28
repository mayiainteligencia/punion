import { useCallback, useEffect, useState } from 'react';
import { Eye, Pencil, Plus, Send, Settings, Trash2 } from 'lucide-react';
import { api, type AjustesApi, type ArchivoApi, type CampanaApi, type DestinatarioApi, type EnvioApi, type PlantillaApi, type PlantillaIn, type ProspectoApi, type VistaPreviaApi } from '../../infrastructure/apollo/api';
import { BentoItem } from '../../ui/layouts/BentoGrid';
import { Aviso, Ayuda, Boton, Card, DataTable, Etiqueta, Modal, Select, TextField, useToast } from '../../ui/widgets';
import { Confirmar } from './Confirmar';
import type { VistaProps } from './registro';
import './CorreosVista.css';

const TIPO = { primer_contacto: 'Primer contacto', seguimiento: 'Seguimiento' } as const;
const VACIA: PlantillaIn = { name: '', kind: 'primer_contacto', subject: '', body: '' };
const VARS = ['{nombre}', '{empresa}', '{cargo}'] as const;
const fila = { display: 'flex', gap: 8, justifyContent: 'flex-end' } as const;
const archivo = { display: 'flex', gap: 8, alignItems: 'center', justifyContent: 'space-between', fontSize: 12.5, overflowWrap: 'anywhere' } as const;

export function CorreosVista({ subId, onNavegar }: VistaProps) {
  const toast = useToast();
  const [plantillas, setPlantillas] = useState<PlantillaApi[]>([]);
  const [campanas, setCampanas] = useState<CampanaApi[]>([]);
  const [prospectos, setProspectos] = useState<ProspectoApi[]>([]);
  const [error, setError] = useState('');
  const [editando, setEditando] = useState<{ id?: number; datos: PlantillaIn; archivos: ArchivoApi[]; nuevos: File[]; quitar: number[] } | null>(null);
  const [nueva, setNueva] = useState<{ name: string; template_id: string; archivo: string } | null>(null);
  const [previa, setPrevia] = useState<{ id: number; nombre: string; items: VistaPreviaApi[] } | null>(null);
  const [errModal, setErrModal] = useState('');
  const [ajustes, setAjustes] = useState<AjustesApi | null>(null);
  const [aEnviar, setAEnviar] = useState<{ c: CampanaApi; dest: DestinatarioApi[] } | null>(null);
  const [paraPrueba, setParaPrueba] = useState('');
  const [borrar, setBorrar] = useState<{ tipo: 'plantilla' | 'campana'; id: number; nombre: string } | null>(null);
  const [resultado, setResultado] = useState<EnvioApi | null>(null);

  const cargar = useCallback(() => {
    Promise.all([api.plantillas(), api.campanas(), api.prospectos()])
      .then(([t, c, p]) => { setPlantillas(t); setCampanas(c); setProspectos(p); setError(''); })
      .catch(e => setError(e.message));
    api.ajustes().then(setAjustes).catch(() => {});
  }, []);
  useEffect(cargar, [cargar]);
  // mientras haya una campaña enviándose, refresca el avance
  const enviando = campanas.some(c => c.status === 'enviando');
  useEffect(() => { if (!enviando) return; const t = setInterval(cargar, 4000); return () => clearInterval(t); }, [enviando, cargar]);

  const pedirEnvio = async (c: CampanaApi) => {
    try { setAEnviar({ c, dest: await api.destinatarios(c.id) }); setResultado(null); setErrModal(''); }
    catch (e) { setError(e instanceof Error ? e.message : 'Error'); }
  };
  const confirmarEnvio = async () => {
    if (!aEnviar) return;
    try {
      const r = await api.enviar(aEnviar.c.id);
      setResultado(r); cargar();
      toast({ titulo: r.mode === 'real' ? 'Envío iniciado' : 'Prueba completada', msg: r.mode === 'real' ? 'Corre en segundo plano' : `${r.sent} correos ${r.mode === 'simulado' ? 'simulados' : 'enviados a tu dirección de prueba'}` });
    } catch (e) { setErrModal(e instanceof Error ? e.message : 'No se pudo enviar'); }
  };

  const enviablesPorArchivo = prospectos.filter(p => p.status === 'nuevo').reduce<Record<string, number[]>>((m, p) => { (m[p.source_file] ??= []).push(p.id); return m; }, {});

  const guardarPlantilla = async () => {
    if (!editando) return;
    let id = editando.id;
    try {
      id = (await (id ? api.editarPlantilla(id, editando.datos) : api.crearPlantilla(editando.datos))).id;
      for (const a of editando.quitar) await api.quitarArchivo(id, a);
      for (const f of editando.nuevos) await api.subirArchivo(id, f);
      toast({ titulo: 'Plantilla guardada', msg: editando.datos.name }); setEditando(null); setErrModal(''); cargar();
    } catch (e) {
      setErrModal(e instanceof Error ? e.message : 'No se pudo guardar');
      // el texto ya quedó guardado: se refleja lo que hay en el servidor para que reintentar no duplique nada
      if (id) {
        const t = (await api.plantillas().catch(() => [])).find(p => p.id === id);
        if (t) setEditando({ id, datos: editando.datos, archivos: t.files, nuevos: [], quitar: [] });
        cargar();
      }
    }
  };

  const crearCampana = async () => {
    if (!nueva) return;
    try {
      await api.crearCampana({ name: nueva.name, template_id: Number(nueva.template_id), prospect_ids: enviablesPorArchivo[nueva.archivo] ?? [] });
      toast({ titulo: 'Campaña creada en borrador', msg: nueva.name }); setNueva(null); setErrModal(''); cargar();
    } catch (e) { setErrModal(e instanceof Error ? e.message : 'No se pudo crear'); }
  };

  const mandarPrueba = async () => {
    if (!previa) return;
    try {
      const r = await api.enviarPrueba(previa.id, paraPrueba);
      toast({ titulo: r.mode === 'simulado' ? 'Prueba simulada' : 'Prueba enviada', msg: r.mode === 'simulado' ? 'Modo simulado: no salió ningún correo' : `Revisa la bandeja de ${r.to}` });
      setErrModal('');
    } catch (e) { setErrModal(e instanceof Error ? e.message : 'No se pudo enviar la prueba'); }
  };

  const confirmarBorrado = async () => {
    if (!borrar) return;
    try {
      await (borrar.tipo === 'plantilla' ? api.eliminarPlantilla(borrar.id) : api.eliminarCampana(borrar.id));
      toast({ titulo: borrar.tipo === 'plantilla' ? 'Plantilla eliminada' : 'Campaña eliminada', msg: borrar.nombre }); cargar();
    } catch (e) { setError(e instanceof Error ? e.message : 'No se pudo eliminar'); }
    setBorrar(null);
  };
  const modalBorrar = borrar && (
    <Confirmar titulo={borrar.tipo === 'plantilla' ? 'Eliminar plantilla' : 'Eliminar campaña'} onSi={confirmarBorrado} onNo={() => setBorrar(null)}>
      {borrar.tipo === 'plantilla'
        ? <>¿Eliminar la plantilla «{borrar.nombre}»?</>
        : <>¿Eliminar la campaña «{borrar.nombre}»? Los prospectos no se borran, y los correos ya enviados se conservan en el historial de Seguimiento.</>}
    </Confirmar>
  );

  const verPrevia = async (c: CampanaApi) => {
    try { setPrevia({ id: c.id, nombre: c.name, items: await api.vistaPrevia(c.id) }); setErrModal(''); } catch (e) { setError(e instanceof Error ? e.message : 'Error'); }
  };

  const insertarVariable = (v: string) => {
    if (!editando) return;
    setEditando({ ...editando, datos: { ...editando.datos, body: `${editando.datos.body}${editando.datos.body && !editando.datos.body.endsWith(' ') ? ' ' : ''}${v}` } });
  };

  const datosFirma = [ajustes?.sender_title, ajustes?.sender_phone].filter(Boolean).join(' · ');

  const modalPlantilla = editando && (
    <Modal titulo={editando.id ? 'Editar plantilla' : 'Nueva plantilla'} onCerrar={() => { setEditando(null); setErrModal(''); }}>
      <label className="w-field">
        <span className="correos__lbl">
          Nombre interno
          <Ayuda titulo="Nombre de la plantilla" texto="Solo lo ves tú para identificarla al crear campañas (ej. «Intro Constructoras»)." />
        </span>
        <span className="w-input-wrap">
          <input className="w-input" value={editando.datos.name} placeholder="Ej. Primer contacto · Dirección" onChange={e => setEditando({ ...editando, datos: { ...editando.datos, name: e.target.value } })} />
        </span>
      </label>

      <label className="w-field">
        <span className="correos__lbl">
          Tipo de correo
          <Ayuda titulo="Tipo de plantilla" texto="Primer contacto: primer acercamiento al prospecto. Seguimiento: recordatorio para quienes aún no responden." />
        </span>
        <Select value={editando.datos.kind} onChange={e => setEditando({ ...editando, datos: { ...editando.datos, kind: e.target.value as PlantillaIn['kind'] } })}>
          <option value="primer_contacto">Primer contacto</option>
          <option value="seguimiento">Seguimiento</option>
        </Select>
      </label>

      <label className="w-field">
        <span className="correos__lbl">
          Asunto del correo
          <Ayuda titulo="Asunto personalizable" texto="Es el título que verá el cliente en su bandeja. Puedes usar {nombre}, {empresa} o {cargo} y se reemplazan automáticamente con los datos de cada contacto." />
        </span>
        <span className="w-input-wrap">
          <input className="w-input" value={editando.datos.subject} placeholder="Ej. Hola {nombre}, solución para {empresa}" onChange={e => setEditando({ ...editando, datos: { ...editando.datos, subject: e.target.value } })} />
        </span>
      </label>

      <label className="w-field">
        <span className="correos__lbl">
          Cuerpo del mensaje
          <Ayuda titulo="Cuerpo del correo" texto="Escribe aquí el mensaje principal. Usa los botones de abajo para insertar el nombre, empresa o cargo de cada prospecto. No necesitas escribir tu firma aquí: se agrega automáticamente al final." />
        </span>
        <textarea
          className="correos__area"
          placeholder={'Hola {nombre},\n\nTe escribo respecto a {empresa}…'}
          value={editando.datos.body}
          onChange={e => setEditando({ ...editando, datos: { ...editando.datos, body: e.target.value } })}
        />
        <div className="correos__vars">
          <span style={{ fontSize: 11.5, color: 'var(--text-muted)' }}>Insertar variable:</span>
          {VARS.map(v => (
            <button key={v} type="button" className="correos__var" onClick={() => insertarVariable(v)}>+ {v}</button>
          ))}
        </div>
      </label>

      <div className="w-field">
        <span className="correos__lbl">
          Imágenes y PDF
          <Ayuda titulo="Archivos del correo" texto="Las imágenes (PNG, JPG, GIF) se ven dentro del correo, después del texto y antes de tu firma. Los PDF van como archivo adjunto. Máximo 3 MB en total." />
        </span>
        {editando.archivos.filter(a => !editando.quitar.includes(a.id)).map(a => (
          <div key={a.id} style={archivo}>
            <span>{a.filename} · {Math.ceil(a.size / 1024)} KB</span>
            <Boton type="button" variante="borde" aria-label={`Quitar ${a.filename}`} title="Quitar" onClick={() => setEditando({ ...editando, quitar: [...editando.quitar, a.id] })}><Trash2 size={13} /></Boton>
          </div>
        ))}
        {editando.nuevos.map((f, i) => (
          <div key={i} style={archivo}>
            <span>{f.name} · {Math.ceil(f.size / 1024)} KB (se sube al guardar)</span>
            <Boton type="button" variante="borde" aria-label={`Quitar ${f.name}`} title="Quitar" onClick={() => setEditando({ ...editando, nuevos: editando.nuevos.filter((_, j) => j !== i) })}><Trash2 size={13} /></Boton>
          </div>
        ))}
        <input type="file" multiple accept=".pdf,.png,.jpg,.jpeg,.gif" aria-label="Adjuntar imágenes o PDF"
          onChange={e => { const fs = Array.from(e.target.files ?? []); e.target.value = ''; setEditando({ ...editando, nuevos: [...editando.nuevos, ...fs] }); }} />
      </div>

      <div className="correos__pie">
        <div className="correos__pie-head">
          <span className="correos__lbl">
            Pie de correo automático (logo y firma)
            <Ayuda titulo="Firma e imagen base" texto="Al enviar cada correo se añade automáticamente tu logo, tu firma (nombre, cargo, teléfono, web) y el aviso de baja. Puedes cambiarlos en Configuración → Envío y firma." />
          </span>
          <Boton type="button" variante="borde" onClick={() => { setEditando(null); onNavegar('configuracion:envio'); }}>
            <Settings size={13} /> Editar firma y logo
          </Boton>
        </div>
        <div className="correos__pie-box">
          <div className="correos__pie-sig">
            {ajustes?.has_logo && <img src="/api/assets/logo.png" alt="Logo" />}
            <div>
              {ajustes?.sender_name ? <b style={{ color: '#0A1F44', display: 'block' }}>{ajustes.sender_name}</b> : <span style={{ color: '#8896a8' }}>Sin nombre en firma todavía</span>}
              {datosFirma && <div>{datosFirma}</div>}
              <div>Power Union{ajustes?.company_url ? ` · ${ajustes.company_url.replace(/^https?:\/\//, '')}` : ''}</div>
            </div>
          </div>
          <div className="correos__pie-baja">Si no deseas recibir más correos, responde BAJA.</div>
        </div>
      </div>

      {errModal && <Aviso tipo="alerta">{errModal}</Aviso>}
      <div style={fila}><Boton variante="borde" onClick={() => setEditando(null)}>Cancelar</Boton><Boton onClick={guardarPlantilla}>Guardar plantilla</Boton></div>
    </Modal>
  );

  if (subId === 'plantillas') return (
    <>
      {modalPlantilla}
      {modalBorrar}
      {error && <BentoItem size="bar"><Aviso tipo="alerta">{error}</Aviso></BentoItem>}
      <BentoItem size="huge">
        <Card titulo="Plantillas de correo" derecha={<Boton onClick={() => setEditando({ datos: VACIA, archivos: [], nuevos: [], quitar: [] })}><Plus size={14} /> Nueva</Boton>} flush>
          <DataTable keyOf={p => String(p.id)} vacio="Aún no tienes plantillas." filas={plantillas} columnas={[
            { titulo: 'Plantilla', render: p => <b>{p.name}</b> },
            { titulo: 'Asunto', render: p => p.subject },
            { titulo: 'Tipo', render: p => TIPO[p.kind] },
            { titulo: '', render: p => <span style={{ display: 'flex', gap: 6 }}>
              <Boton variante="borde" onClick={() => setEditando({ id: p.id, datos: { name: p.name, kind: p.kind, subject: p.subject, body: p.body }, archivos: p.files, nuevos: [], quitar: [] })}><Pencil size={14} /> Editar</Boton>
              <Boton variante="borde" aria-label="Eliminar plantilla" title="Eliminar" onClick={() => setBorrar({ tipo: 'plantilla', id: p.id, nombre: p.name })}><Trash2 size={14} /></Boton>
            </span> },
          ]} />
        </Card>
      </BentoItem>
    </>
  );

  return (
    <>
      {modalPlantilla}
      {modalBorrar}
      {nueva && (
        <Modal titulo="Nueva campaña (borrador)" onCerrar={() => { setNueva(null); setErrModal(''); }}>
          <label className="w-field">
            <span className="correos__lbl">
              Nombre de la campaña
              <Ayuda titulo="Nombre de campaña" texto="Se crea primero en borrador para que puedas revisar la vista previa antes de enviar cualquier correo." />
            </span>
            <span className="w-input-wrap">
              <input className="w-input" value={nueva.name} placeholder="Ej. Constructoras CDMX · Abril" onChange={e => setNueva({ ...nueva, name: e.target.value })} />
            </span>
          </label>
          <label className="w-field">
            <span className="correos__lbl">
              Plantilla a usar
              <Ayuda titulo="Plantilla" texto="Elige el mensaje que se enviará a cada contacto de esta campaña." />
            </span>
            <Select value={nueva.template_id} onChange={e => setNueva({ ...nueva, template_id: e.target.value })}>
              <option value="">Selecciona una plantilla…</option>{plantillas.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}
            </Select>
          </label>
          <label className="w-field">
            <span className="correos__lbl">
              Archivo de prospectos
              <Ayuda titulo="Prospectos enviables" texto="Solo incluye contactos con correo verificado que aún no han sido contactados ni descartados." />
            </span>
            <Select value={nueva.archivo} onChange={e => setNueva({ ...nueva, archivo: e.target.value })}>
              <option value="">Selecciona un archivo importado…</option>
              {Object.entries(enviablesPorArchivo).map(([f, ids]) => <option key={f} value={f}>{f} ({ids.length} enviables)</option>)}
            </Select>
          </label>
          {errModal && <Aviso tipo="alerta">{errModal}</Aviso>}
          <div style={fila}><Boton variante="borde" onClick={() => setNueva(null)}>Cancelar</Boton><Boton onClick={crearCampana}>Crear borrador</Boton></div>
        </Modal>
      )}
      {aEnviar && (
        <Modal titulo="Confirmar envío" onCerrar={() => { setAEnviar(null); setResultado(null); }}>
          {!resultado ? (
            <>
              <p>¿Seguro que quieres enviar «{aEnviar.c.name}» a <b>{aEnviar.dest.length}</b> prospectos?</p>
              {ajustes?.mode === 'simulado' && <Aviso>Modo simulado: no sale ningún correo y nada cambia de estado.</Aviso>}
              {ajustes?.mode === 'prueba' && <Aviso tipo="alerta">Modo prueba: se enviarán máximo 3 correos, todos a {ajustes.test_recipient}, no a los prospectos.</Aviso>}
              {ajustes?.mode === 'real' && <Aviso tipo="alerta">Envío REAL desde Outlook, hasta {ajustes.per_day} por día con pausa de {ajustes.delay_seconds}s. No se puede deshacer.</Aviso>}
              {aEnviar.dest.some(d => d.catch_all) && <Aviso>{aEnviar.dest.filter(d => d.catch_all).length} destinatarios son «catch-all»: pueden rebotar.</Aviso>}
              <ul className="correos__dest">{aEnviar.dest.map(d => <li key={d.prospect_id}><b>{d.name}</b> · {d.company} · {d.email}</li>)}</ul>
              {errModal && <Aviso tipo="alerta">{errModal}</Aviso>}
              <div style={fila}><Boton variante="borde" onClick={() => setAEnviar(null)}>Cancelar</Boton><Boton onClick={confirmarEnvio}>Sí, enviar</Boton></div>
            </>
          ) : (
            <>
              <Aviso tipo="ok">{resultado.started ? 'Envío iniciado; verás el avance en la tabla.'
                : `${resultado.sent} correos ${resultado.mode === 'simulado' ? 'simulados (no salió ninguno de verdad)' : 'enviados a tu dirección de prueba'}.`}
                {resultado.stopped === 'limite_diario' && (resultado.mode === 'prueba'
                  ? ` Modo prueba: tope de 3 correos; así que ${resultado.remaining} quedan sin enviar.`
                  : ` Con el límite de ${ajustes?.per_day ?? ''} por día, ${resultado.remaining} saldrían en los días siguientes.`)}
                {resultado.stopped.startsWith('error') && ` Se detuvo: ${resultado.stopped}.`}</Aviso>
              <div style={fila}><Boton onClick={() => { setAEnviar(null); setResultado(null); }}>Cerrar</Boton></div>
            </>
          )}
        </Modal>
      )}
      {previa && (
        <Modal titulo={`Vista previa · ${previa.nombre}`} onCerrar={() => setPrevia(null)}>
          {previa.items.map(i => (
            <div key={i.prospect_id} className="correos__mail">
              <small>Para: {i.to}</small><b>{i.subject}</b>
              {/* sandbox sin scripts: el HTML del correo se ve igual que llegará, sin poder ejecutar nada */}
              <iframe className="correos__frame" sandbox="" srcDoc={i.html} title={`Correo para ${i.to}`} />
              {i.attachments.length > 0 && <small>Adjuntos: {i.attachments.join(', ')}</small>}
            </div>
          ))}
          <div className="correos__prueba">
            <TextField label="Enviarme una prueba a…" type="email" value={paraPrueba} onChange={e => setParaPrueba(e.target.value)} />
            <Boton disabled={!paraPrueba} onClick={mandarPrueba}><Send size={14} /> Enviar prueba</Boton>
          </div>
          {errModal && <Aviso tipo="alerta">{errModal}</Aviso>}
        </Modal>
      )}
      {error && <BentoItem size="bar"><Aviso tipo="alerta">{error}</Aviso></BentoItem>}
      {ajustes && ajustes.mode !== 'real' && (
        <BentoItem size="bar">
          <Aviso tipo="alerta">
            <div className="correos__banner">
              <span>
                {ajustes.mode === 'simulado'
                  ? 'Modo simulado activo: ningún correo sale de verdad (ideal para probar sin riesgo).'
                  : `Modo prueba activo: los correos se envían solo a ${ajustes.test_recipient} (máx. 3).`}
                <Ayuda
                  titulo="¿Qué son los modos de envío?"
                  texto="Simulado: no sale ningún correo. Prueba: manda hasta 3 correos a tu dirección de prueba para revisar diseño. Real: envía a los prospectos desde tu Outlook o Gmail conectado."
                />
              </span>
              <Boton variante="borde" onClick={() => onNavegar('configuracion:envio')}>
                <Settings size={13} /> Cambiar modo
              </Boton>
            </div>
          </Aviso>
        </BentoItem>
      )}
      <BentoItem size="huge">
        <Card titulo="Campañas" derecha={<Boton disabled={!plantillas.length} onClick={() => setNueva({ name: '', template_id: '', archivo: '' })}><Plus size={14} /> Nueva</Boton>} flush>
          <DataTable keyOf={c => String(c.id)} vacio={plantillas.length ? 'Aún no creas campañas.' : 'Crea primero una plantilla.'} filas={campanas} columnas={[
            { titulo: 'Campaña', render: c => <b>{c.name}</b> },
            { titulo: 'Plantilla', render: c => plantillas.find(t => t.id === c.template_id)?.name ?? '—' },
            { titulo: 'Prospectos', derecha: true, render: c => c.prospects },
            { titulo: 'Estado', render: c => <Etiqueta tono={c.status === 'borrador' ? 'pend' : 'ok'}>{c.status}</Etiqueta> },
            { titulo: '', render: c => <span style={{ display: 'flex', gap: 6 }}>
              <Boton variante="borde" onClick={() => verPrevia(c)}><Eye size={14} /> Vista previa</Boton>
              <Boton variante="borde" aria-label="Eliminar campaña" title="Eliminar" disabled={c.status === 'enviando' && enviando} onClick={() => setBorrar({ tipo: 'campana', id: c.id, nombre: c.name })}><Trash2 size={14} /></Boton>
              {c.status !== 'enviada' && <Boton disabled={c.status === 'enviando' && ajustes?.mode === 'real' && enviando} onClick={() => pedirEnvio(c)}><Send size={14} /> {c.status === 'enviando' ? 'Continuar' : 'Enviar'}</Boton>}
            </span> },
          ]} />
        </Card>
      </BentoItem>
    </>
  );
}
