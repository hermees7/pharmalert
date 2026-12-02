"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { BarcodeScanner } from "@/components/BarcodeScanner";
import { DemoTag } from "@/components/StatusBadge";
import { api, INTERVALS, post, type Medication, type Wholesaler } from "@/lib/api";

function Field({ label, value }: { label: string; value: string | null | undefined }) {
  return (
    <div>
      <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className="text-sm text-slate-900">{value || "—"}</dd>
    </div>
  );
}

export default function AddMedicationPage() {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Medication[]>([]);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [selected, setSelected] = useState<Medication | null>(null);
  const [scanning, setScanning] = useState(false);
  const [wholesalers, setWholesalers] = useState<Wholesaler[]>([]);
  const [chosen, setChosen] = useState<string[]>([]);
  const [checkInterval, setCheckInterval] = useState(120);
  const [notifications, setNotifications] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<Wholesaler[]>("/wholesalers").then((list) => {
      setWholesalers(list);
      setChosen(list.filter((w) => w.enabled).map((w) => w.code));
    });
  }, []);

  const search = useCallback(async (q: string) => {
    if (q.trim().length < 2) {
      setResults([]);
      return;
    }
    try {
      const found = await api<Medication[]>(`/medications/search?q=${encodeURIComponent(q.trim())}`);
      setResults(found);
      setSearchError(found.length === 0 ? "Aucun médicament trouvé dans la base publique des médicaments." : null);
      if (found.length === 1 && /^[\d()\s]+$/.test(q.trim())) setSelected(found[0]);
    } catch (e) {
      setResults([]);
      setSearchError((e as Error).message);
    }
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => search(query), 250);
    return () => clearTimeout(timer);
  }, [query, search]);

  const onScan = useCallback((code: string) => {
    setScanning(false);
    setQuery(code);
  }, []);

  async function save() {
    if (!selected) return;
    setSaving(true);
    setError(null);
    try {
      await post("/watches", {
        medication_id: selected.id,
        wholesaler_codes: chosen,
        check_interval_minutes: checkInterval,
        notifications_enabled: notifications,
      });
      router.push("/tableau-de-bord");
    } catch (e) {
      setError((e as Error).message);
      setSaving(false);
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <h1 className="text-2xl font-bold">Ajouter un médicament à surveiller</h1>

      <div className="card space-y-3 p-4">
        <label className="label" htmlFor="q">Nom commercial, code CIP7, CIP13 ou EAN-13</label>
        <div className="flex gap-2">
          <input
            id="q"
            className="input"
            autoFocus
            placeholder="ex. amoxicilline 1 g, 3400930000000…"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setSelected(null);
            }}
          />
          <button className="btn-secondary shrink-0" onClick={() => setScanning(true)}>Scanner</button>
        </div>
        {searchError && <p className="text-sm text-slate-500">{searchError}</p>}
        {!selected && results.length > 0 && (
          <ul className="max-h-96 divide-y divide-slate-100 overflow-auto rounded-lg border border-slate-200">
            {results.map((m) => (
              <li key={m.id}>
                <button className="w-full px-3 py-2 text-left hover:bg-blue-50" onClick={() => setSelected(m)}>
                  <div className="text-sm font-medium">{m.name}</div>
                  <div className="text-xs text-slate-500">
                    {m.presentation} · CIP13 {m.cip13}
                    {!m.is_marketed && <span className="ml-2 text-red-700">Arrêt de commercialisation</span>}
                  </div>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>

      {selected && (
        <div className="card space-y-5 p-4">
          <div>
            <h2 className="text-lg font-semibold">{selected.name}</h2>
            <p className="text-xs text-slate-500">
              Correspondance vérifiée dans la Base de données publique des médicaments.
            </p>
          </div>
          <dl className="grid grid-cols-2 gap-4 md:grid-cols-3">
            <Field label="DCI" value={selected.dci} />
            <Field label="Dosage" value={selected.dosage} />
            <Field label="Forme" value={selected.form} />
            <Field label="Laboratoire" value={selected.laboratory} />
            <Field label="Conditionnement" value={selected.presentation} />
            <Field label="Commercialisation" value={selected.marketing_status} />
            <Field label="CIP7" value={selected.cip7} />
            <Field label="CIP13" value={selected.cip13} />
            <Field label="EAN-13" value={selected.ean13} />
          </dl>
          {selected.ansm_status && (
            <p className="rounded-lg bg-red-50 p-3 text-sm text-red-800">Signalement ANSM : {selected.ansm_status}</p>
          )}
          {!selected.is_marketed && (
            <p className="rounded-lg bg-slate-100 p-3 text-sm text-slate-700">
              Cette présentation est déclarée en arrêt de commercialisation : elle ne reviendra probablement pas en stock.
            </p>
          )}

          <fieldset>
            <legend className="label">Grossistes à surveiller</legend>
            <div className="space-y-2">
              {wholesalers.map((w) => (
                <label key={w.code} className="flex items-start gap-2 rounded-lg border border-slate-200 p-3 text-sm">
                  <input
                    type="checkbox"
                    className="mt-0.5 h-4 w-4 accent-blue-600"
                    checked={chosen.includes(w.code)}
                    onChange={(e) =>
                      setChosen(e.target.checked ? [...chosen, w.code] : chosen.filter((c) => c !== w.code))
                    }
                  />
                  <span>
                    <span className="flex items-center gap-2 font-medium">
                      {w.name} {w.is_demo && <DemoTag />}
                    </span>
                    {!w.enabled && <span className="block text-xs text-slate-500">{w.disabled_reason} La surveillance démarrera dès l&apos;autorisation.</span>}
                    {w.is_demo && <span className="block text-xs text-amber-800">Statuts fictifs, pour découvrir le service.</span>}
                  </span>
                </label>
              ))}
            </div>
          </fieldset>

          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <label className="label" htmlFor="interval">Fréquence de vérification</label>
              <select id="interval" className="input" value={checkInterval} onChange={(e) => setCheckInterval(Number(e.target.value))}>
                {INTERVALS.map((i) => (
                  <option key={i.value} value={i.value}>{i.label}</option>
                ))}
              </select>
              <p className="mt-1 text-xs text-slate-500">Plafonnée selon ce qu&apos;autorise chaque grossiste.</p>
            </div>
            <label className="flex items-center gap-2 self-center text-sm">
              <input type="checkbox" className="h-4 w-4 accent-blue-600" checked={notifications} onChange={(e) => setNotifications(e.target.checked)} />
              M&apos;envoyer un email au retour en stock
            </label>
          </div>

          {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
          <div className="flex gap-2">
            <button className="btn-primary" onClick={save} disabled={saving || chosen.length === 0}>
              {saving ? "Ajout…" : "Surveiller ce médicament"}
            </button>
            <button className="btn-secondary" onClick={() => setSelected(null)}>Changer</button>
          </div>
        </div>
      )}

      {scanning && <BarcodeScanner onResult={onScan} onClose={() => setScanning(false)} />}
    </div>
  );
}
