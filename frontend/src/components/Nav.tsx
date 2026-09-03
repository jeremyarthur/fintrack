import { useEffect, useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { fetchMe, setToken } from "../lib/api";
import type { UserMe } from "../lib/types";

const LINKS = [
  { to: "/", label: "Resumen" },
  { to: "/categorias", label: "Categorías" },
  { to: "/importar", label: "Importar" },
];

export default function Nav() {
  const navigate = useNavigate();
  const [me, setMe] = useState<UserMe | null>(null);

  useEffect(() => {
    fetchMe()
      .then(setMe)
      .catch(() => setMe(null));
  }, []);

  const logout = () => {
    setToken(null);
    navigate("/login", { replace: true });
  };

  return (
    <header className="sticky top-0 z-10 border-b border-slate-800 bg-slate-950/90 backdrop-blur">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
        <span className="text-lg font-bold">
          Fin<span className="text-indigo-400">Track</span>
        </span>
        <nav className="flex items-center gap-4">
          {LINKS.map((link) => (
            <NavLink
              key={link.to}
              to={link.to}
              end={link.to === "/"}
              className={({ isActive }) =>
                `text-sm ${isActive ? "font-semibold text-indigo-400" : "text-slate-300 hover:text-slate-100"}`
              }
            >
              {link.label}
            </NavLink>
          ))}
          <NavLink
            to="/suscripcion"
            className={({ isActive }) =>
              `rounded-full border px-3 py-1 text-xs font-semibold ${
                me?.is_premium
                  ? "border-emerald-600 bg-emerald-500/10 text-emerald-300"
                  : isActive
                    ? "border-indigo-500 bg-indigo-500/10 text-indigo-300"
                    : "border-amber-500/60 text-amber-300 hover:border-amber-400"
              }`
            }
          >
            {me?.is_premium ? "Premium ✓" : "Premium"}
          </NavLink>
          <button onClick={logout} className="text-sm text-slate-400 hover:text-slate-100">
            Salir
          </button>
        </nav>
      </div>
    </header>
  );
}
