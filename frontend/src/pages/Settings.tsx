import { useState, useEffect } from "react";
import { useAuth } from "../contexts/AuthContext";
import {
  getTradingConfig,
  setAutonomyMode,
  setProfitPolicy,
} from "../api";
import { Card } from "../components/Card";
import { Button } from "../components/Button";
import { Input } from "../components/Input";
import type { AutonomyMode, ProfitHandling, TradingConfig } from "../types";

const MODES: AutonomyMode[] = [
  "ai_market_observer",
  "ai_assisted",
  "semi_autonomous",
  "fully_autonomous",
];

const HANDLINGS: ProfitHandling[] = [
  "reinvest",
  "protected_reserve",
  "withdrawable",
  "custom",
];

export const Settings: React.FC = () => {
  const { user } = useAuth();
  const [config, setConfig] = useState<TradingConfig | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");

  useEffect(() => {
    getTradingConfig()
      .then(setConfig)
      .finally(() => setLoading(false));
  }, []);

  const handleModeChange = async (mode: AutonomyMode) => {
    setSaving(true);
    try {
      const updated = await setAutonomyMode(mode);
      setConfig(updated);
      setMessage("Autonomy mode updated");
      setTimeout(() => setMessage(""), 3000);
    } catch (err: any) {
      setMessage(err.message || "Failed to update mode");
    } finally {
      setSaving(false);
    }
  };

  const handleProfitChange = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const updated = await setProfitPolicy({
        handling: config!.profit_handling,
        reinvest_percentage: config!.reinvest_percentage,
        reserve_percentage: config!.reserve_percentage,
        withdrawable_percentage: config!.withdrawable_percentage,
      });
      setConfig(updated);
      setMessage("Profit policy updated");
      setTimeout(() => setMessage(""), 3000);
    } catch (err: any) {
      setMessage(err.message || "Failed to update policy");
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <div className="p-8">Loading...</div>;
  if (!config) return <div className="p-8">No config data</div>;

  return (
    <div className="p-6 space-y-6">
      <h1 className="text-2xl font-bold text-gray-900">Settings</h1>
      {message && <p className="text-green-600">{message}</p>}

      <Card title="Trading Autonomy Mode">
        <p className="text-sm text-gray-600 mb-4">
          Select how CATI executes trades on your behalf.
        </p>
        {MODES.map((mode) => (
          <button
            key={mode}
            onClick={() => handleModeChange(mode)}
            className={`w-full py-3 px-4 rounded border text-left transition-colors ${
              config.autonomy_mode === mode
                ? "bg-blue-100 border-blue-500 text-blue-800 font-semibold"
                : "bg-white border-gray-200 hover:bg-gray-50 text-gray-700"
            }`}
          >
            {mode.replace(/_/g, " ").toUpperCase()}
          </button>
        ))}
      </Card>

      <Card title="Profit Handling Policy">
        <p className="text-sm text-gray-600 mb-4">
          How realized profits are allocated.
        </p>
        <form onSubmit={handleProfitChange} className="space-y-4">
          <div>
            <label className="block text-sm font-medium mb-2">Handling</label>
            <select
              value={config.profit_handling}
              onChange={(e) => {
                setConfig({
                  ...config,
                  profit_handling: e.target.value as ProfitHandling,
                });
              }}
              className="w-full px-3 py-2 border rounded"
            >
              {HANDLINGS.map((h) => (
                <option key={h} value={h}>
                  {h.replace(/_/g, " ").toUpperCase()}
                </option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-3 gap-4">
            <Input
              label="Reinvest %"
              type="number"
              value={config.reinvest_percentage}
              onChange={(e) =>
                setConfig({ ...config, reinvest_percentage: Number(e.target.value) })
              }
            />
            <Input
              label="Reserve %"
              type="number"
              value={config.reserve_percentage}
              onChange={(e) =>
                setConfig({ ...config, reserve_percentage: Number(e.target.value) })
              }
            />
            <Input
              label="Withdrawable %"
              type="number"
              value={config.withdrawable_percentage}
              onChange={(e) =>
                setConfig({
                  ...config,
                  withdrawable_percentage: Number(e.target.value),
                })
              }
            />
          </div>
          <p className="text-xs text-gray-500">
            Percentages must sum to 100 for custom handling.
          </p>
          <Button type="submit" variant="primary" loading={saving} className="w-full">
            Save Profit Policy
          </Button>
        </form>
      </Card>

      <Card title="Account">
        <p className="text-sm text-gray-600">Email: {user?.email}</p>
        <p className="text-sm text-gray-600">
          Customer ID: {user?.id}
        </p>
      </Card>
    </div>
  );
};
