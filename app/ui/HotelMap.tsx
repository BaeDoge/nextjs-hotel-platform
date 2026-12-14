"use client";

import { useEffect, useRef, useState } from "react";

export type Pin = { slug: string; name: string; lat: number; lng: number; sat?: number | null };
const esc = (s: string) => s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c] as string);

let leafletPromise: Promise<any> | null = null;
function loadLeaflet(): Promise<any> {
  if (typeof window === "undefined") return Promise.reject(new Error("브라우저에서만 지도를 불러올 수 있어요."));
  if (leafletPromise) return leafletPromise;

  leafletPromise = (async () => {
    await new Promise<void>((resolve, reject) => {
      const existing = document.getElementById("stay-leaflet-css") as HTMLLinkElement | null;
      if (existing?.sheet) return resolve();
      const link = existing ?? document.createElement("link");
      link.id = "stay-leaflet-css";
      link.rel = "stylesheet";
      link.href = "https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.css";
      link.onload = () => resolve();
      link.onerror = () => reject(new Error("지도 스타일을 불러오지 못했어요."));
      if (!existing) document.head.appendChild(link);
    });

    if (!(window as any).L) {
      await new Promise<void>((resolve, reject) => {
        const script = document.createElement("script");
        script.id = "stay-leaflet-js";
        script.src = "https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.js";
        script.async = true;
        script.onload = () => resolve();
        script.onerror = () => reject(new Error("지도 라이브러리를 불러오지 못했어요."));
        document.body.appendChild(script);
      });
    }
    const L = (window as any).L;
    if (!L) throw new Error("지도 라이브러리가 준비되지 않았어요.");
    return L;
  })().catch((error) => {
    leafletPromise = null;
    throw error;
  });
  return leafletPromise;
}

function mapFallbackUrls(pins: Pin[], current?: string) {
  const center = pins.find((pin) => pin.slug === current) ?? pins[0];
  const lats = pins.map((pin) => pin.lat), lngs = pins.map((pin) => pin.lng);
  const padLat = Math.max(0.025, (Math.max(...lats) - Math.min(...lats)) * 0.25);
  const padLng = Math.max(0.025, (Math.max(...lngs) - Math.min(...lngs)) * 0.25);
  const bbox = [
    Math.min(...lngs) - padLng, Math.min(...lats) - padLat,
    Math.max(...lngs) + padLng, Math.max(...lats) + padLat,
  ].map((value) => value.toFixed(6)).join(",");
  return {
    embed: `https://www.openstreetmap.org/export/embed.html?bbox=${bbox}&layer=mapnik&marker=${center.lat},${center.lng}`,
    open: `https://www.openstreetmap.org/?mlat=${center.lat}&mlon=${center.lng}#map=14/${center.lat}/${center.lng}`,
  };
}

export function HotelMap({ pins, current, height = 360 }: { pins: Pin[]; current?: string; height?: number }) {
  const ref = useRef<HTMLDivElement>(null);
  const [fallback, setFallback] = useState(false);

  useEffect(() => {
    let map: any;
    let dead = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let loadedAnyTile = false;
    if (!pins.length || fallback) return;

    loadLeaflet().then((L) => {
      if (dead || !ref.current) return;
      map = L.map(ref.current, { scrollWheelZoom: false, preferCanvas: true });
      const primary = L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: "© OpenStreetMap contributors", maxZoom: 19, subdomains: "abc",
      }).addTo(map);

      const useTileFallback = () => {
        if (dead || map._stayFallbackUsed) return;
        map._stayFallbackUsed = true;
        map.removeLayer(primary);
        const alternate = L.tileLayer("https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png", {
          attribution: "© OpenStreetMap © CARTO", maxZoom: 19,
        }).addTo(map);
        alternate.on("tileload", () => {
          loadedAnyTile = true;
          if (timer) clearTimeout(timer);
        });
        alternate.on("tileerror", () => {
          if (!loadedAnyTile && !dead) setFallback(true);
        });
      };

      let tileErrors = 0;
      primary.on("tileerror", () => {
        tileErrors += 1;
        if (tileErrors >= 3) useTileFallback();
      });
      primary.on("tileload", () => {
        loadedAnyTile = true;
        if (timer) clearTimeout(timer);
      });
      timer = setTimeout(() => {
        if (!loadedAnyTile) useTileFallback();
        timer = setTimeout(() => {
          if (!loadedAnyTile && !dead) setFallback(true);
        }, 8000);
      }, 8000);

      const points = pins.map((pin) => {
        const selected = pin.slug === current;
        const color = pin.sat == null ? "#8fa6ff" : pin.sat >= 80 ? "#18a879" : pin.sat < 60 ? "#d68b24" : "#657fd9";
        const size = selected ? 28 : 18;
        const icon = L.divIcon({
          className: "pin",
          html: `<span class="${selected ? "cur" : ""}" style="background:${color}"></span>`,
          iconSize: [size, size],
        });
        L.marker([pin.lat, pin.lng], { icon, zIndexOffset: selected ? 1000 : 0 })
          .addTo(map)
          .bindPopup(`<a href="/hotels/${encodeURIComponent(pin.slug)}"><b>${esc(pin.name)}</b></a>${pin.sat != null ? `<br/>한국인 만족 ${pin.sat}%` : ""}`);
        return [pin.lat, pin.lng];
      });
      if (points.length > 1) map.fitBounds(points, { padding: [36, 36], maxZoom: 15 });
      else map.setView(points[0], 15);
    }).catch(() => {
      if (!dead) setFallback(true);
    });

    return () => {
      dead = true;
      if (timer) clearTimeout(timer);
      if (map) map.remove();
    };
  }, [pins, current, fallback]);

  if (fallback && pins.length) {
    const urls = mapFallbackUrls(pins, current);
    return (
      <div className="hmap map-fallback" style={{ height }} role="region" aria-label="OpenStreetMap 숙소 위치">
        <iframe src={urls.embed} title="OpenStreetMap 숙소 위치" loading="lazy" />
        <a href={urls.open} target="_blank" rel="noopener noreferrer">OpenStreetMap에서 크게 보기 ↗</a>
        <p>지도 타일 연결이 원활하지 않아 기본 지도로 전환했어요. 표시된 핀은 선택한 숙소 위치예요.</p>
      </div>
    );
  }
  return <div ref={ref} className="hmap" style={{ height }} role="region" aria-label="숙소 위치 지도" />;
}
