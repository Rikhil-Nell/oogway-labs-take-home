import { useEffect } from "react";
import { checkBackendHealth } from "@/lib/api";

/** Check backend once on mount and when the user returns to the tab. */
export function useBackendOnline(setOnline: (online: boolean) => void) {
  useEffect(() => {
    let cancelled = false;

    const probe = () => {
      checkBackendHealth().then((online) => {
        if (!cancelled) setOnline(online);
      });
    };

    probe();

    const onFocus = () => probe();
    window.addEventListener("focus", onFocus);
    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState === "visible") probe();
    });

    return () => {
      cancelled = true;
      window.removeEventListener("focus", onFocus);
    };
  }, [setOnline]);
}
