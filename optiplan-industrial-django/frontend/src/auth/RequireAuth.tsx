import { Navigate, Outlet, useLocation } from "react-router-dom";
import { Spinner } from "../components/Feedback";
import { useAuth } from "./AuthContext";

/** Protege as rotas internas: sem sessão, redireciona ao login guardando a página pedida. */
export function RequireAuth() {
  const { status } = useAuth();
  const location = useLocation();
  if (status === "loading") return <Spinner label="Verificando sessão…" fullPage />;
  if (status === "anonymous") return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  return <Outlet />;
}
