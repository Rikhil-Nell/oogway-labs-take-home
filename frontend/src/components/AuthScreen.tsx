import { FormEvent, useState } from "react";
import { ArrowRight, Headphones, LoaderCircle } from "lucide-react";
import { api, type User } from "@/lib/api";
import SpotlightCard from "./SpotlightCard";

type Props = { onAuthenticated: (user: User) => void };

export default function AuthScreen({ onAuthenticated }: Props) {
  const [registering, setRegistering] = useState(false);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const user = registering
        ? await api.register(username, password, displayName || undefined)
        : await api.login(username, password);
      onAuthenticated(user);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Authentication failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth-shell">
      <div className="aurora-wrap" aria-hidden="true">
        <div className="aurora-gradient" />
      </div>
      <section className="auth-copy">
        <div className="brand-mark"><Headphones size={22} /></div>
        <p className="eyebrow">Lenny's Podcast, made queryable</p>
        <h1>Turn product wisdom into your next move.</h1>
        <p className="auth-lede">
          Research 300+ conversations, trace every claim to its source, and shape
          insights into practical briefs.
        </p>
      </section>

      <SpotlightCard className="auth-card">
        <p className="eyebrow">{registering ? "Create workspace" : "Welcome back"}</p>
        <h2>{registering ? "Start exploring" : "Continue your research"}</h2>
        <form onSubmit={submit}>
          {registering && (
            <label>
              Display name
              <input value={displayName} onChange={(e) => setDisplayName(e.target.value)} />
            </label>
          )}
          <label>
            Username
            <input
              autoFocus
              required
              minLength={3}
              value={username}
              onChange={(e) => setUsername(e.target.value)}
            />
          </label>
          <label>
            Password
            <input
              required
              minLength={8}
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>
          {error && <p className="error-banner">{error}</p>}
          <button className="primary-button" disabled={busy}>
            {busy ? <LoaderCircle className="spin" size={17} /> : <ArrowRight size={17} />}
            {registering ? "Create account" : "Sign in"}
          </button>
        </form>
        <button className="text-button" onClick={() => setRegistering((value) => !value)}>
          {registering ? "Already have an account? Sign in" : "New here? Create an account"}
        </button>
      </SpotlightCard>
    </main>
  );
}
