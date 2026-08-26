import { FormEvent, useState } from "react";
import { ArrowRight, LoaderCircle, WifiOff } from "lucide-react";
import { api, type User } from "@/lib/api";
import { useBackendOnline } from "@/lib/useBackendOnline";
import SpotlightCard from "./SpotlightCard";
import LennyMark from "./LennyMark";
import DarkVeil from "./reactbits/DarkVeil";
import GradientText from "./reactbits/GradientText";

type Props = { onAuthenticated: (user: User) => void };

const USERNAME_PATTERN = /^[a-zA-Z0-9_@.-]+$/;

export default function AuthScreen({ onAuthenticated }: Props) {
  const [registering, setRegistering] = useState(false);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [backendOnline, setBackendOnline] = useState(true);

  useBackendOnline(setBackendOnline);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");

    const trimmedUsername = username.trim();
    if (!USERNAME_PATTERN.test(trimmedUsername)) {
      setError("Username may use letters, numbers, dots, @, underscore, or hyphen.");
      return;
    }
    if (password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }

    setBusy(true);
    try {
      const user = registering
        ? await api.register(trimmedUsername, password, displayName.trim() || undefined)
        : await api.login(trimmedUsername, password);
      onAuthenticated(user);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Authentication failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth-shell">
      <div className="veil-wrap" aria-hidden="true">
        <DarkVeil hueShift={245} warpAmount={0.9} speed={0.4} scanlineIntensity={0.06} noiseIntensity={0.03} />
        <div className="veil-fade" />
      </div>
      <section className="auth-copy">
        <div className="brand-mark"><LennyMark size={30} /></div>
        <p className="eyebrow">Lenny's Podcast, made queryable</p>
        <h1>
          Turn product wisdom into{" "}
          <GradientText colors={["#ff5a5f", "#ff9d7a", "#e11d48", "#ff5a5f"]} animationSpeed={7}>
            your next move.
          </GradientText>
        </h1>
        <p className="auth-lede">
          Research 300+ conversations, trace every claim to its source, and shape
          insights into practical briefs.
        </p>
        <ul className="auth-points">
          <li>Grounded answers with transcript citations</li>
          <li>Ship 30 drafts and artifact exports</li>
          <li>Local-first with optional Claude provider</li>
        </ul>
      </section>

      <SpotlightCard className="auth-card" spotlightColor="rgba(225, 29, 72, 0.16)">
        <p className="eyebrow">{registering ? "Create workspace" : "Welcome back"}</p>
        <h2>{registering ? "Start exploring" : "Continue your research"}</h2>

        {!backendOnline && (
          <p className="offline-banner">
            <WifiOff size={15} />
            Backend offline — start API on port 8000 before signing in.
          </p>
        )}

        <form onSubmit={submit}>
          {registering && (
            <label>
              Display name
              <input
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                placeholder="How should we greet you?"
                autoComplete="name"
              />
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
              placeholder="you or you@company.com"
              autoComplete="username"
            />
            <span className="field-hint">3+ characters; letters, numbers, @ . _ -</span>
          </label>
          <label>
            Password
            <input
              required
              minLength={8}
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="At least 8 characters"
              autoComplete={registering ? "new-password" : "current-password"}
            />
          </label>
          {error && <p className="error-banner">{error}</p>}
          <button className="primary-button" disabled={busy || !backendOnline}>
            {busy ? <LoaderCircle className="spin" size={17} /> : <ArrowRight size={17} />}
            {registering ? "Create account" : "Sign in"}
          </button>
        </form>
        <button className="text-button" type="button" onClick={() => setRegistering((value) => !value)}>
          {registering ? "Already have an account? Sign in" : "New here? Create an account"}
        </button>
      </SpotlightCard>
    </main>
  );
}
