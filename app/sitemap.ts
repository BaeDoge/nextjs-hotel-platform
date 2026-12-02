import type { MetadataRoute } from "next";
import { getHotels } from "@/lib/data";
import { SITE_URL } from "@/lib/site";

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const hotels = await getHotels();
  return [
    { url: SITE_URL, changeFrequency: "daily", priority: 1 },
    ...hotels.map((h) => ({ url: `${SITE_URL}/hotels/${h.slug}`, lastModified: h.updated_at ?? undefined, changeFrequency: "weekly" as const, priority: 0.8 })),
  ];
}
