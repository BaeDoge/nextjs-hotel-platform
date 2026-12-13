"use client";
import { useEffect, useRef } from "react";

export type Pin = { slug: string; name: string; lat: number; lng: number; sat?: number | null };
const esc = (s: string) => s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c] as string);

// Leaflet(CDN) + 다크 지도 타일. 키가 필요 없고, 같은 지역의 다른 숙소도 함께 보여준다.
export function HotelMap({ pins, current, height = 360 }: { pins: Pin[]; current?: string; height?: number }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    let map: any, dead = false;
    const load = () => new Promise<any>((res) => {
      const w = window as any;
      if (w.L) return res(w.L);
      if (!document.getElementById("leaflet-css")) { const l = document.createElement("link"); l.id = "leaflet-css"; l.rel = "stylesheet"; l.href = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"; document.head.appendChild(l); }
      const s = document.createElement("script"); s.src = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"; s.onload = () => res((window as any).L); document.head.appendChild(s);
    });
    load().then((L) => {
      if (dead || !ref.current || !pins.length) return;
      map = L.map(ref.current, { scrollWheelZoom: false });
      L.tileLayer("https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png", { attribution: "© OpenStreetMap · © CARTO", maxZoom: 19 }).addTo(map);
      const pts = pins.map((p) => {
        const cur = p.slug === current, color = p.sat == null ? "#8fa6ff" : p.sat >= 80 ? "#34e0a1" : p.sat < 60 ? "#ffb84d" : "#8fa6ff", size = cur ? 28 : 18;
        const icon = L.divIcon({ className: "pin", html: `<span class="${cur ? "cur" : ""}" style="background:${color}"></span>`, iconSize: [size, size] });
        L.marker([p.lat, p.lng], { icon, zIndexOffset: cur ? 1000 : 0 }).addTo(map).bindPopup(`<a href="/hotels/${encodeURIComponent(p.slug)}"><b>${esc(p.name)}</b></a>${p.sat != null ? `<br/>한국인 만족 ${p.sat}%` : ""}`);
        return [p.lat, p.lng];
      });
      if (pts.length > 1) map.fitBounds(pts, { padding: [36, 36], maxZoom: 15 }); else map.setView(pts[0], 15);
    });
    return () => { dead = true; if (map) map.remove(); };
  }, [pins, current]);
  return <div ref={ref} className="hmap" style={{ height }} role="region" aria-label="숙소 위치 지도" />;
}
