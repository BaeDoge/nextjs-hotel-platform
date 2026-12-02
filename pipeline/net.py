"""HTTP 공통 설정. Python 3.13+는 인증서 검증이 엄격해져 일부 CDN에서 'Missing Authority Key Identifier' 오류가 난다.
검증은 그대로 유지하고 그 엄격 플래그만 끈다."""
import ssl

def ctx():
    c = ssl.create_default_context()
    c.verify_flags &= ~getattr(ssl, "VERIFY_X509_STRICT", 0)
    return c
