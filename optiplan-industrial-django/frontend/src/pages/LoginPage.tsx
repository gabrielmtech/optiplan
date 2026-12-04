import { useState, type FormEvent } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { ApiError } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { Logo } from "../components/Logo";

export function LoginPage() {
  const { status, login } = useAuth();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from ?? "/visao-geral";
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (status === "authenticated") return <Navigate to={from} replace />;

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(username.trim(), password);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Não foi possível entrar. Verifique sua conexão.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="login">
      <section className="login__brand" aria-hidden="true">
        <Logo size={56} />
        <h2>Da demanda ao chão de fábrica, em um único ambiente de decisão.</h2>
        <p>
          Materiais, capacidade, equipamentos e metas de produção analisados de forma integrada, com cálculo
          determinístico e rastreável.
        </p>
      </section>
      <section className="login__panel">
        <form className="login__form" onSubmit={handleSubmit} noValidate>
          <h1>Entrar</h1>
          <p className="login__hint">Acesso restrito a usuários autorizados.</p>
          {error && <div className="banner banner--danger" role="alert"><div className="banner__body"><span>{error}</span></div></div>}
          <label htmlFor="username">Usuário</label>
          <input id="username" name="username" autoComplete="username" autoFocus required value={username}
            onChange={(event) => setUsername(event.target.value)} />
          <label htmlFor="password">Senha</label>
          <input id="password" name="password" type="password" autoComplete="current-password" required value={password}
            onChange={(event) => setPassword(event.target.value)} />
          <button type="submit" className="btn btn--primary" disabled={submitting || !username || !password}>
            {submitting ? "Entrando…" : "Entrar"}
          </button>
        </form>
      </section>
    </div>
  );
}
