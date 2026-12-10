import type { ReactNode } from 'react';
import video from '../../../assets/vidlog.mp4';
import logo from '../../../assets/punionLogo.avif';
import './AuthLayout.css';

/** Video de fondo en bucle; el contenido va a la izquierda con el logo arriba. */
export function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <main className="auth" data-theme="oscuro">
      <video className="auth__video" src={video} autoPlay loop muted playsInline aria-hidden="true" />
      <div className="auth__shade" />
      <section className="auth__panel">
        <img className="auth__logo" src={logo} alt="Power Union" />
        {children}
      </section>
    </main>
  );
}
