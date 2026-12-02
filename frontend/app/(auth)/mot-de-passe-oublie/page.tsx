"use client";

import Link from "next/link";
import { useState } from "react";

import { post } from "@/lib/api";

export default function ForgotPasswordPage() {
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    try {
      const res = await post<{ message: string }>("/auth/forgot-password", { email: form.get("email") });
      setMessage(res.message);
      setError(null);
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      <h1 className="text-xl font-bold">Mot de passe oublié</h1>
      <p className="text-sm text-slate-600">Saisissez votre email : vous recevrez un lien valable 1 heure.</p>
      <div>
        <label className="label" htmlFor="email">Email</label>
        <input className="input" id="email" name="email" type="email" required />
      </div>
      {message && <p className="rounded-lg bg-green-50 p-3 text-sm text-green-800">{message}</p>}
      {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
      <button className="btn-primary w-full">Envoyer le lien</button>
      <Link href="/connexion" className="block text-sm text-blue-700 hover:underline">Retour à la connexion</Link>
    </form>
  );
}
