import { useState } from "react";
import type { ReactNode } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth";
import { Icon } from "./ui";

const NAV = [
  { to: "/dashboard", label: "Dashboard" },
  { to: "/upload", label: "Analyze" },
  { to: "/progress", label: "Progress" },
  { to: "/drills", label: "Drills" },
  { to: "/watch", label: "Watch swims" },
  { to: "/how-it-works", label: "How it works" },
];

function Logo() {
  return (
    <span className="w-10 h-10 rounded-[13px] bg-lane text-ink flex items-center justify-center shrink-0 transition-transform group-hover:scale-105">
      <Icon name="swim" size={25} strokeWidth={2.1} />
    </span>
  );
}

export default function AppLayout({ children }: { children: ReactNode }) {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const { pathname } = useLocation();
  // Signed-out screens (log in, sign up) sit on the deep end; the app itself on light tiles.
  const deep = !user && pathname === "/";

  const logout = () => {
    signOut();
    setOpen(false);
    navigate("/");
  };

  const linkCls = ({ isActive }: { isActive: boolean }) =>
    `px-3.5 py-2.5 rounded-xl text-[15px] font-bold transition-colors ${isActive ? "bg-white/15 text-white" : "text-[#CFE8F2] hover:text-white hover:bg-white/10"}`;

  return (
    <div className={`min-h-screen flex flex-col ${deep ? "tiles-deep" : "tiles"}`}>
      <div className="flex flex-col flex-grow">
        <header className="glass-panel-dark !bg-pool-900/80 !border-x-0 !border-t-0 text-white sticky top-0 z-50">
          <div className="max-w-7xl mx-auto flex items-center justify-between gap-4 px-4 sm:px-6 py-3">
            <Link to={user ? "/dashboard" : "/"} className="flex items-center gap-3 group">
              <Logo />
              <span className="font-display text-2xl font-extrabold tracking-tight">SwimSensei</span>
            </Link>

            {user && (
              <nav className="hidden lg:flex items-center gap-1" aria-label="Main">
                {NAV.map((n) => <NavLink key={n.to} to={n.to} className={linkCls}>{n.label}</NavLink>)}
              </nav>
            )}

            <div className="hidden lg:flex items-center gap-3">
              {user ? (
                <>
                  <span className="flex items-center gap-2 text-sm text-pool-50">
                    <span className="w-9 h-9 rounded-full bg-lane text-ink font-bold flex items-center justify-center">
                      {user.name.charAt(0).toUpperCase()}
                    </span>
                    {user.name}
                  </span>
                  <button onClick={logout} className="text-[15px] font-bold min-h-10 px-4 rounded-[14px] border border-white/30 hover:bg-white/10">
                    Log out
                  </button>
                </>
              ) : (
                <NavLink to="/how-it-works" className={linkCls}>How it works</NavLink>
              )}
            </div>

            <button className="lg:hidden p-2 rounded-lg hover:bg-white/10" onClick={() => setOpen(!open)} aria-label="Toggle menu" aria-expanded={open}>
              <svg className="w-7 h-7" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeWidth={2} d={open ? "M6 6l12 12M6 18L18 6" : "M4 7h16M4 12h16M4 17h16"} />
              </svg>
            </button>
          </div>

          {open && (
            <div className="lg:hidden border-t border-white/10 px-4 py-3 flex flex-col gap-1 bg-pool-900/95">
              {(user ? NAV : NAV.slice(-1)).map((n) => (
                <NavLink key={n.to} to={n.to} className={linkCls} onClick={() => setOpen(false)}>{n.label}</NavLink>
              ))}
              {user && <button onClick={logout} className="mt-2 text-left px-3.5 py-2.5 rounded-xl text-[15px] font-bold bg-lane text-ink">Log out</button>}
            </div>
          )}
        </header>

        <main className="flex-grow w-full max-w-7xl mx-auto px-4 sm:px-6 py-6 sm:py-9">{children}</main>

        <footer className={`text-center text-[13px] py-7 px-6 ${deep ? "text-[#9DC4D4]" : "text-muted"}`}>
          © {new Date().getFullYear()} SwimSensei · AI feedback supplements, never replaces, a qualified coach. Always swim where it is safe.
        </footer>
      </div>
    </div>
  );
}
