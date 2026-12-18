"use client";
import { useEffect } from "react";
import { usePathname } from "next/navigation";
export function SiteTracker() {
  const pathname = usePathname();
  useEffect(() => {
    if (!pathname || pathname.startsWith("/admin")) return;
    void fetch("/api/track", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ event: "page_view", pathname }), keepalive: true,
    }).catch(() => undefined);
  }, [pathname]);
  return null;
}
