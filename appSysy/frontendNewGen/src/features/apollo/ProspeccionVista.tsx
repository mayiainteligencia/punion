import { useCallback, useEffect, useRef, useState } from 'react';
import { FileUp, Trash2 } from 'lucide-react';
import { api, type ImportacionApi, type ProspectoApi, type ResultadoImport } from '../../infrastructure/apollo/api';
import { BentoItem } from '../../ui/layouts/BentoGrid';
import { Aviso, Boton, Card, DataTable, Etiqueta, useToast } from '../../ui/widgets';
import { Kpis } from './comun';
import { Confirmar } from './Confirmar';
import type { VistaProps } from './registro';

const MOTIVO: Record<string, string> = {
  sin_email: 'sin correo', email_no_verificado: 'correo no verificado', descalificado: 'descalificado en Apollo', duplicado_en_archivo: 'duplicado en el archivo', ya_contactado: 'ya contactados (no entran a campañas)',
};
const motivos = (r: Record<string, number>) => Object.entries(r).map(([k, n]) => `${n} ${MOTIVO[k] ?? k}`).join(', ') || '—';

export function ProspeccionVista({ subId }: VistaProps) {
  const toast = useToast();
  const input = useRef<HTMLInputElement>(null);
  const [prospectos, setProspectos] = useState<ProspectoApi[]>([]);
  const [historial, setHistorial] = useState<ImportacionApi[]>([]);
  const [ultimo, setUltimo] = useState<ResultadoImport | null>(null);
  const [error, setError] = useState('');
  const [subiendo, setSubiendo] = useState(false);
  type Borrado = { titulo: string; texto: string; hacer: () => Promise<unknown>; msg: string; etiqueta?: string };
  const [borrar, setBorrar] = useState<Borrado | null>(null);

  const cargar = useCallback(() => {
    Promise.all([api.prospectos(), api.importaciones()])
      .then(([p, h]) => { setProspectos(p); setHistorial(h); setError(''); })
      .catch(e => setError(e.message));
  }, []);
  useEffect(cargar, [cargar]);

  const subir = async (f: File) => {
    setSubiendo(true);
    try { const r = await api.importar(f); setUltimo(r); toast({ titulo: 'Archivo importado', msg: `${r.imported} enviables · ${r.skipped} omitidos` }); cargar(); }
    catch (e) { setError(e instanceof Error ? e.message : 'No se pudo importar'); }
    finally { setSubiendo(false); }
  };

  const confirmarBorrado = async () => {
    if (!borrar) return;
    try { await borrar.hacer(); toast({ titulo: 'Listo', msg: borrar.msg }); cargar(); }
    catch (e) { setError(e instanceof Error ? e.message : 'No se pudo eliminar'); }
    setBorrar(null);
  };
  const modalBorrar = borrar && <Confirmar titulo={borrar.titulo} etiqueta={borrar.etiqueta} onSi={confirmarBorrado} onNo={() => setBorrar(null)}>{borrar.texto}</Confirmar>;
  const nombre = (p: ProspectoApi) => `${p.first_name} ${p.last_name}`.trim() || p.email || 'prospecto';
  const pedirBorrarProspecto = (p: ProspectoApi) => setBorrar(p.status === 'no_interesado'
    ? { titulo: 'Eliminar prospecto que pidió baja', etiqueta: 'Eliminar de todos modos', msg: nombre(p), hacer: () => api.eliminarProspecto(p.id, true),
        texto: `${nombre(p)} pidió no recibir más correos. Si lo eliminas y vuelves a importar el Excel de Apollo, volvería como nuevo y podría recibir otro correo. ¿Eliminar de todos modos?` }
    : { titulo: 'Eliminar prospecto', msg: nombre(p), hacer: () => api.eliminarProspecto(p.id),
        texto: `¿Eliminar a ${nombre(p)}?${p.status === 'enviado' || p.status === 'respondio' || p.status === 'rebotado' ? ' Ya fue contactado: también se borra su historial de envíos y respuestas.' : ''}` });

  const enviables = prospectos.filter(p => p.status === 'nuevo');
  const catchAll = enviables.filter(p => p.catch_all).length;

  const descartados = prospectos.filter(p => p.status === 'descartado').length;

  if (subId === 'prospectos') return (
    <>
      {modalBorrar}
      <Kpis items={[
        { etiqueta: 'Total importados', valor: String(prospectos.length) },
        { etiqueta: 'Enviables', valor: String(enviables.length) },
        { etiqueta: 'Descartados', valor: String(prospectos.filter(p => p.status === 'descartado').length) },
        { etiqueta: 'Riesgo de rebote', valor: String(catchAll), sub: 'catch-all' },
      ]} />
      {error && <BentoItem size="bar"><Aviso tipo="alerta">{error}</Aviso></BentoItem>}
      {catchAll > 0 && <BentoItem size="bar"><Aviso>{catchAll} enviables usan un dominio «catch-all»: el correo puede aceptarse sin existir y rebotar después.</Aviso></BentoItem>}
      <BentoItem size="huge">
        <Card titulo="Prospectos importados" flush derecha={descartados > 0 && (
          <Boton variante="borde" onClick={() => setBorrar({ titulo: 'Borrar descartados', etiqueta: `Borrar ${descartados}`, msg: `${descartados} descartados eliminados`, hacer: api.eliminarDescartados,
            texto: `¿Borrar los ${descartados} prospectos descartados (sin correo, no verificado o descalificado)? No se les puede enviar de todos modos.` })}><Trash2 size={14} /> Borrar descartados ({descartados})</Boton>)}>
          <DataTable keyOf={p => String(p.id)} vacio="Aún no importas prospectos." filas={prospectos} columnas={[
            { titulo: 'Nombre', render: p => <b>{`${p.first_name} ${p.last_name}`.trim()}</b> },
            { titulo: 'Empresa', render: p => p.company },
            { titulo: 'Cargo', render: p => p.title },
            { titulo: 'Correo', render: p => p.email ?? '—' },
            { titulo: 'Estado', render: p => p.status === 'descartado'
              ? <Etiqueta tono="alerta">{MOTIVO[p.discard_reason] ?? 'descartado'}</Etiqueta>
              : <Etiqueta tono={p.status === 'respondio' ? 'ok' : p.status === 'rebotado' ? 'alerta' : 'simulado'}>{p.status}</Etiqueta> },
            { titulo: '', render: p => <Boton variante="borde" aria-label="Eliminar prospecto" title="Eliminar" onClick={() => pedirBorrarProspecto(p)}><Trash2 size={14} /></Boton> },
          ]} />
        </Card>
      </BentoItem>
    </>
  );

  return (
    <>
      {modalBorrar}
      <BentoItem size="lg">
        <Card titulo="Cargar Excel o CSV de Apollo">
          <input ref={input} type="file" accept=".xlsx,.xls,.csv" hidden
            onChange={e => { const f = e.target.files?.[0]; e.target.value = ''; if (f) subir(f); }} />
          <Boton disabled={subiendo} onClick={() => input.current?.click()}><FileUp size={16} /> {subiendo ? 'Importando…' : 'Seleccionar archivo'}</Boton>
          <div style={{ marginTop: 12, display: 'grid', gap: 8 }}>
            {error && <Aviso tipo="alerta">{error}</Aviso>}
            {ultimo && <Aviso tipo="ok">{ultimo.file}: {ultimo.rows_total} filas, {ultimo.imported} enviables, {ultimo.skipped} omitidas ({motivos(ultimo.reasons)}).</Aviso>}
          </div>
        </Card>
      </BentoItem>
      <BentoItem size="lg">
        <Card titulo="Historial de importaciones" flush>
          <DataTable keyOf={h => String(h.id)} vacio="Aún no cargas archivos." filas={historial} columnas={[
            { titulo: 'Archivo', render: h => <b>{h.filename}</b> },
            { titulo: 'Filas', derecha: true, render: h => h.rows_total },
            { titulo: 'Enviables', derecha: true, render: h => h.rows_imported },
            { titulo: 'Omitidas', derecha: true, render: h => h.rows_skipped },
            { titulo: 'Motivos', render: h => motivos(h.skipped_reasons) },
            { titulo: '', render: h => {
              const sinContactar = prospectos.filter(p => p.source_file === h.filename && (p.status === 'nuevo' || p.status === 'descartado')).length;
              return <Boton variante="borde" aria-label="Eliminar importación" title="Eliminar" onClick={() => setBorrar({
                titulo: 'Eliminar importación', etiqueta: sinContactar ? `Eliminar con ${sinContactar} prospectos` : 'Eliminar registro', msg: h.filename,
                hacer: () => api.eliminarImportacion(h.id, true),
                texto: `¿Eliminar «${h.filename}» del historial? Se borran también sus ${sinContactar} prospectos que aún no has contactado; los que ya recibieron correo se conservan.` })}><Trash2 size={14} /></Boton>;
            } },
          ]} />
        </Card>
      </BentoItem>
    </>
  );
}
