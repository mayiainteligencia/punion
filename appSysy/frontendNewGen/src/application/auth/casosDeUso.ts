import type { AuthRepository, Credenciales, Registro } from '../../domain/auth/types';

export const crearCasosDeUsoAuth = (repo: AuthRepository) => ({
  iniciarSesion: (c: Credenciales) => {
    if (!c.usuario.trim() || !c.password) return Promise.reject(new Error('Ingresa correo y contraseña'));
    return repo.iniciarSesion(c);
  },
  registrar: (r: Registro) => {
    if (!r.nombre.trim() || !r.usuario.trim() || !r.password) return Promise.reject(new Error('Completa todos los campos'));
    if (!/^\S+@\S+\.\S+$/.test(r.usuario.trim())) return Promise.reject(new Error('Correo no válido'));
    if (r.password.length < 8) return Promise.reject(new Error('La contraseña debe tener al menos 8 caracteres'));
    return repo.registrar(r);
  },
  sesionActual: repo.sesionActual,
  cerrarSesion: repo.cerrarSesion,
});
