import { useState } from "react";
import type { ReactNode } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../auth";
import logo from "../assets/logo-1.png";
import bgImage from "../assets/swimsensei-bg.png";

const NAV = [
  { to: "/dashboard", label: "Dashboard" },
  { to: "/upload", label: "Analyze" },
  { to: "/progress", label: "Progress" },
  { to: "/drills", label: "Drills" },
  { to: "/how-it-works", label: "How it works" },
];

export default function AppLayout({ children }: { children: ReactNode }) {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);

  const logout = () => {
    signOut();
    setOpen(false);
    navigate("/");
  };

  const linkCls = ({ isActive }: { isActive: boolean }) =>
    `px-3 py-2 rounded-lg text-sm font-semibold transition-colors ${isActive ? "bg-white/15 text-white" : "text-pool-100 hover:text-white hover:bg-white/10"}`;

  return (
    <div className="min-h-screen flex flex-col relative bg-pool-900"
      style={{ backgroundImage: `url(${bgImage})`, backgroundSize: "cover", backgroundPosition: "center", backgroundAttachment: "fixed" }}>
      <div className="absolute inset-0 bg-gradient-to-b from-pool-900/70 via-pool-900/45 to-pool-900/70 pointer-events-none" />

      <div className="relative z-10 flex flex-col flex-grow">
        <header className="glass-panel-dark text-white sticky top-0 z-50">
          <div className="max-w-7xl mx-auto flex items-center justify-between px-4 py-2.5">
            <Link to={user ? "/dashboard" : "/"} className="flex items-center gap-2.5 group">
              <img src={logo} alt="" className="h-11 w-auto object-contain transition-transform group-hover:scale-105" />
              <span className="text-2xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-white to-pool-200">SwimSensei</span>
            </Link>

            {user && (
              <nav className="hidden md:flex items-center gap-1" aria-label="Main">
                {NAV.map((n) => <NavLink key={n.to} to={n.to} className={linkCls}>{n.label}</NavLink>)}
              </nav>
            )}

            <div className="hidden md:flex items-center gap-3">
              {user ? (
                <>
                  <span className="flex items-center gap-2 text-sm text-pool-50">
                    <span className="w-8 h-8 rounded-full bg-accent-yellow text-pool-900 font-bold flex items-center justify-center">
                      {user.name.charAt(0).toUpperCase()}
                    </span>
                    {user.name}
                  </span>
                  <button onClick={logout} className="text-sm font-semibold px-3 py-1.5 rounded-lg border border-white/30 hover:bg-white/10">
                    Log out
                  </button>
                </>
              ) : (
                <NavLink to="/how-it-works" className={linkCls}>How it works</NavLink>
              )}
            </div>

            <button className="md:hidden p-2 rounded-lg hover:bg-white/10" onClick={() => setOpen(!open)} aria-label="Toggle menu" aria-expanded={open}>
              <svg className="w-7 h-7" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeWidth={2} d={open ? "M6 6l12 12M6 18L18 6" : "M4 7h16M4 12h16M4 17h16"} />
              </svg>
            </button>
          </div>

          {open && (
            <div className="md:hidden border-t border-white/10 px-4 py-3 flex flex-col gap-1 bg-pool-900/95">
              {(user ? NAV : NAV.slice(-1)).map((n) => (
                <NavLink key={n.to} to={n.to} className={linkCls} onClick={() => setOpen(false)}>{n.label}</NavLink>
              ))}
              {user && <button onClick={logout} className="mt-2 text-left px-3 py-2 rounded-lg text-sm font-semibold bg-accent-yellow text-pool-900">Log out</button>}
            </div>
          )}
        </header>

        <main className="flex-grow w-full max-w-7xl mx-auto px-4 py-6 sm:py-8">{children}</main>

        <footer className="text-center text-xs text-pool-100/80 py-4 px-4">
          © {new Date().getFullYear()} SwimSensei · AI feedback supplements, never replaces, a qualified coach. Always swim where it is safe.
        </footer>
      </div>
    </div>
  );
}
