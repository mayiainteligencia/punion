import { useEffect, useState } from 'react';
import { Mail, MailX, MessageSquareReply, Users } from 'lucide-react';
import { api, type ResumenApi } from '../../infrastructure/apollo/api';
import { BentoItem } from '../../ui/layouts/BentoGrid';
import { BarList, DonutChart } from '../../ui/charts/charts';
import { Aviso, Card } from '../../ui/widgets';
import { Kpis } from './comun';
import type { VistaProps } from './registro';

const ESTADO: Record<string, string> = { nuevo: 'Sin enviar', enviado: 'Sin respuesta', respondio: 'Respondió', no_interesado: 'No interesado', rebotado: 'Rebotado', descartado: 'Descartado' };

export function ResumenVista(_: VistaProps) {
  const [d, setD] = useState<ResumenApi | null>(null);
  const [error, setError] = useState('');
  useEffect(() => { api.resumen().then(setD).catch(e => setError(e.message)); }, []);

  if (error) return <BentoItem size="bar"><Aviso tipo="alerta">{error}</Aviso></BentoItem>;
  if (!d) return null;
  const k = d.kpis;
  return (
    <>
      <Kpis items={[
        { etiqueta: 'Prospectos', valor: String(k.prospects), sub: `${k.enviables} listos para enviar`, icono: <Users size={20} /> },
        { etiqueta: 'Correos enviados', valor: String(k.enviados), icono: <Mail size={20} /> },
        { etiqueta: 'Tasa de respuesta', valor: `${k.tasa_respuesta}%`, sub: `${k.respondieron} respuestas · ${k.interesados} interesados`, icono: <MessageSquareReply size={20} /> },
        { etiqueta: 'Rebotes', valor: `${k.tasa_rebote}%`, sub: `${k.rebotados} correos`, icono: <MailX size={20} /> },
      ]} />
      <BentoItem size="lg">
        <Card titulo="Estado de los prospectos">
          {k.prospects ? <DonutChart datos={d.estados.map(e => ({ nombre: ESTADO[e.estado] ?? e.estado, valor: e.n }))} /> : <Aviso>Importa un archivo de Apollo para empezar.</Aviso>}
        </Card>
      </BentoItem>
      <BentoItem size="lg">
        <Card titulo="Respuestas por campaña">
          {d.campanas.length
            ? <BarList items={d.campanas.map(c => ({ label: c.name, valor: c.respuestas, texto: `${c.respuestas} de ${c.enviados}` }))} />
            : <Aviso>Aún no hay campañas enviadas.</Aviso>}
        </Card>
      </BentoItem>
    </>
  );
}
