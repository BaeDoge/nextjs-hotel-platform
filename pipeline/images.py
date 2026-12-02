"""Expedia 이미지 URL을 사이트 폴더(public/hotels/<slug>/)로 내려받는다.
1순위: HTTP(인증서 검증 유지, Python 3.13의 엄격 플래그만 해제) / 실패 시: Playwright(브라우저 네트워크 스택)로 재시도"""
import pathlib, re, urllib.request
from net import ctx

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"

def _get(u, c, request):
    try:
        req = urllib.request.Request(u, headers={"User-Agent": UA, "Referer": "https://www.expedia.com/"})
        return urllib.request.urlopen(req, timeout=30, context=c).read()
    except Exception as e:
        if request is None: raise
        r = request.get(u, headers={"Referer": "https://www.expedia.com/"}, timeout=30000)        # SSL 오류 등: 브라우저 쪽 네트워크로 재시도
        if not r.ok: raise RuntimeError(f"{e} / 브라우저도 실패: HTTP {r.status}")
        return r.body()

def download_images(urls, slug, n=10, width=1280, dest=pathlib.Path("..") / "public" / "hotels", request=None):
    out = dest / slug; out.mkdir(parents=True, exist_ok=True); saved, c, fails = [], ctx(), 0
    for u in urls:
        if len(saved) >= n or fails >= 5: break
        f = out / f"{len(saved) + 1:02d}.jpg"
        try:
            if not f.exists() or f.stat().st_size < 5000: f.write_bytes(_get(re.sub(r"rw=\d+", f"rw={width}", u), c, request))
            saved.append(f"/hotels/{slug}/{f.name}")
        except Exception as e: fails += 1; print("  이미지 실패:", u[-30:], str(e)[:90])
    return saved
