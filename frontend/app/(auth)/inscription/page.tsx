"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { post } from "@/lib/api";

export default function RegisterPage() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    if (form.get("password") !== form.get("confirm")) {
      setError("Les deux mots de passe ne correspondent pas.");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      await post("/auth/register", {
        pharmacy_name: form.get("pharmacy_name"),
        full_name: form.get("full_name"),
        email: form.get("email"),
        password: form.get("password"),
      });
      router.replace("/tableau-de-bord");
    } catch (err) {
      setError((err as Error).message);
      setLoading(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      <h1 className="text-xl font-bold">Créer un compte</h1>
      <div>
        <label className="label" htmlFor="pharmacy_name">Nom de la pharmacie</label>
        <input className="input" id="pharmacy_name" name="pharmacy_name" required minLength={2} />
      </div>
      <div>
        <label className="label" htmlFor="full_name">Votre nom</label>
        <input className="input" id="full_name" name="full_name" autoComplete="name" />
      </div>
      <div>
        <label className="label" htmlFor="email">Email (connexion et alertes)</label>
        <input className="input" id="email" name="email" type="email" autoComplete="email" required />
      </div>
      <div>
        <label className="label" htmlFor="password">Mot de passe (10 caractères minimum)</label>
        <input className="input" id="password" name="password" type="password" autoComplete="new-password" minLength={10} required />
      </div>
      <div>
        <label className="label" htmlFor="confirm">Confirmer le mot de passe</label>
        <input className="input" id="confirm" name="confirm" type="password" autoComplete="new-password" minLength={10} required />
      </div>
      {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
      <button className="btn-primary w-full" disabled={loading}>
        {loading ? "Création…" : "Créer mon compte"}
      </button>
      <p className="text-xs text-slate-500">
        Vos données sont utilisées uniquement pour le service d&apos;alerte. Aucune donnée patient n&apos;est collectée.
      </p>
      <p className="text-sm">
        Déjà inscrit ? <Link href="/connexion" className="text-blue-700 hover:underline">Se connecter</Link>
      </p>
    </form>
  );
}
