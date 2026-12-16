"""TLS context for on-demand site cache revalidation requests."""
from __future__ import annotations

import os
import ssl


def create_site_ssl_context() -> ssl.SSLContext:
    """Create a site revalidation context; certificate verification defaults to on.

    SITE_SSL_VERIFY=false is intended only for trusted corporate networks where
    outbound TLS inspection uses a certificate chain unavailable to Python.
    """
    value = (os.getenv("SITE_SSL_VERIFY") or "true").strip().lower()
    if value in {"1", "true", "yes", "on"}:
        verify = True
    elif value in {"0", "false", "no", "off"}:
        verify = False
    else:
        raise ValueError("SITE_SSL_VERIFY 값은 true 또는 false로 설정하세요.")

    context = ssl.create_default_context()
    # Preserve the existing workaround for strict X.509 extension validation
    # while keeping CA-chain and hostname verification enabled by default.
    context.verify_flags &= ~getattr(ssl, "VERIFY_X509_STRICT", 0)

    if not verify:
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        print(
            "주의: SITE_SSL_VERIFY=false — Vercel 캐시 갱신 요청의 HTTPS "
            "인증서 검증을 비활성화했습니다. 신뢰할 수 있는 사내 네트워크에서만 사용하세요."
        )
    return context
