export interface Sesion { usuario: string; nombre: string }

export interface Credenciales { usuario: string; password: string }
export interface Registro { nombre: string; usuario: string; password: string }

/** Puerto: la UI y los casos de uso solo conocen esto, no cómo se guarda la sesión. */
export interface AuthRepository {
  iniciarSesion(c: Credenciales): Promise<Sesion>;
  registrar(r: Registro): Promise<Sesion>;
  sesionActual(): Sesion | null;
  cerrarSesion(): void;
}
