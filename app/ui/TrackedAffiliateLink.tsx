"use client";
export function TrackedAffiliateLink({ href, slug, children }: { href: string; slug: string; children: React.ReactNode }) {
  function track() {
    void fetch("/api/track", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ event: "affiliate_click", pathname: window.location.pathname, slug }), keepalive: true,
    }).catch(() => undefined);
  }
  return <a className="btn primary" href={href} target="_blank" rel="sponsored noopener noreferrer" onClick={track}>{children}</a>;
}
