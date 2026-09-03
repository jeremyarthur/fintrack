import { Navigate, Route, Routes } from "react-router-dom";
import { getToken } from "./lib/api";
import Categories from "./pages/Categories";
import Dashboard from "./pages/Dashboard";
import Import from "./pages/Import";
import Login from "./pages/Login";
import Register from "./pages/Register";
import Suscripcion from "./pages/Suscripcion";
import Nav from "./components/Nav";

function RequireAuth({ children }: { children: React.ReactNode }) {
  if (!getToken()) return <Navigate to="/login" replace />;
  return (
    <>
      <Nav />
      {children}
    </>
  );
}

export default function App() {
  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/registro" element={<Register />} />
        <Route
          path="/"
          element={
            <RequireAuth>
              <Dashboard />
            </RequireAuth>
          }
        />
        <Route
          path="/categorias"
          element={
            <RequireAuth>
              <Categories />
            </RequireAuth>
          }
        />
        <Route
          path="/importar"
          element={
            <RequireAuth>
              <Import />
            </RequireAuth>
          }
        />
        <Route
          path="/suscripcion"
          element={
            <RequireAuth>
              <Suscripcion />
            </RequireAuth>
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </div>
  );
}