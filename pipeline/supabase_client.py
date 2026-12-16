"""Create Supabase clients with verified OS and optional private CA certificates."""
from __future__ import annotations

import os
import ssl
from pathlib import Path

from httpx import Client as HttpxClient
from supabase import create_client
from supabase.lib.client_options import ClientOptions


def create_supabase_client(url: str, key: str):
    """Create a Supabase client using the OS trust store and optional extra CA.

    Windows' native root store can include a corporate inspection CA that is not
    present in certifi's bundle. An optional PEM file can add another trusted CA
    without disabling certificate or hostname verification.
    """
    context = ssl.create_default_context()
    ca_bundle = (os.getenv("SUPABASE_CA_BUNDLE") or "").strip()
    if ca_bundle:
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
        verify=context,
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
    """Give a safe, actionable hint without recommending TLS verification bypass."""
    return (
        "Supabase HTTPS 인증서 검증에 실패했습니다. Windows 인증서 관리자에서 "
        "사내 HTTPS 검사 장비의 루트 CA가 신뢰할 수 있는 루트 인증 기관에 설치되어 "
        "있는지 확인하세요. 설치되어 있지 않다면 IT 담당자가 제공한 Base-64 PEM "
        "루트 CA 인증서를 받은 뒤 pipeline/.env에 "
        'SUPABASE_CA_BUNDLE="C:/certs/company-root-ca.pem"을 지정하세요. '
        "인증서 검증을 끄는 설정은 사용하지 않습니다."
    )
