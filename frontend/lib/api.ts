// Client HTTP de l'API PharmAlerte. Toutes les requêtes passent par /api (même origine).

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`/api${path}`, {
    ...options,
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      // En-tête anti-CSRF exigé par l'API pour toute modification.
      "X-Requested-With": "pharmalerte",
      ...(options.headers ?? {}),
    },
  });
  if (response.status === 204) return undefined as T;
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    let message = "Une erreur est survenue.";
    if (body?.detail) {
      message = Array.isArray(body.detail)
        ? body.detail.map((d: { msg: string }) => d.msg).join(" ")
        : String(body.detail);
    }
    throw new ApiError(response.status, message);
  }
  return body as T;
}

export const post = <T>(path: string, data?: unknown) =>
  api<T>(path, { method: "POST", body: data === undefined ? undefined : JSON.stringify(data) });
export const patch = <T>(path: string, data: unknown) =>
  api<T>(path, { method: "PATCH", body: JSON.stringify(data) });
export const del = (path: string) => api<void>(path, { method: "DELETE" });

// --- Types -----------------------------------------------------------------------------

export type User = {
  id: number;
  email: string;
  full_name: string;
  notification_email: string;
  pharmacy_name: string;
};

export type Medication = {
  id: number;
  cip13: string;
  ean13: string;
  cip7: string | null;
  name: string;
  presentation: string;
  dci: string;
  dosage: string;
  form: string;
  laboratory: string;
  marketing_status: string;
  is_marketed: boolean;
  ansm_status: string | null;
  source: string;
};

export type Wholesaler = {
  code: string;
  name: string;
  requires_credentials: boolean;
  is_demo: boolean;
  enabled: boolean;
  min_interval_minutes: number;
  disabled_reason: string | null;
};

export type WholesalerAccount = {
  id: number;
  wholesaler_code: string;
  label: string;
  has_credentials: boolean;
  is_active: boolean;
  last_success_at: string | null;
  last_error: string | null;
};

export type Watch = {
  id: number;
  medication: Medication;
  wholesaler_code: string;
  wholesaler_name: string;
  wholesaler_account_id: number | null;
  notifications_enabled: boolean;
  check_interval_minutes: number;
  effective_interval_minutes: number;
  current_status: string | null;
  current_status_since: string | null;
  previous_status: string | null;
  last_quantity: number | null;
  last_checked_at: string | null;
  last_back_in_stock_at: string | null;
  order_url: string | null;
  is_demo: boolean;
  last_error: string | null;
};

export type Check = {
  id: number;
  checked_at: string;
  wholesaler_code: string;
  status: string;
  quantity: number | null;
  raw_label: string | null;
  error: string | null;
  status_changed: boolean;
  back_in_stock: boolean;
  is_demo: boolean;
};

export type Dashboard = {
  total_watched_medications: number;
  total_watches: number;
  available: number;
  unavailable: number;
  uncertain: number;
  recently_changed: number;
  last_sync_at: string | null;
  demo_watches: number;
};

export function formatDate(value: string | null): string {
  if (!value) return "—";
  return new Date(value).toLocaleString("fr-FR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export const INTERVALS = [
  { value: 30, label: "Toutes les 30 minutes" },
  { value: 60, label: "Toutes les heures" },
  { value: 120, label: "Toutes les 2 heures (par défaut)" },
  { value: 240, label: "Toutes les 4 heures" },
  { value: 360, label: "Toutes les 6 heures" },
  { value: 0, label: "Vérification manuelle uniquement" },
];
