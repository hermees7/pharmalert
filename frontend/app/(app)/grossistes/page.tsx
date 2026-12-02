"use client";

import { useCallback, useEffect, useState } from "react";

import { DemoTag } from "@/components/StatusBadge";
import { api, del, formatDate, patch, post, type Wholesaler, type WholesalerAccount } from "@/lib/api";

export default function WholesalersPage() {
  const [wholesalers, setWholesalers] = useState<Wholesaler[]>([]);
  const [accounts, setAccounts] = useState<WholesalerAccount[]>([]);
  const [adding, setAdding] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const fetchAll = () =>
    Promise.all([api<Wholesaler[]>("/wholesalers"), api<WholesalerAccount[]>("/wholesalers/accounts")]);
  const apply = ([w, a]: [Wholesaler[], WholesalerAccount[]]) => {
    setWholesalers(w);
    setAccounts(a);
  };
  const load = useCallback(() => fetchAll().then(apply), []);

  useEffect(() => {
    fetchAll()
      .then(apply)
      .catch((e) => setError(e.message));
  }, []);

  async function addAccount(e: React.FormEvent<HTMLFormElement>, code: string) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    try {
      await post("/wholesalers/accounts", {
        wholesaler_code: code,
        label: form.get("label") ?? "",
        username: form.get("username") || null,
        password: form.get("password") || null,
      });
      setAdding(null);
      setError(null);
      await load();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Grossistes</h1>
        <p className="text-sm text-slate-500">
          Vos identifiants sont chiffrés (AES-256) et ne sont jamais réaffichés. Ils servent uniquement aux vérifications
          autorisées par chaque grossiste.
        </p>
      </div>
      {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}

      {wholesalers.map((w) => {
        const own = accounts.filter((a) => a.wholesaler_code === w.code);
        return (
          <div key={w.code} className="card space-y-3 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <h2 className="font-semibold">{w.name}</h2>
                {w.is_demo && <DemoTag />}
                {w.enabled ? (
                  <span className="rounded-full bg-green-50 px-2 py-0.5 text-xs font-medium text-green-800">Actif</span>
                ) : (
                  <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">En attente d&apos;autorisation</span>
                )}
              </div>
              {w.requires_credentials && (
                <button className="btn-secondary px-3 py-1.5 text-xs" onClick={() => setAdding(adding === w.code ? null : w.code)}>
                  + Ajouter un compte
                </button>
              )}
            </div>
            {w.disabled_reason && <p className="text-sm text-slate-600">{w.disabled_reason}</p>}
            {w.is_demo && (
              <p className="text-sm text-amber-800">
                Grossiste fictif, sans identifiants, pour essayer le service. Ses statuts ne correspondent à aucun stock réel.
              </p>
            )}
            {w.enabled && <p className="text-xs text-slate-500">Fréquence maximale autorisée : toutes les {w.min_interval_minutes} min.</p>}

            {adding === w.code && (
              <form onSubmit={(e) => addAccount(e, w.code)} className="grid gap-3 rounded-lg bg-slate-50 p-3 md:grid-cols-3">
                <input className="input" name="label" placeholder="Libellé (ex. compte officine)" />
                <input className="input" name="username" placeholder="Identifiant" autoComplete="off" required />
                <input className="input" name="password" type="password" placeholder="Mot de passe" autoComplete="new-password" required />
                <p className="text-xs text-slate-500 md:col-span-2">
                  Si possible, utilisez un identifiant dédié fourni par le grossiste pour la surveillance automatique.
                </p>
                <button className="btn-primary">Enregistrer</button>
              </form>
            )}

            {own.length > 0 && (
              <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200">
                {own.map((a) => (
                  <li key={a.id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-sm">
                    <div>
                      <div className="font-medium">{a.label}</div>
                      <div className="text-xs text-slate-500">
                        {a.has_credentials ? "Identifiants enregistrés (chiffrés)" : "Sans identifiants"} · Dernier succès :{" "}
                        {formatDate(a.last_success_at)}
                      </div>
                      {a.last_error && <div className="text-xs text-red-700">{a.last_error}</div>}
                    </div>
                    <div className="flex gap-2">
                      <button
                        className="btn-secondary px-2.5 py-1 text-xs"
                        onClick={() => patch(`/wholesalers/accounts/${a.id}`, { is_active: !a.is_active }).then(load)}
                      >
                        {a.is_active ? "Suspendre" : "Réactiver"}
                      </button>
                      <button
                        className="btn-danger px-2.5 py-1 text-xs"
                        onClick={() => window.confirm("Supprimer ce compte et ses identifiants ?") && del(`/wholesalers/accounts/${a.id}`).then(load)}
                      >
                        Supprimer
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        );
      })}

      <p className="text-xs text-slate-500">
        Alliance Healthcare, CERP et d&apos;autres grossistes seront ajoutés dans une prochaine version.
      </p>
    </div>
  );
}
