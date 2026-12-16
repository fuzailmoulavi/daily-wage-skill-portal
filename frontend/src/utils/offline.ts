import { useEffect, useState } from "react";
import type { QueuedAction } from "../types";

const QUEUE_KEY = "lw_offline_action_queue_v1";

/**
 * Debounces rapid search input changes for smooth low-end device filtering.
 */
export function useDebouncedValue<T>(value: T, delayMs = 300): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const id = window.setTimeout(() => setDebounced(value), delayMs);
    return () => window.clearTimeout(id);
  }, [value, delayMs]);
  return debounced;
}

export function loadDraft<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    if (!raw) return fallback;
    return { ...fallback, ...JSON.parse(raw) };
  } catch {
    return fallback;
  }
}

export function saveDraft(key: string, data: unknown): void {
  try {
    localStorage.setItem(key, JSON.stringify(data));
  } catch {
    // Ignore quota errors
  }
}

export function clearDraft(key: string): void {
  try {
    localStorage.removeItem(key);
  } catch {
    // Ignore storage errors
  }
}

export function getOfflineQueue(): QueuedAction[] {
  try {
    const raw = localStorage.getItem(QUEUE_KEY);
    return raw ? (JSON.parse(raw) as QueuedAction[]) : [];
  } catch {
    return [];
  }
}

export function enqueueOfflineAction(action: Omit<QueuedAction, "id" | "created_at" | "status">): QueuedAction {
  const entry: QueuedAction = {
    ...action,
    id: `${Date.now()}-${Math.random().toString(16).slice(2, 7)}`,
    created_at: new Date().toISOString(),
    status: "pending_sync",
  };
  const next = [...getOfflineQueue(), entry];
  localStorage.setItem(QUEUE_KEY, JSON.stringify(next));
  return entry;
}

export function removeQueuedAction(id: string): void {
  const next = getOfflineQueue().filter((item) => item.id !== id);
  localStorage.setItem(QUEUE_KEY, JSON.stringify(next));
}
