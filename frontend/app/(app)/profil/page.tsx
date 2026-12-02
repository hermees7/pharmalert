"use client";

import { useState } from "react";

import { useUser } from "@/components/AppShell";
import { patch, post, type User } from "@/lib/api";

export default function ProfilePage() {
  const { user, setUser } = useUser();
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function saveProfile(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    try {
      const updated = await patch<User>("/auth/me", {
        pharmacy_name: form.get("pharmacy_name"),
        full_name: form.get("full_name"),
        notification_email: form.get("notification_email"),
      });
      setUser(updated);
      setMessage("Profil enregistré.");
      setError(null);
    } catch (err) {
      setError((err as Error).message);
    }
  }

  async function changePassword(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const formEl = e.currentTarget;
    const form = new FormData(formEl);
    try {
      await post("/auth/change-password", {
        current_password: form.get("current_password"),
        new_password: form.get("new_password"),
      });
      formEl.reset();
      setMessage("Mot de passe modifié.");
      setError(null);
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <div className="mx-auto max-w-xl space-y-6">
      <h1 className="text-2xl font-bold">Profil</h1>
      {message && <p className="rounded-lg bg-green-50 p-3 text-sm text-green-800">{message}</p>}
      {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}

      <form onSubmit={saveProfile} className="card space-y-4 p-5">
        <div>
          <label className="label" htmlFor="pharmacy_name">Pharmacie</label>
          <input className="input" id="pharmacy_name" name="pharmacy_name" defaultValue={user.pharmacy_name} required />
        </div>
        <div>
          <label className="label" htmlFor="full_name">Nom</label>
          <input className="input" id="full_name" name="full_name" defaultValue={user.full_name} />
        </div>
        <div>
          <label className="label">Email de connexion</label>
          <input className="input bg-slate-50" value={user.email} disabled />
        </div>
        <div>
          <label className="label" htmlFor="notification_email">Email de notification</label>
          <input className="input" id="notification_email" name="notification_email" type="email" defaultValue={user.notification_email} required />
        </div>
        <button className="btn-primary">Enregistrer</button>
      </form>

      <form onSubmit={changePassword} className="card space-y-4 p-5">
        <h2 className="font-semibold">Changer de mot de passe</h2>
        <input className="input" name="current_password" type="password" placeholder="Mot de passe actuel" autoComplete="current-password" required />
        <input className="input" name="new_password" type="password" placeholder="Nouveau mot de passe (10 caractères min.)" minLength={10} autoComplete="new-password" required />
        <button className="btn-secondary">Modifier</button>
      </form>
    </div>
  );
}
