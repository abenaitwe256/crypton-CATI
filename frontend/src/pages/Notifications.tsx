import { useState, useEffect } from "react";
import { useAuth } from "../contexts/AuthContext";
import {
  getNotifications,
  markNotificationRead,
  markAllNotificationsRead,
  getUnreadCount,
} from "../api";
import { Card } from "../components/Card";
import { Button } from "../components/Button";
import { NotificationItem } from "../components/NotificationItem";
import { Badge } from "../components/Badge";

export const Notifications: React.FC = () => {
  const { user } = useAuth();
  const [notifications, setNotifications] = useState<any[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    load();
  }, []);

  const load = async () => {
    const [notifs, unread] = await Promise.all([
      getNotifications(false),
      getUnreadCount(),
    ]);
    setNotifications(notifs);
    setUnreadCount(unread.unread_count);
    setLoading(false);
  };

  const handleRead = async (id: string) => {
    await markNotificationRead(id);
    await load();
  };

  const handleReadAll = async () => {
    await markAllNotificationsRead();
    await load();
  };

  if (loading) return <div className="p-8">Loading...</div>;

  return (
    <div className="p-6 space-y-6">
      <div className="flex justify-between items-start">
        <h1 className="text-2xl font-bold text-gray-900">Notifications</h1>
        <div className="flex items-center gap-2">
          <Badge variant={unreadCount > 0 ? "error" : "neutral"}>
            {unreadCount} unread
          </Badge>
          <Button
            variant="outline"
            onClick={handleReadAll}
            disabled={unreadCount === 0}
          >
            Mark all read
          </Button>
        </div>
      </div>

      <Card title="Notification History">
        <div className="space-y-2">
          {notifications.map((n) => (
            <NotificationItem
              key={n.id}
              notification={n}
              onRead={() => handleRead(n.id)}
            />
          ))}
          {notifications.length === 0 && (
            <p className="text-gray-500 text-sm text-center py-8">
              No notifications
            </p>
          )}
        </div>
      </Card>
    </div>
  );
};
