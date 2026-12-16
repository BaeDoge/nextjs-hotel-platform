"""Create Supabase clients with verified OS and optional private CA certificates."""
from __future__ import annotations

import os
import ssl
from pathlib import Path

from httpx import Client as HttpxClient
from supabase import ClientOptions, create_client


def ssl_verification_enabled() -> bool:
    """Whether Supabase HTTPS certificate verification is enabled (default: true)."""
    value = (os.getenv("SUPABASE_SSL_VERIFY") or "true").strip().lower()
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off"}:
        return False
    raise RuntimeError(
        "SUPABASE_SSL_VERIFY 값은 true 또는 false로 설정하세요."
    )


def create_supabase_client(url: str, key: str):
    """Create a Supabase client using the OS trust store and optional extra CA.

    Windows' native root store can include a corporate inspection CA that is not
    present in certifi's bundle. An optional PEM file can add another trusted CA
    without disabling certificate or hostname verification.
    """
    verify_tls = ssl_verification_enabled()
    verify_option: ssl.SSLContext | bool
    context = ssl.create_default_context() if verify_tls else None
    if context is not None:
        verify_option = context
    else:
        verify_option = False
        print(
            "주의: SUPABASE_SSL_VERIFY=false — Supabase HTTPS 인증서 검증을 "
            "비활성화했습니다. 신뢰할 수 있는 사내 네트워크에서만 사용하세요."
        )

    ca_bundle = (os.getenv("SUPABASE_CA_BUNDLE") or "").strip()
    if ca_bundle and context is not None:
        ca_path = Path(ca_bundle).expanduser()
        if not ca_path.is_file():
            raise RuntimeError(
                "SUPABASE_CA_BUNDLE 파일을 찾을 수 없습니다: "
                f"{ca_path}. Base-64 PEM 형식의 CA 인증서 파일 경로를 확인하세요."
            )
        try:
            context.load_verify_locations(cafile=str(ca_path))
        except (OSError, ssl.SSLError) as exc:
            raise RuntimeError(
                "SUPABASE_CA_BUNDLE을 읽지 못했습니다. 인증서가 Base-64 PEM 형식인지 확인하세요."
            ) from exc

    http_client = HttpxClient(
        verify=verify_option,
        timeout=60.0,
        trust_env=True,
    )
    options = ClientOptions(httpx_client=http_client)
    return create_client(url, key, options=options)


def is_certificate_verification_error(error: BaseException) -> bool:
    """Return true for an SSL certificate-chain validation error."""
    seen: set[int] = set()
    current: BaseException | None = error
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        message = str(current).lower()
        if (
            "certificate_verify_failed" in message
            or "self-signed certificate in certificate chain" in message
            or "unable to get local issuer certificate" in message
        ):
            return True
        current = current.__cause__ or current.__context__
    return False


def certificate_error_guidance() -> str:
    """Explain how to resolve a certificate-chain validation error."""
    return (
        "Supabase HTTPS 인증서 검증에 실패했습니다. Windows 인증서 관리자에서 "
        "사내 HTTPS 검사 장비의 루트 CA가 신뢰할 수 있는 루트 인증 기관에 설치되어 "
        "있는지 확인하세요. 설치되어 있지 않다면 IT 담당자가 제공한 Base-64 PEM "
        "루트 CA 인증서를 받은 뒤 pipeline/.env에 "
        'SUPABASE_CA_BUNDLE="C:/certs/company-root-ca.pem"을 지정하세요. '
        "사내망에서 인증서 검증을 할 수 없는 경우 SUPABASE_SSL_VERIFY=false로 "
        "설정할 수 있지만, 인증서 신원 확인이 생략되므로 신뢰할 수 있는 네트워크에서만 사용하세요."
    )
