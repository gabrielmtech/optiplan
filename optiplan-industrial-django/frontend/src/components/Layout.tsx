import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { LogOut, Menu, X } from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { AREAS } from "../navigation/areas";
import { Logo } from "./Logo";

export const APP_VERSION = "0.4.0 · Etapa 2A";

export function Sidebar({ open, onNavigate }: { open: boolean; onNavigate: () => void }) {
  return (
    <aside className={open ? "sidebar sidebar--open" : "sidebar"} aria-label="Menu lateral">
      <div className="sidebar__brand"><Logo /></div>
      <nav aria-label="Navegação principal" className="sidebar__nav">
        {AREAS.map((area) => {
          const Icon = area.icon;
          return (
            <NavLink
              key={area.key}
              to={area.path}
              onClick={onNavigate}
              className={({ isActive }) => (isActive ? "nav-item nav-item--active" : "nav-item")}
            >
              <Icon size={18} aria-hidden="true" />
              <span className="nav-item__label">{area.label}</span>
              {area.status === "planned" && <span className="nav-item__tag" title="Área ainda sem funcionalidades">Em breve</span>}
              {area.status === "partial" && <span className="nav-item__tag nav-item__tag--partial" title="Funcionalidades parciais (somente leitura)">Parcial</span>}
            </NavLink>
          );
        })}
      </nav>
      <div className="sidebar__footer">Protótipo · v{APP_VERSION}</div>
    </aside>
  );
}

function displayName(user: { first_name: string; last_name: string; username: string }): string {
  const full = `${user.first_name} ${user.last_name}`.trim();
  return full || user.username;
}

export function Layout() {
  const { user, logout } = useAuth();
  const [menuOpen, setMenuOpen] = useState(false);
  const location = useLocation();

  useEffect(() => setMenuOpen(false), [location.pathname]);

  return (
    <div className="shell">
      <Sidebar open={menuOpen} onNavigate={() => setMenuOpen(false)} />
      {menuOpen && <button type="button" className="scrim" aria-label="Fechar menu" onClick={() => setMenuOpen(false)} />}
      <div className="shell__main">
        <header className="topbar">
          <button type="button" className="btn btn--icon topbar__menu" aria-label={menuOpen ? "Fechar menu" : "Abrir menu"}
            aria-expanded={menuOpen} onClick={() => setMenuOpen((value) => !value)}>
            {menuOpen ? <X size={20} /> : <Menu size={20} />}
          </button>
          <span className="topbar__env">Protótipo em desenvolvimento</span>
          <div className="topbar__user">
            <span className="avatar" aria-hidden="true">{user ? displayName(user).charAt(0).toUpperCase() : "?"}</span>
            <span className="topbar__name">{user ? displayName(user) : ""}</span>
            <button type="button" className="btn btn--ghost" onClick={() => void logout()}>
              <LogOut size={16} aria-hidden="true" /> Sair
            </button>
          </div>
        </header>
        <main className="content" id="conteudo">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
