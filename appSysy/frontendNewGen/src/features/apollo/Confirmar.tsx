import type { ReactNode } from 'react';
import { Boton, Modal } from '../../ui/widgets';

/** Confirmación estándar para acciones que no se pueden deshacer. */
export function Confirmar({ titulo, children, etiqueta = 'Eliminar', onSi, onNo }: {
  titulo: string; children: ReactNode; etiqueta?: string; onSi: () => void; onNo: () => void;
}) {
  return (
    <Modal titulo={titulo} onCerrar={onNo}>
      <div style={{ fontSize: 14, lineHeight: 1.5 }}>{children}</div>
      <div style={{ display: 'flex', gap: 8, justifyContent: 'flex-end' }}>
        <Boton variante="borde" onClick={onNo}>Cancelar</Boton>
        <Boton variante="peligro" onClick={onSi}>{etiqueta}</Boton>
      </div>
    </Modal>
  );
}
