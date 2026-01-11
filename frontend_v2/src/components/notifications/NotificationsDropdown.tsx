import { useState } from 'react';
import { Bell, Mail, FileText, Calendar, Rocket, Briefcase } from 'lucide-react';
import { cn } from '@/lib/utils';

export interface Notification {
  id: string;
  type: 'reply' | 'draft' | 'interview' | 'jobs' | 'funding';
  title: string;
  description: string;
  time: string;
  read: boolean;
  companyName?: string;
  contactName?: string;
}

// Mock notifications data
const mockNotifications: Notification[] = [
  {
    id: '1',
    type: 'reply',
    title: 'Sarah Chen replied to your email',
    description: '"Thanks for reaching out! I\'d be happy to..."',
    time: '2h ago',
    read: false,
    contactName: 'Sarah Chen',
    companyName: 'Stripe',
  },
  {
    id: '2',
    type: 'draft',
    title: 'Draft ready: Mike Rodriguez',
    description: 'Step 1 of Initial Outreach',
    time: '4h ago',
    read: false,
    contactName: 'Mike Rodriguez',
    companyName: 'Stripe',
  },
  {
    id: '3',
    type: 'interview',
    title: 'Interview reminder',
    description: 'Notion - Round 2 with Sarah Lee, 2pm',
    time: 'Tomorrow',
    read: false,
    companyName: 'Notion',
  },
  {
    id: '4',
    type: 'jobs',
    title: 'Stripe posted 12 new jobs',
    description: 'Including 3 matching your profile',
    time: 'Yesterday',
    read: true,
    companyName: 'Stripe',
  },
  {
    id: '5',
    type: 'funding',
    title: 'Vercel raised $250M Series E',
    description: 'May be expanding their engineering team',
    time: 'Yesterday',
    read: true,
    companyName: 'Vercel',
  },
];

const getNotificationIcon = (type: Notification['type']) => {
  switch (type) {
    case 'reply':
      return <Mail className="h-4 w-4" />;
    case 'draft':
      return <FileText className="h-4 w-4" />;
    case 'interview':
      return <Calendar className="h-4 w-4" />;
    case 'jobs':
      return <Briefcase className="h-4 w-4" />;
    case 'funding':
      return <Rocket className="h-4 w-4" />;
  }
};

interface NotificationsDropdownProps {
  isOpen: boolean;
  onClose: () => void;
}

export function NotificationsDropdown({ isOpen, onClose }: NotificationsDropdownProps) {
  const [notifications, setNotifications] = useState<Notification[]>(mockNotifications);

  const unreadCount = notifications.filter((n) => !n.read).length;
  const newNotifications = notifications.filter((n) => !n.read);
  const earlierNotifications = notifications.filter((n) => n.read);

  const markAllRead = () => {
    setNotifications(notifications.map((n) => ({ ...n, read: true })));
  };

  const markAsRead = (id: string) => {
    setNotifications(
      notifications.map((n) =>
        n.id === id ? { ...n, read: true } : n
      )
    );
  };

  return (
    <>
      {/* Backdrop */}
      <div
        className={cn(
          "fixed inset-0 z-40 transition-opacity duration-200",
          isOpen ? "opacity-100" : "opacity-0 pointer-events-none"
        )}
        onClick={onClose}
      />

      {/* Dropdown */}
      <div
        className={cn(
          "absolute right-0 top-full mt-1 w-96 rounded-md border border-border bg-surface shadow-lg z-50 max-h-[480px] flex flex-col",
          "transition-all duration-200 origin-top-right",
          isOpen
            ? "opacity-100 scale-100 translate-y-0"
            : "opacity-0 scale-95 -translate-y-2 pointer-events-none"
        )}
      >
        {/* Header */}
        <div className="flex items-center justify-between px-4 py-3 border-b border-border">
          <h3 className="text-sm font-medium text-primary">Notifications</h3>
          {unreadCount > 0 && (
            <button
              onClick={markAllRead}
              className="text-xs text-accent hover:text-accent-hover transition-colors"
            >
              Mark all read
            </button>
          )}
        </div>

        {/* Notifications list */}
        <div className="flex-1 overflow-y-auto">
          {/* New notifications */}
          {newNotifications.length > 0 && (
            <div>
              <div className="px-4 py-2 bg-elevated/50">
                <span className="text-xs font-medium text-secondary uppercase tracking-wide">
                  New
                </span>
              </div>
              {newNotifications.map((notification) => (
                <NotificationItem
                  key={notification.id}
                  notification={notification}
                  onRead={() => markAsRead(notification.id)}
                />
              ))}
            </div>
          )}

          {/* Earlier notifications */}
          {earlierNotifications.length > 0 && (
            <div>
              <div className="px-4 py-2 bg-elevated/50">
                <span className="text-xs font-medium text-secondary uppercase tracking-wide">
                  Earlier
                </span>
              </div>
              {earlierNotifications.map((notification) => (
                <NotificationItem
                  key={notification.id}
                  notification={notification}
                  onRead={() => markAsRead(notification.id)}
                />
              ))}
            </div>
          )}

          {/* Empty state */}
          {notifications.length === 0 && (
            <div className="p-8 text-center">
              <Bell className="h-8 w-8 text-muted mx-auto mb-3" />
              <p className="text-sm text-secondary">No notifications yet</p>
            </div>
          )}
        </div>
      </div>
    </>
  );
}

interface NotificationItemProps {
  notification: Notification;
  onRead: () => void;
}

function NotificationItem({ notification, onRead }: NotificationItemProps) {
  return (
    <button
      className={cn(
        'w-full text-left px-4 py-3 hover:bg-elevated transition-colors flex gap-3',
        !notification.read && 'bg-accent/5'
      )}
      onClick={onRead}
    >
      {/* Unread indicator */}
      <div className="flex-shrink-0 mt-0.5">
        {!notification.read ? (
          <span className="block h-2 w-2 rounded-full bg-accent" />
        ) : (
          <span className="block h-2 w-2" />
        )}
      </div>

      {/* Icon */}
      <div className="flex-shrink-0 mt-0.5 text-secondary">
        {getNotificationIcon(notification.type)}
      </div>

      {/* Content */}
      <div className="flex-1 min-w-0">
        <p className="text-sm text-primary truncate">{notification.title}</p>
        <p className="text-xs text-secondary mt-0.5 truncate">
          {notification.description}
        </p>
      </div>

      {/* Time */}
      <span className="flex-shrink-0 text-xs text-muted">{notification.time}</span>
    </button>
  );
}

export { mockNotifications };
