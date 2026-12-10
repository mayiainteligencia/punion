// ÚNICO archivo de marca: cambia colores y tipografía aquí y toda la UI se actualiza.
// Power Union: Azul marino (confianza) · Azul eléctrico (acción) · Blanco (claridad) · Gris azulado (fondos/UI).
// Si cambias la tipografía, importa su @fontsource en app/main.tsx.
export const branding = {
  nombre: 'Power Union',
  fuentes: {
    titulo: "'Poppins', sans-serif",
    cuerpo: "'Poppins', 'Inter', sans-serif",
  },
  marca: { marino: '#0A1F44', electrico: '#1E6BFF', electricoHover: '#4D8AFF', blanco: '#FFFFFF', grisAzulado: '#E8EEF5' },
  temas: {
    // Claro: sidebar azul marino, fondo gris azulado muy claro, acento azul eléctrico.
    claro: {
      bg: '#F4F7FB', surface: '#FFFFFF', surface2: '#E8EEF5',
      text: '#0A1F44', textMuted: '#5B6B85', title: '#0A1F44', border: 'rgba(10,31,68,0.12)',
      accent: '#1E6BFF', accentHover: '#1553CC', onAccent: '#FFFFFF',
      sidebarBg: '#0A1F44', sidebarText: 'rgba(255,255,255,0.8)', sidebarActiveText: '#1E6BFF',
      serie1: '#1E6BFF', serie2: '#0A1F44', serie3: '#6FA3FF', serie4: '#5B6B85', serie5: '#B4C2D6', serie6: '#2B4A86',
    },
    // Oscuro: fondo azul marino profundo, sidebar marino, acento eléctrico.
    oscuro: {
      bg: '#071530', surface: '#0E2347', surface2: '#16305E',
      text: '#FFFFFF', textMuted: 'rgba(255,255,255,0.64)', title: '#FFFFFF', border: 'rgba(255,255,255,0.14)',
      accent: '#1E6BFF', accentHover: '#4D8AFF', onAccent: '#FFFFFF',
      sidebarBg: '#0A1F44', sidebarText: 'rgba(255,255,255,0.88)', sidebarActiveText: '#FFFFFF',
      serie1: '#4D8AFF', serie2: '#FFFFFF', serie3: '#1E6BFF', serie4: '#8FA3C4', serie5: '#B4C2D6', serie6: '#2B4A86',
    },
  },
} as const;

const kebab = (k: string) => k.replace(/[A-Z]/g, m => `-${m.toLowerCase()}`);
const bloque = (sel: string, t: Record<string, string>) =>
  `${sel}{${Object.entries(t).map(([k, v]) => `--${kebab(k)}:${v};`).join('')}}`;

/** Inyecta la marca como variables CSS. [data-theme] en cualquier elemento fuerza ese tema localmente. */
export function aplicarBranding() {
  const { fuentes, temas } = branding;
  const css =
    `:root{--font-title:${fuentes.titulo};--font-body:${fuentes.cuerpo};}` +
    bloque(':root, [data-theme="claro"]', temas.claro) +
    bloque('[data-theme="oscuro"]', temas.oscuro);
  let el = document.getElementById('branding') as HTMLStyleElement | null;
  if (!el) { el = document.createElement('style'); el.id = 'branding'; document.head.appendChild(el); }
  el.textContent = css;
}
