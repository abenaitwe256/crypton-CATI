export type AutonomyMode =
  | "ai_market_observer"
  | "ai_assisted"
  | "semi_autonomous"
  | "fully_autonomous";

export type ProfitHandling = "reinvest" | "protected_reserve" | "withdrawable" | "custom";

export interface TradingConfig {
  customer_id: string;
  autonomy_mode: AutonomyMode;
  profit_handling: ProfitHandling;
  reinvest_percentage: number;
  reserve_percentage: number;
  withdrawable_percentage: number;
  live_trading_enabled: boolean;
}

export interface Balance {
  currency: string;
  total: number;
  available: number;
  locked: number;
}

export interface Portfolio {
  customer_id: string;
  balances: Record<string, Balance>;
  autonomy_mode: AutonomyMode;
  profit_handling: ProfitHandling;
  reinvest_percentage: number;
  reserve_percentage: number;
  withdrawable_percentage: number;
}

export interface Position {
  symbol: string;
  side: string;
  quantity: number;
  entry_price: number;
}

export interface Signal {
  id: string;
  symbol: string;
  exchange: string;
  account_id: string;
  decision: "buy" | "sell" | "hold" | "no_trade";
  entry_price: number | null;
  stop_loss: number | null;
  take_profit: number | null;
  position_size: number;
  confidence: "low" | "medium" | "high";
  created_at: string;
}

export interface Notification {
  id: string;
  type: string;
  severity: string;
  title: string;
  message: string;
  read: boolean;
  created_at: string;
  read_at: string | null;
}

export interface ExchangeConnection {
  provider: string;
  account_id: string;
  key_id: string;
  capabilities: string[];
  is_active: boolean;
  can_withdraw: boolean;
}

export interface AuthCredentials {
  email: string;
  password: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
}

export interface CustomerProfile {
  id: string;
  email: string;
  created_at: string;
}
