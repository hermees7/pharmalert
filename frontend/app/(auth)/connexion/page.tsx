"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { post } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    setLoading(true);
    setError(null);
    try {
      await post("/auth/login", { email: form.get("email"), password: form.get("password") });
      router.replace("/tableau-de-bord");
    } catch (err) {
      setError((err as Error).message);
      setLoading(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      <h1 className="text-xl font-bold">Connexion</h1>
      <div>
        <label className="label" htmlFor="email">Email</label>
        <input className="input" id="email" name="email" type="email" autoComplete="email" required />
      </div>
      <div>
        <label className="label" htmlFor="password">Mot de passe</label>
        <input className="input" id="password" name="password" type="password" autoComplete="current-password" required />
      </div>
      {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
      <button className="btn-primary w-full" disabled={loading}>
        {loading ? "Connexion…" : "Se connecter"}
      </button>
      <div className="flex justify-between text-sm">
        <Link href="/mot-de-passe-oublie" className="text-blue-700 hover:underline">Mot de passe oublié ?</Link>
        <Link href="/inscription" className="text-blue-700 hover:underline">Créer un compte</Link>
      </div>
    </form>
  );
}
