import React from "react";
import { Badge } from "./Badge";
import { markNotificationRead } from "../api";

interface NotificationItemProps {
  notification: {
    id: string;
    type: string;
    severity: string;
    title: string;
    message: string;
    read: boolean;
    created_at: string;
  };
  onRead?: (id: string) => void;
}

export const NotificationItem: React.FC<NotificationItemProps> = ({
  notification,
  onRead,
}) => {
  const handleRead = async () => {
    await markNotificationRead(notification.id);
    onRead?.(notification.id);
  };

  return (
    <div
      className={`p-3 rounded border ${notification.read ? "bg-gray-50 border-gray-200" : "bg-blue-50 border-blue-200"}`}
      onClick={handleRead}
      style={{ cursor: "pointer" }}
    >
      <div className="flex justify-between items-start mb-1">
        <span className="text-sm font-semibold text-gray-900">{notification.title}</span>
        <Badge variant={notification.severity as any}>
          {notification.severity}
        </Badge>
      </div>
      <p className="text-sm text-gray-700 mb-1">{notification.message}</p>
      <span className="text-xs text-gray-500">
        {new Date(notification.created_at).toLocaleString()}
        {notification.read ? " · read" : " · unread"}
      </span>
    </div>
  );
};
