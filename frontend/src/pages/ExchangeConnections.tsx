import { useState, useEffect } from "react";
import { useAuth } from "../contexts/AuthContext";
import {
  validateConnection,
  createConnection,
  getConnection,
  disconnectExchange,
} from "../api";
import { Card } from "../components/Card";
import { Button } from "../components/Button";
import { Input } from "../components/Input";

export const ExchangeConnections: React.FC = () => {
  const { user } = useAuth();
  const [connection, setConnection] = useState<any | null>(null);
  const [loading, setLoading] = useState(false);
  const [form, setForm] = useState({
    provider: "binance",
    account_id: "",
    key_id: "",
    key_permissions: {
      can_read: true,
      can_trade: true,
      can_withdraw: false,
      can_margin: false,
      can_futures: false,
    },
  });
  const [validation, setValidation] = useState<any | null>(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    getConnection()
      .then(setConnection)
      .catch(() => setConnection(null));
  }, []);

  const validate = async () => {
    setError("");
    try {
      const res = await validateConnection({
        provider: form.provider,
        account_id: form.account_id,
        key_id: form.key_id,
        key_permissions: form.key_permissions,
      });
      setValidation(res);
      if (res.valid) {
        setMessage("Key permissions look valid");
      } else {
        setError(res.reason);
      }
    } catch (err: any) {
      setError(err.message || "Validation failed");
    }
  };

  const connect = async () => {
    setError("");
    setLoading(true);
    try {
      const res = await createConnection({
        provider: form.provider,
        account_id: form.account_id,
        key_id: form.key_id,
        key_permissions: form.key_permissions,
      });
      setConnection(res);
      setMessage("Exchange connected");
      setValidation(null);
    } catch (err: any) {
      setError(err.message || "Connection failed");
    } finally {
      setLoading(false);
    }
  };

  const disconnect = async () => {
    await disconnectExchange();
    setConnection(null);
    setMessage("Exchange disconnected");
  };

  return (
    <div className="p-6 space-y-6">
      <h1 className="text-2xl font-bold text-gray-900">Exchange Connections</h1>
      {message && <p className="text-green-600">{message}</p>}
      {error && <p className="text-red-600">{error}</p>}

      <Card title="Connect Exchange Account">
        <form onSubmit={(e) => { e.preventDefault(); connect(); }} className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Input
              label="Provider"
              type="text"
              value={form.provider}
              onChange={(e) => setForm({ ...form, provider: e.target.value })}
              disabled
            />
            <Input
              label="Account ID"
              type="text"
              value={form.account_id}
              onChange={(e) => setForm({ ...form, account_id: e.target.value })}
              required
            />
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Input
              label="API Key ID (not the secret)"
              type="text"
              value={form.key_id}
              onChange={(e) => setForm({ ...form, key_id: e.target.value })}
              required
            />
          </div>
          <div className="bg-gray-50 p-4 rounded">
            <p className="text-xs font-medium text-gray-600 mb-2">Key Permissions</p>
            <label className="flex items-center gap-2 mb-1">
              <input
                type="checkbox"
                checked={form.key_permissions.can_read}
                onChange={(e) =>
                  setForm({
                    ...form,
                    key_permissions: { ...form.key_permissions, can_read: e.target.checked },
                  })
                }
              />
              Read data
            </label>
            <label className="flex items-center gap-2 mb-1">
              <input
                type="checkbox"
                checked={form.key_permissions.can_trade}
                onChange={(e) =>
                  setForm({
                    ...form,
                    key_permissions: { ...form.key_permissions, can_trade: e.target.checked },
                  })
                }
              />
              Place trades
            </label>
            <label className="flex items-center gap-2 mb-1">
              <input
                type="checkbox"
                checked={form.key_permissions.can_withdraw}
                onChange={(e) =>
                  setForm({
                    ...form,
                    key_permissions: { ...form.key_permissions, can_withdraw: e.target.checked },
                  })
                }
              />
              Withdraw funds
              <span className="ml-2 text-xs text-red-600">(will be rejected)</span>
            </label>
          </div>
          <Button type="button" variant="outline" onClick={validate} disabled={loading}>
            Validate Key Permissions
          </Button>
          {validation && (
            <div className="mt-3 p-3 rounded border">
              <p className="text-sm">
                <span className="font-medium">Valid:</span>{" "}
                {validation.valid ? "Yes" : "No"}
              </p>
              <p className="text-sm">{validation.reason}</p>
            </div>
          )}
          <Button type="submit" variant="primary" loading={loading} className="w-full">
            Connect Exchange
          </Button>
        </form>
      </Card>

      {connection && (
        <Card title="Connected Exchange">
          <p className="text-sm text-gray-600">
            Provider: <span className="font-semibold">{connection.provider}</span>
          </p>
          <p className="text-sm text-gray-600">
            Account: <span className="font-semibold">{connection.account_id}</span>
          </p>
          <p className="text-sm text-gray-600">
            Key ID: <span className="font-semibold">{connection.key_id}</span>
          </p>
          <p className="text-sm text-gray-600">
            Capabilities: {connection.capabilities.join(", ")}
          </p>
          <p className="text-sm text-gray-600">
            Can Withdraw:{" "}
            <span className="text-red-600 font-semibold">No</span>
          </p>
          <Button variant="danger" onClick={disconnect} className="w-full">
            Disconnect
          </Button>
        </Card>
      )}
    </div>
  );
};
