import { useState, useEffect } from "react";
import { useAuth } from "../contexts/AuthContext";
import { getSignals } from "../api";
import { Card } from "../components/Card";
import { Badge } from "../components/Badge";

export const Signals: React.FC = () => {
  const { user } = useAuth();
  const [signals, setSignals] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getSignals()
      .then((res) => setSignals(res.signals))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="p-8">Loading...</div>;

  return (
    <div className="p-6 space-y-6">
      <h1 className="text-2xl font-bold text-gray-900">Trading Signals</h1>
      <Card title="Recent Signals">
        <p className="text-xs text-gray-500 mb-4">
          Signals are advisory only. The deterministic risk engine has final veto.
        </p>
        <div className="overflow-x-auto">
          <table className="w-full text-left">
            <thead>
              <tr className="border-b text-gray-500">
                <th className="pb-2">Symbol</th>
                <th className="pb-2">Decision</th>
                <th className="pb-2">Confidence</th>
                <th className="pb-2">Position Size</th>
                <th className="pb-2">Created</th>
              </tr>
            </thead>
            <tbody>
              {signals.map((s: any) => (
                <tr key={s.id} className="border-b">
                  <td className="py-2">{s.symbol}</td>
                  <td className="py-2">{s.decision}</td>
                  <td className="py-2">{s.confidence}</td>
                  <td className="py-2">{s.position_size}</td>
                  <td className="py-2">{new Date(s.created_at).toLocaleString()}</td>
                </tr>
              ))}
              {signals.length === 0 && (
                <tr>
                  <td colSpan="5" className="py-2 text-gray-500 text-center">
                    No signals yet
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        <p className="mt-3 text-xs text-gray-500">
          Customer ID: {user?.id}
        </p>
      </Card>
    </div>
  );
};
