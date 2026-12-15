"""제휴 링크 일괄 입력 도우미. 제휴 추적값(clickref 등)은 클릭마다 달라서 복사해 쓸 수 없고, 숙소마다 Creator 도구로 링크를 만들어야 한다.
  uv run python links.py todo     # 제휴 링크가 아닌 숙소 목록을 links_todo.csv로 저장 (affiliate_url 칸을 비워둠)
  (Creator 도구에서 expedia_url마다 링크를 만들어 affiliate_url 칸에 붙여넣기)
  uv run python links.py apply    # 채운 링크를 data/hotels/*.json 과 queue/*.csv 에 반영"""
import csv, glob, json, pathlib, sys

is_aff = lambda u: "/affiliates/" in (u or "") or "affcid=" in (u or "")
DATA, FILE = pathlib.Path("..") / "data" / "hotels", pathlib.Path("links_todo.csv")

def todo():
    rows = []
    for f in sorted(DATA.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        if not is_aff(d.get("affiliate_url")): rows.append({"slug": d["slug"], "name": d.get("name_ko") or d.get("name_en"), "expedia_url": d.get("affiliate_url", ""), "affiliate_url": ""})
    with open(FILE, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=["slug", "name", "expedia_url", "affiliate_url"]); w.writeheader(); w.writerows(rows)
    print(f"제휴 링크가 필요한 숙소 {len(rows)}곳 → {FILE}  (expedia_url마다 Creator 도구로 링크를 만들어 affiliate_url 칸에 넣은 뒤 `links.py apply`)")

def apply():
    m = {r["slug"]: r for r in csv.DictReader(open(FILE, encoding="utf-8-sig")) if is_aff(r.get("affiliate_url"))}
    n = 0
    for f in DATA.glob("*.json"):
        d = json.loads(f.read_text(encoding="utf-8"))
        if d["slug"] in m: d["affiliate_url"] = m[d["slug"]]["affiliate_url"].strip(); f.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8"); n += 1
    plain = {r["expedia_url"]: r["affiliate_url"].strip() for r in m.values()}
    for q in glob.glob("queue/*.csv"):
        rows = list(csv.DictReader(open(q, encoding="utf-8-sig"))); ch = False
        for r in rows:
            if r.get("expedia_url") in plain: r["affiliate_url"] = plain[r["expedia_url"]]; ch = True
        if ch and rows:
            with open(q, "w", newline="", encoding="utf-8-sig") as fh: w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    print(f"제휴 링크를 반영한 숙소 {n}곳")

if __name__ == "__main__": {"todo": todo, "apply": apply}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: print(__doc__))()
