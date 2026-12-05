import { useState, useEffect } from "react";
import { useAuth } from "../contexts/AuthContext";
import { getPositions } from "../api";
import { Card } from "../components/Card";
import { Badge } from "../components/Badge";

export const Positions: React.FC = () => {
  const { user } = useAuth();
  const [positions, setPositions] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getPositions()
      .then((res) => setPositions(res.positions))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="p-8">Loading...</div>;

  return (
    <div className="p-6 space-y-6">
      <h1 className="text-2xl font-bold text-gray-900">Positions</h1>
      <Card title="Open Positions">
        <div className="overflow-x-auto">
          <table className="w-full text-left">
            <thead>
              <tr className="border-b text-gray-500">
                <th className="pb-2">Symbol</th>
                <th className="pb-2">Side</th>
                <th className="pb-2">Quantity</th>
                <th className="pb-2">Entry Price</th>
              </tr>
            </thead>
            <tbody>
              {positions.map((p: any) => (
                <tr key={`${p.symbol}-${p.side}`} className="border-b">
                  <td className="py-2">{p.symbol}</td>
                  <td className="py-2">
                    <Badge variant={p.side === "buy" ? "success" : "warning"}>
                      {p.side}
                    </Badge>
                  </td>
                  <td className="py-2">{p.quantity}</td>
                  <td className="py-2">{p.entry_price}</td>
                </tr>
              ))}
              {positions.length === 0 && (
                <tr>
                  <td colSpan="4" className="py-2 text-gray-500 text-center">
                    No open positions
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
