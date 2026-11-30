"""Expedia 이미지 URL을 사이트 폴더(public/hotels/<slug>/)로 내려받는다. 브라우저 없이 HTTP로 받는다."""
import pathlib, re, urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"

def download_images(urls, slug, n=10, width=1280, dest=pathlib.Path("..") / "public" / "hotels"):
    out = dest / slug; out.mkdir(parents=True, exist_ok=True); saved = []
    for u in urls:
        if len(saved) >= n: break
        f = out / f"{len(saved) + 1:02d}.jpg"
        try:
            if not f.exists() or f.stat().st_size < 5000:
                req = urllib.request.Request(re.sub(r"rw=\d+", f"rw={width}", u), headers={"User-Agent": UA, "Referer": "https://www.expedia.com/"})
                f.write_bytes(urllib.request.urlopen(req, timeout=30).read())
            saved.append(f"/hotels/{slug}/{f.name}")
        except Exception as e: print("  이미지 실패:", u[-40:], e)
    return saved
