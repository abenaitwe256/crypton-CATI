import { useState, useEffect } from "react";
import { useAuth } from "../contexts/AuthContext";
import {
  getPortfolio,
  getPositions,
  getSignals,
  getNotifications,
  getUnreadCount,
} from "../api";
import { Card } from "../components/Card";
import { Badge } from "../components/Badge";
import { NotificationItem } from "../components/NotificationItem";
import type { Portfolio } from "../types";

export const Dashboard: React.FC = () => {
  const { user } = useAuth();
  const [portfolio, setPortfolio] = useState<Portfolio | null>(null);
  const [positions, setPositions] = useState<any[]>([]);
  const [signals, setSignals] = useState<any[]>([]);
  const [notifications, setNotifications] = useState<any[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const load = async () => {
      try {
        const [p, pos, sig, notifs, unread] = await Promise.all([
          getPortfolio(),
          getPositions(),
          getSignals(),
          getNotifications(true),
          getUnreadCount(),
        ]);
        setPortfolio(p);
        setPositions(pos.positions);
        setSignals(sig.signals);
        setNotifications(notifs);
        setUnreadCount(unread.unread_count);
      } catch (err) {
        console.error("Failed to load dashboard", err);
      } finally {
        setLoading(false);
      }
    };
    load();
  }, []);

  if (loading) return <div className="p-8">Loading...</div>;
  if (!portfolio) return <div className="p-8">No portfolio data</div>;

  return (
    <div className="p-6 space-y-6">
      <div className="flex justify-between items-start">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
          <p className="text-gray-600">Welcome back, {user?.email}</p>
        </div>
        <Badge variant={unreadCount > 0 ? "error" : "neutral"}>
          {unreadCount} unread
        </Badge>
      </div>

      <Card title="Portfolio Summary">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="bg-gray-50 p-4 rounded">
            <p className="text-xs text-gray-500">Autonomy Mode</p>
            <p className="text-lg font-semibold">{portfolio.autonomy_mode}</p>
          </div>
          <div className="bg-gray-50 p-4 rounded">
            <p className="text-xs text-gray-500">Profit Handling</p>
            <p className="text-lg font-semibold">{portfolio.profit_handling}</p>
          </div>
          <div className="bg-gray-50 p-4 rounded">
            <p className="text-xs text-gray-500">Live Trading</p>
                            <p className="text-lg font-semibold text-red-600">Disabled</p>
          </div>
        </div>
      </Card>

      <Card title="Balances">
        <div className="overflow-x-auto">
          <table className="w-full text-left">
            <thead>
              <tr className="border-b text-gray-500">
                <th className="pb-2">Currency</th>
                <th className="pb-2">Total</th>
                <th className="pb-2">Available</th>
                <th className="pb-2">Locked</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(portfolio.balances).map(([currency, b]) => (
                <tr key={currency} className="border-b">
                  <td className="py-2">{currency}</td>
                  <td className="py-2">{b.total}</td>
                  <td className="py-2">{b.available}</td>
                  <td className="py-2">{b.locked}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card title="Positions">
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
                  <td className="py-2">{p.side}</td>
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
      </Card>

      <Card title="Recent Signals">
        <div className="overflow-x-auto">
          <table className="w-full text-left">
            <thead>
              <tr className="border-b text-gray-500">
                <th className="pb-2">Symbol</th>
                <th className="pb-2">Decision</th>
                <th className="pb-2">Confidence</th>
                <th className="pb-2">Created</th>
              </tr>
            </thead>
            <tbody>
              {signals.map((s: any) => (
                <tr key={s.id} className="border-b">
                  <td className="py-2">{s.symbol}</td>
                  <td className="py-2">{s.decision}</td>
                  <td className="py-2">{s.confidence}</td>
                  <td className="py-2">{new Date(s.created_at).toLocaleString()}</td>
                </tr>
              ))}
              {signals.length === 0 && (
                <tr>
                  <td colSpan="4" className="py-2 text-gray-500 text-center">
                    No signals yet
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>

      <Card title="Notifications">
        <div className="max-h-60 overflow-y-auto space-y-2">
          {notifications.map((n: any) => (
            <NotificationItem key={n.id} notification={n} />
          ))}
          {notifications.length === 0 && (
            <p className="text-gray-500 text-sm text-center py-4">
              No notifications
            </p>
          )}
        </div>
      </Card>
    </div>
  );
};
