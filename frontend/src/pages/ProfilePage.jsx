import React, { useState } from "react";
import { api, saveSession, getToken } from "../api/client";

export default function ProfilePage({ user, notify, onUserChanged }) {
  const [name, setName] = useState(user?.name || "");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [busy, setBusy] = useState(false);

  const save = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await api.updateProfile({
        name: name.trim(),
        current_password: currentPassword || undefined,
        new_password: newPassword || undefined,
      });
      const remember = Boolean(localStorage.getItem("es_token"));
      if (getToken()) saveSession(getToken(), res.user, remember);
      onUserChanged(res.user);
      setCurrentPassword("");
      setNewPassword("");
      notify("Profile saved.");
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="card" style={{ maxWidth: 560 }} onSubmit={save}>
      <h1 style={{ margin: "0 0 8px", fontSize: 28, fontWeight: 600 }}>Your profile</h1>
      <p style={{ margin: "0 0 16px", color: "var(--text-secondary)", fontSize: 14 }}>
        {user?.email} · {user?.role}
      </p>
      <label className="form-field">
        <span>Full name</span>
        <input className="input" value={name} onChange={(e) => setName(e.target.value)} />
      </label>
      <label className="form-field">
        <span>Current password</span>
        <input className="input" type="password" value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} autoComplete="current-password" />
      </label>
      <label className="form-field">
        <span>New password</span>
        <input className="input" type="password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} autoComplete="new-password" />
      </label>
      <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Saving..." : "Save profile"}</button>
    </form>
  );
}
