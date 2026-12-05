import type {
  AuthCredentials,
  AuthResponse,
  CustomerProfile,
  ExchangeConnection,
  Notification,
  Portfolio,
  Position,
  ProfitHandling,
  Signal,
  TradingConfig,
} from "./types";

const API_BASE = import.meta.env.REACT_APP_API_BASE || "http://localhost:8000";

let token: string | null = null;

export function setAuthToken(t: string | null) {
  token = t;
}

function headers(): HeadersInit {
  const h: HeadersInit = { "Content-Type": "application/json" };
  if (token) {
    h["Authorization"] = `Bearer ${token}`;
  }
  return h;
}

async function request<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: { ...headers(), ...options.headers },
  });
  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new Error(`${res.status} ${body}`);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json();
}

/* Auth */
export async function register(creds: AuthCredentials): Promise<CustomerProfile> {
  return request<CustomerProfile>("/v1/auth/register", {
    method: "POST",
    body: JSON.stringify(creds),
  });
}

export async function login(creds: AuthCredentials): Promise<AuthResponse> {
  return request<AuthResponse>("/v1/auth/login", {
    method: "POST",
    body: JSON.stringify(creds),
  });
}

export async function getMe(): Promise<CustomerProfile> {
  return request<CustomerProfile>("/v1/auth/me");
}

/* Trading config */
export async function getTradingConfig(): Promise<TradingConfig> {
  return request<TradingConfig>("/v1/trading/config");
}

export async function setAutonomyMode(mode: string): Promise<TradingConfig> {
  return request<TradingConfig>("/v1/trading/config/autonomy", {
    method: "POST",
    body: JSON.stringify({ mode }),
  });
}

export async function setProfitPolicy(payload: {
  handling: ProfitHandling;
  reinvest_percentage: number;
  reserve_percentage: number;
  withdrawable_percentage: number;
}): Promise<TradingConfig> {
  return request<TradingConfig>("/v1/trading/config/profit-policy", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

/* Dashboard */
export async function getPortfolio(): Promise<Portfolio> {
  return request<Portfolio>("/v1/dashboard/portfolio");
}

export async function getPositions(): Promise<{ positions: Position[] }> {
  return request<{ positions: Position[] }>("/v1/dashboard/positions");
}

export async function getTradeHistory(): Promise<{ trades: unknown[] }> {
  return request<{ trades: unknown[] }>("/v1/dashboard/trade-history");
}

export async function getSignals(): Promise<{ signals: Signal[] }> {
  return request<{ signals: Signal[] }>("/v1/dashboard/signals");
}

/* Notifications */
export async function getNotifications(unreadOnly = false): Promise<Notification[]> {
  const qs = unreadOnly ? "?unread_only=true" : "";
  return request<Notification[]>(`/v1/notifications${qs}`);
}

export async function markNotificationRead(id: string): Promise<{ status: string }> {
  return request<{ status: string }>(`/v1/notifications/${id}/read`, {
    method: "POST",
  });
}

export async function markAllNotificationsRead(): Promise<{
  status: string;
  count: number;
}> {
  return request<{ status: string; count: number }>("/v1/notifications/read-all", {
    method: "POST",
  });
}

export async function getUnreadCount(): Promise<{ unread_count: number }> {
  return request<{ unread_count: number }>("/v1/notifications/unread-count");
}

/* Exchange connections */
export async function validateConnection(payload: {
  provider: string;
  account_id: string;
  key_id: string;
  key_permissions: Record<string, unknown>;
}): Promise<{
  valid: boolean;
  reason: string;
  has_withdrawal_permission: boolean;
  permitted_capabilities: string[];
}> {
  return request(
    "/v1/exchange-connections/validate",
    { method: "POST", body: JSON.stringify(payload) }
  );
}

export async function createConnection(payload: {
  provider: string;
  account_id: string;
  key_id: string;
  key_permissions: Record<string, unknown>;
}): Promise<ExchangeConnection> {
  return request<ExchangeConnection>("/v1/exchange-connections", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getConnection(): Promise<ExchangeConnection> {
  return request<ExchangeConnection>("/v1/exchange-connections");
}

export async function disconnectExchange(): Promise<void> {
  return request<void>("/v1/exchange-connections", { method: "DELETE" });
}
