import type { MetadataRoute } from "next";
import { getHotels } from "@/lib/data";
import { groupHotels } from "@/lib/regions";
import { SITE_URL } from "@/lib/site";

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const hotels = await getHotels(), groups = groupHotels(hotels);
  return [
    { url: SITE_URL, changeFrequency: "daily", priority: 1 },
    ...groups.flatMap((g) => [{ url: `${SITE_URL}/${g.cc}`, changeFrequency: "weekly" as const, priority: 0.7 }, ...g.regions.map((r) => ({ url: `${SITE_URL}/${g.cc}/${r.slug}`, changeFrequency: "daily" as const, priority: 0.9 }))]),
    ...hotels.map((h) => ({ url: `${SITE_URL}/hotels/${h.slug}`, lastModified: h.updated_at ?? undefined, changeFrequency: "weekly" as const, priority: 0.8 })),
  ];
}
