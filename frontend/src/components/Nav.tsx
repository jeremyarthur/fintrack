import { NavLink, useNavigate } from "react-router-dom";
import { setToken } from "../lib/api";

const LINKS = [
  { to: "/", label: "Resumen" },
  { to: "/categorias", label: "Categorías" },
  { to: "/importar", label: "Importar" },
];

export default function Nav() {
  const navigate = useNavigate();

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
          <button onClick={logout} className="text-sm text-slate-400 hover:text-slate-100">
            Salir
          </button>
        </nav>
      </div>
    </header>
  );
}