"""제휴 링크가 아닌 숙소(data/hotels/*.json)의 affiliate_url에 Creator 링크의 추적 파라미터를 붙인다.
  uv run python relink.py --from <Creator 제휴 링크> [--dry-run]
반드시 Creator 대시보드에서 이 방식의 링크가 클릭/예약으로 잡히는지 한 번 확인하세요."""
import argparse, json, pathlib, re, urllib.parse as up
from sources import follow_redirects

KEYS = ("affcid", "afflid", "affdtl", "clickref", "ref_id", "my_ad", "camref", "creativeref", "adref")
is_aff = lambda u: "/affiliates/" in (u or "") or "affcid=" in (u or "")

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--from", dest="src", required=True); ap.add_argument("--dry-run", action="store_true"); a = ap.parse_args()
    q = up.parse_qs(up.urlparse(follow_redirects(a.src)).query); aq = up.urlencode({k: v[0] for k, v in q.items() if k in KEYS})
    if not aq: print("제휴 링크에서 추적 파라미터를 찾지 못했습니다. Creator에서 만든 링크가 맞는지 확인하세요."); return
    n = 0
    for f in sorted((pathlib.Path("..") / "data" / "hotels").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8")); u = d.get("affiliate_url", "")
        if is_aff(u): continue
        if not re.search(r"\.h\d+\.Hotel-Information", u): print(f"건너뜀(형식 불명): {f.name} {u[:60]}"); continue
        d["affiliate_url"] = u.split("?")[0] + "?" + aq; n += 1
        print(f"{'(미리보기) ' if a.dry_run else ''}{f.name}")
        if not a.dry_run: f.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"제휴 링크로 바꾼 숙소 {n}곳" + (" (dry-run: 저장 안 함)" if a.dry_run else ""))

if __name__ == "__main__": main()
