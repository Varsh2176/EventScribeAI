import React, { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { Eye, EyeOff } from "lucide-react";
import { api, safeNextPath, saveSession } from "../api/client";
import AuthFrame from "../components/public/AuthFrame";

export default function SignInPage({ notify, onSignedIn }) {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [remember, setRemember] = useState(true);
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    if (!email.trim() || !password) {
      setError("Enter your email and password.");
      return;
    }
    setBusy(true);
    try {
      const res = await api.login(email.trim(), password, remember);
      saveSession(res.access_token, res.user, remember);
      onSignedIn(res.user);
      notify(`Signed in as ${res.user.name}.`);
      navigate(safeNextPath(params.get("next")));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthFrame title="Welcome back" lede="Sign in to the workspace that holds your events and reports.">
      <form className="auth-form" onSubmit={submit} noValidate>
        {error && <p className="auth-error" role="alert">{error}</p>}
        <label className="form-field">
          <span>Email address</span>
          <input className="input" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label className="form-field">
          <span>Password</span>
          <div className="auth-password">
            <input className="input" type={showPassword ? "text" : "password"} autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
            <button type="button" className="btn btn-secondary" onClick={() => setShowPassword((v) => !v)} aria-label={showPassword ? "Hide password" : "Show password"}>
              {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
            </button>
          </div>
        </label>
        <label className="auth-check">
          <input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} />
          Remember me on this browser
        </label>
        <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Signing in..." : "Sign in"}</button>
        <p className="auth-switch">New here? <Link to="/signup">Create account</Link></p>
        <p className="auth-hint">Existing workshop records stay with organizer@eventscribe.local.</p>
      </form>
    </AuthFrame>
  );
}
