import type { AuthRepository, Sesion } from '../../domain/auth/types';

const KEY = 'powerunion:sesion';
const KEY_USUARIOS = 'powerunion:usuarios';

type Cuenta = { nombre: string; password: string };

const leerJSON = <T,>(k: string, vacio: T): T => {
  try { return JSON.parse(localStorage.getItem(k) ?? 'null') ?? vacio; } catch { return vacio; }
};
const guardarJSON = (k: string, v: unknown) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* sin storage: solo memoria */ } };

// ponytail: cuentas en localStorage y contraseña en claro; reemplazar por el API real antes de producción.
const SEMILLA: Record<string, Cuenta> = { 'demo@powerunion.mx': { nombre: 'Demo Power Union', password: '123456martin' } };
const cuentas = (): Record<string, Cuenta> => ({ ...SEMILLA, ...leerJSON<Record<string, Cuenta>>(KEY_USUARIOS, {}) });

let actual = leerJSON<Sesion | null>(KEY, null);
const abrir = (s: Sesion) => { actual = s; guardarJSON(KEY, s); return s; };

export const authLocal: AuthRepository = {
  async iniciarSesion({ usuario, password }) {
    const email = usuario.trim().toLowerCase();
    const c = cuentas()[email];
    if (!c || c.password !== password) throw new Error('Correo o contraseña incorrectos');
    return abrir({ usuario: email, nombre: c.nombre });
  },
  async registrar({ nombre, usuario, password }) {
    const email = usuario.trim().toLowerCase();
    if (cuentas()[email]) throw new Error('Ese correo ya está registrado');
    guardarJSON(KEY_USUARIOS, { ...leerJSON(KEY_USUARIOS, {}), [email]: { nombre: nombre.trim(), password } });
    return abrir({ usuario: email, nombre: nombre.trim() });
  },
  sesionActual: () => actual,
  cerrarSesion() { actual = null; try { localStorage.removeItem(KEY); } catch { /* noop */ } },
};
