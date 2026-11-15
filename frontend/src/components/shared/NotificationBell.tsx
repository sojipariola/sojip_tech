"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { Bell } from "lucide-react";

import { Button } from "@/components/ui/button";

import {
  listNotifications,
  markAllRead,
  markRead,
  type Notification,
  unreadCount,
} from "@/lib/notifications-api";

const POLL_MS = 30_000;

export function NotificationBell() {
  const router = useRouter();
  const [count, setCount] = useState(0);
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [open, setOpen] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  const refreshCount = useCallback(() => {
    unreadCount()
      .then((r) => setCount(r.count))
      .catch(() => {
        // Best-effort — a failed poll just tries again next interval.
      });
  }, []);

  useEffect(() => {
    refreshCount();
    const id = setInterval(refreshCount, POLL_MS);
    return () => clearInterval(id);
  }, [refreshCount]);

  useEffect(() => {
    function onClickOutside(e: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", onClickOutside);
    return () => document.removeEventListener("mousedown", onClickOutside);
  }, []);

  async function toggleOpen() {
    const next = !open;
    setOpen(next);
    if (next && !loaded) {
      try {
        setNotifications(await listNotifications());
        setLoaded(true);
      } catch {
        // Best-effort — the panel just shows nothing to load.
      }
    }
  }

  async function handleClick(n: Notification) {
    if (!n.is_read) {
      try {
        await markRead(n.id);
        setNotifications((prev) => prev.map((x) => (x.id === n.id ? { ...x, is_read: true } : x)));
        setCount((c) => Math.max(0, c - 1));
      } catch {
        // Best-effort
      }
    }
    setOpen(false);
    if (n.link) router.push(n.link);
  }

  async function handleMarkAllRead() {
    try {
      await markAllRead();
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
      setCount(0);
    } catch {
      // Best-effort
    }
  }

  return (
    <div className="relative" ref={containerRef}>
      <button
        onClick={toggleOpen}
        aria-label="Notifications"
        className="relative p-1.5 rounded-lg text-slate-500 hover:text-terracotta-600 hover:bg-terracotta-50 transition"
      >
        <Bell className="w-4.5 h-4.5" />
        {count > 0 && (
          <span className="absolute -top-0.5 -right-0.5 min-w-[16px] h-4 px-1 rounded-full bg-terracotta-500 text-white text-[9px] font-bold flex items-center justify-center">
            {count > 9 ? "9+" : count}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 top-full mt-2 w-80 bg-white border border-slate-200 rounded-xl shadow-lg z-50 max-h-96 overflow-y-auto">
          <div className="px-4 py-2.5 border-b border-slate-100 flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-700">Notifications</span>
            {count > 0 && (
              <Button
                variant="link"
                size="inline"
                onClick={handleMarkAllRead}
                className="text-[11px]"
              >
                Mark all read
              </Button>
            )}
          </div>
          {notifications.length === 0 ? (
            <p className="px-4 py-6 text-xs text-slate-400 text-center">
              Nothing yet &mdash; you&rsquo;re all caught up.
            </p>
          ) : (
            <div className="divide-y divide-slate-50">
              {notifications.map((n) => (
                <button
                  key={n.id}
                  onClick={() => handleClick(n)}
                  className={`w-full text-left px-4 py-3 text-xs hover:bg-slate-50 transition ${
                    n.is_read ? "text-slate-500" : "text-slate-800 bg-terracotta-50/40"
                  }`}
                >
                  {!n.is_read && (
                    <span className="inline-block w-1.5 h-1.5 rounded-full bg-terracotta-500 mr-1.5 align-middle" />
                  )}
                  {n.message}
                </button>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
