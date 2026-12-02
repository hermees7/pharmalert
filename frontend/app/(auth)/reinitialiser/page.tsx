"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { post } from "@/lib/api";

function ResetForm() {
  const router = useRouter();
  const token = useSearchParams().get("token") ?? "";
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    if (form.get("password") !== form.get("confirm")) {
      setError("Les deux mots de passe ne correspondent pas.");
      return;
    }
    try {
      await post("/auth/reset-password", { token, password: form.get("password") });
      router.replace("/connexion");
    } catch (err) {
      setError((err as Error).message);
    }
  }

  if (!token) {
    return <p className="text-sm text-red-700">Lien incomplet. Refaites une demande depuis « Mot de passe oublié ».</p>;
  }

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      <h1 className="text-xl font-bold">Nouveau mot de passe</h1>
      <div>
        <label className="label" htmlFor="password">Nouveau mot de passe (10 caractères minimum)</label>
        <input className="input" id="password" name="password" type="password" minLength={10} autoComplete="new-password" required />
      </div>
      <div>
        <label className="label" htmlFor="confirm">Confirmer</label>
        <input className="input" id="confirm" name="confirm" type="password" minLength={10} autoComplete="new-password" required />
      </div>
      {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
      <button className="btn-primary w-full">Enregistrer</button>
      <Link href="/connexion" className="block text-sm text-blue-700 hover:underline">Retour à la connexion</Link>
    </form>
  );
}

export default function ResetPasswordPage() {
  return (
    <Suspense fallback={<p className="text-sm text-slate-500">Chargement…</p>}>
      <ResetForm />
    </Suspense>
  );
}
