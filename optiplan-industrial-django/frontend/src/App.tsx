import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { RequireAuth } from "./auth/RequireAuth";
import { Layout } from "./components/Layout";
import { AREAS } from "./navigation/areas";
import { AdminPage } from "./pages/AdminPage";
import { AreaPlaceholderPage } from "./pages/AreaPlaceholderPage";
import { CatalogPage } from "./pages/CatalogPage";
import { ImportPage } from "./pages/ImportPage";
import { LoginPage } from "./pages/LoginPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { OeePage } from "./pages/OeePage";
import { OptimizationPage } from "./pages/OptimizationPage";
import { RoutesPage } from "./pages/RoutesPage";
import { Spinner } from "./components/Feedback";

// A visão geral carrega o Recharts (peso maior): fica em um pacote separado, baixado sob demanda.
const OverviewPage = lazy(() => import("./pages/OverviewPage").then((m) => ({ default: m.OverviewPage })));

/** Áreas com tela funcional. Todas as demais usam a tela explicativa "em construção". */
const IMPLEMENTED: Record<string, JSX.Element> = {
  overview: <Suspense fallback={<Spinner />}><OverviewPage /></Suspense>,
  "master-data": <CatalogPage />,
  importacao: <ImportPage />,
  rotas: <RoutesPage />,
  oee: <OeePage />,
  optimization: <OptimizationPage />,
  admin: <AdminPage />,
};

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<RequireAuth />}>
        <Route element={<Layout />}>
          <Route index element={<Navigate to="/visao-geral" replace />} />
          {AREAS.map((area) => (
            <Route key={area.key} path={area.path} element={IMPLEMENTED[area.key] ?? <AreaPlaceholderPage area={area} />} />
          ))}
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Route>
    </Routes>
  );
}
