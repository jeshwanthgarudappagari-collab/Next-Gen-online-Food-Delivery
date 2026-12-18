import { useEffect, useState } from "react";
import { getStoredToken } from "../api/client";

/**
 * Subscribe to real-time role-scoped order events over Server-Sent Events (SSE),
 * with automatic fallback polling so dashboards stay synchronized under any proxy.
 */
export function useOrderStream(onSync, fallbackMs = 15000) {
  const [liveConnected, setLiveConnected] = useState(false);

  useEffect(() => {
    onSync();
    const timer = setInterval(onSync, fallbackMs);

    const token = getStoredToken();
    if (!token || typeof EventSource === "undefined") {
      return () => clearInterval(timer);
    }

    const url = `/api/orders/stream?token=${encodeURIComponent(token)}`;
    const source = new EventSource(url);

    source.addEventListener("connected", () => {
      setLiveConnected(true);
    });

    source.addEventListener("order_event", () => {
      onSync();
    });

    source.onerror = () => {
      setLiveConnected(false);
    };

    return () => {
      clearInterval(timer);
      source.close();
      setLiveConnected(false);
    };
  }, [onSync, fallbackMs]);

  return liveConnected;
}
