"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { DemoTag, StatusBadge } from "@/components/StatusBadge";
import { api, formatDate, INTERVALS, patch, post, type Check, type Watch } from "@/lib/api";

export default function WatchHistoryPage() {
  const { id } = useParams<{ id: string }>();
  const [watch, setWatch] = useState<Watch | null>(null);
  const [history, setHistory] = useState<Check[]>([]);
  const [error, setError] = useState<string | null>(null);

  const fetchAll = useCallback(
    () => Promise.all([api<Watch>(`/watches/${id}`), api<Check[]>(`/watches/${id}/history`)]),
    [id],
  );
  const load = useCallback(
    () =>
      fetchAll().then(([w, h]) => {
        setWatch(w);
        setHistory(h);
      }),
    [fetchAll],
  );

  useEffect(() => {
    fetchAll()
      .then(([w, h]) => {
        setWatch(w);
        setHistory(h);
      })
      .catch((e) => setError(e.message));
  }, [fetchAll]);

  async function act(action: () => Promise<unknown>) {
    setError(null);
    try {
      await action();
      await load();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  if (error && !watch) return <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>;
  if (!watch) return <p className="text-sm text-slate-500">Chargement…</p>;
  const med = watch.medication;

  return (
    <div className="space-y-6">
      <Link href="/tableau-de-bord" className="text-sm text-blue-700 hover:underline">← Tableau de bord</Link>

      <div className="card space-y-4 p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h1 className="text-xl font-bold">{med.name}</h1>
            <p className="text-sm text-slate-500">
              {med.presentation} · CIP13 {med.cip13}
              {med.cip7 && ` · CIP7 ${med.cip7}`} · {med.laboratory}
            </p>
            <p className="mt-1 text-sm text-slate-700">
              Grossiste : <strong>{watch.wholesaler_name}</strong>
            </p>
          </div>
          <StatusBadge status={watch.current_status} demo={watch.is_demo} />
        </div>
        {watch.is_demo && (
          <p className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
            Les statuts ci-dessous proviennent du grossiste de démonstration : ils sont <strong>fictifs</strong>.
          </p>
        )}
        <dl className="grid grid-cols-2 gap-4 text-sm md:grid-cols-4">
          <div><dt className="text-slate-500">Dernière vérification</dt><dd>{formatDate(watch.last_checked_at)}</dd></div>
          <div><dt className="text-slate-500">Statut depuis</dt><dd>{formatDate(watch.current_status_since)}</dd></div>
          <div><dt className="text-slate-500">Dernier retour en stock</dt><dd>{formatDate(watch.last_back_in_stock_at)}</dd></div>
          <div><dt className="text-slate-500">Quantité visible</dt><dd>{watch.last_quantity ?? "—"}</dd></div>
        </dl>
        <div className="flex flex-wrap items-end gap-3">
          <div>
            <label className="label" htmlFor="interval">Fréquence</label>
            <select
              id="interval"
              className="input"
              value={watch.check_interval_minutes}
              onChange={(e) => act(() => patch(`/watches/${watch.id}`, { check_interval_minutes: Number(e.target.value) }))}
            >
              {INTERVALS.map((i) => (
                <option key={i.value} value={i.value}>{i.label}</option>
              ))}
            </select>
          </div>
          <label className="flex items-center gap-2 pb-2 text-sm">
            <input
              type="checkbox"
              className="h-4 w-4 accent-blue-600"
              checked={watch.notifications_enabled}
              onChange={(e) => act(() => patch(`/watches/${watch.id}`, { notifications_enabled: e.target.checked }))}
            />
            Alertes email
          </label>
          <button className="btn-secondary" onClick={() => act(() => post(`/watches/${watch.id}/check`))}>Vérifier maintenant</button>
          {watch.order_url && (
            <a className="btn-primary" href={watch.order_url} target="_blank" rel="noopener noreferrer">Commander chez le grossiste</a>
          )}
        </div>
        {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
      </div>

      <div className="card overflow-hidden">
        <h2 className="border-b border-slate-100 px-4 py-3 font-semibold">Historique des vérifications</h2>
        {history.length === 0 ? (
          <p className="p-4 text-sm text-slate-500">Aucune vérification pour l&apos;instant.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-2">Date et heure</th>
                  <th className="px-4 py-2">Statut</th>
                  <th className="px-4 py-2">Quantité</th>
                  <th className="px-4 py-2">Détail</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {history.map((c) => (
                  <tr key={c.id} className={c.back_in_stock ? "bg-green-50" : ""}>
                    <td className="whitespace-nowrap px-4 py-2">{formatDate(c.checked_at)}</td>
                    <td className="px-4 py-2">
                      <span className="flex items-center gap-2">
                        <StatusBadge status={c.status} />
                        {c.is_demo && <DemoTag />}
                        {c.back_in_stock && <span className="text-xs font-semibold text-green-700">Retour en stock</span>}
                      </span>
                    </td>
                    <td className="px-4 py-2">{c.quantity ?? "—"}</td>
                    <td className="px-4 py-2 text-xs text-slate-500">{c.error ?? c.raw_label ?? ""}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
