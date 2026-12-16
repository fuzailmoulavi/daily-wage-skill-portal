import { Bell, CheckCheck, X } from "lucide-react";
import type { NotificationItem } from "../types";

interface Props {
  isOpen: boolean;
  onClose: () => void;
  notifications: NotificationItem[];
  onMarkRead: (id: number) => void;
  onMarkAllRead: () => void;
}

export function NotificationsDrawer({
  isOpen,
  onClose,
  notifications,
  onMarkRead,
  onMarkAllRead,
}: Props) {
  if (!isOpen) return null;
  const unreadCount = notifications.filter((n) => !n.is_read).length;

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true">
      <div className="modal-card">
        <div className="modal-header">
          <div className="row-gap">
            <Bell size={18} />
            <h2>Notifications ({unreadCount} unread)</h2>
          </div>
          <div className="row-gap">
            {unreadCount > 0 && (
              <button type="button" className="btn-ghost-sm" onClick={onMarkAllRead}>
                <CheckCheck size={14} /> Mark all read
              </button>
            )}
            <button type="button" className="icon-btn" onClick={onClose} aria-label="Close">
              <X size={20} />
            </button>
          </div>
        </div>

        {notifications.length === 0 ? (
          <p className="empty-text">No notifications yet for this account.</p>
        ) : (
          <div className="notif-list">
            {notifications.map((item) => (
              <div
                key={item.id}
                className={`notif-item ${item.is_read ? "read" : "unread"}`}
              >
                <div className="notif-top">
                  <strong>{item.title}</strong>
                  <span className="tag-soft">{item.type.replaceAll("_", " ")}</span>
                </div>
                <p>{item.message}</p>
                {!item.is_read && (
                  <button
                    type="button"
                    className="btn-link"
                    onClick={() => onMarkRead(item.id)}
                  >
                    Mark as read
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
