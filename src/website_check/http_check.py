"""Check HTTP d'un URL — étape C+D du pipeline website check.

Fonctionnalités :
- Respect de robots.txt (urllib.robotparser)
- Rate limiting par hôte (token bucket)
- Backoff exponentiel sur 429 / 5xx
- User-Agent identifiable
- Timeout et redirects configurables
"""
import asyncio
import time
from dataclasses import dataclass
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

from src.config import settings
from src.logging import get_logger
from src.website_check.rate_limiter import get_rate_limiter

log = get_logger(__name__)

# Délais de backoff exponentiel (secondes) pour 429 / 5xx
# Patchable dans les tests via monkeypatch.setattr(http_check_module, "BACKOFF_DELAYS", [0,0,0])
BACKOFF_DELAYS: list[int] = [30, 120, 600]

# Cache robots.txt en mémoire (clé = scheme+host)
_robots_cache: dict[str, RobotFileParser] = {}


@dataclass
class HTTPResult:
    success: bool
    status_code: int | None = None
    final_url: str | None = None
    html: str | None = None
    html_size_bytes: int | None = None
    response_time_ms: int | None = None
    tls_error: str | None = None
    error: str | None = None                   # timeout | connection | etc.
    skipped_by_robots: bool = False


def _base_url(url: str) -> str:
    p = urlparse(url)
    return f"{p.scheme}://{p.netloc}"


async def _fetch_robots(base: str, client: httpx.AsyncClient) -> RobotFileParser:
    if base in _robots_cache:
        return _robots_cache[base]

    rp = RobotFileParser()
    robots_url = f"{base}/robots.txt"
    try:
        resp = await client.get(robots_url, follow_redirects=True)
        if resp.status_code == 200:
            rp.parse(resp.text.splitlines())
        else:
            rp.allow_all = True
    except Exception:
        rp.allow_all = True

    _robots_cache[base] = rp
    return rp


async def http_check(url: str) -> HTTPResult:
    """
    Effectue le check HTTP complet avec robots.txt, rate limiting et backoff.
    Retourne un HTTPResult avec le HTML brut si succès 2xx.
    """
    if not url:
        return HTTPResult(success=False, error="EMPTY_URL")

    if "://" not in url:
        url = "https://" + url

    parsed = urlparse(url)
    host = parsed.hostname or ""

    limiter = get_rate_limiter()

    headers = {
        "User-Agent": settings.bot_user_agent,
        "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
        "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
    }

    async with httpx.AsyncClient(
        timeout=httpx.Timeout(settings.http_timeout_seconds),
        max_redirects=settings.http_max_redirects,
        follow_redirects=True,
        headers=headers,
        verify=True,
    ) as client:
        # ── robots.txt ──────────────────────────────────────────────────────
        base = _base_url(url)
        rp = await _fetch_robots(base, client)
        if not rp.can_fetch(settings.bot_user_agent, url):
            log.info("http_check.robots_disallowed", url=url)
            return HTTPResult(success=False, skipped_by_robots=True)

        # ── Requête principale avec backoff ─────────────────────────────────
        # Utilise sys.modules pour lire BACKOFF_DELAYS depuis le module courant
        # afin que monkeypatch.setattr fonctionne dans les tests
        import sys as _sys
        _mod = _sys.modules[__name__]
        for attempt, backoff in enumerate([0] + _mod.BACKOFF_DELAYS):
            if backoff:
                log.info("http_check.backoff", url=url, seconds=backoff, attempt=attempt)
                await asyncio.sleep(backoff)

            await limiter.acquire(host)

            t0 = time.monotonic()
            try:
                resp = await client.get(url)
                elapsed_ms = int((time.monotonic() - t0) * 1000)
            except httpx.TooManyRedirects:
                return HTTPResult(success=False, error="TOO_MANY_REDIRECTS", response_time_ms=int((time.monotonic() - t0) * 1000))
            except (httpx.ConnectTimeout, httpx.ReadTimeout, httpx.PoolTimeout):
                if attempt < len(_self.BACKOFF_DELAYS):
                    continue
                return HTTPResult(success=False, error="TIMEOUT", response_time_ms=int((time.monotonic() - t0) * 1000))
            except httpx.ConnectError as exc:
                msg = str(exc)
                # Les erreurs TLS/SSL arrivent via ConnectError
                if any(kw in msg.lower() for kw in ("ssl", "certificate", "tls", "cert")):
                    return HTTPResult(success=False, tls_error=msg[:200], response_time_ms=int((time.monotonic() - t0) * 1000))
                return HTTPResult(success=False, error=f"CONNECTION_ERROR:{msg[:100]}", response_time_ms=int((time.monotonic() - t0) * 1000))
            except httpx.HTTPError as exc:
                return HTTPResult(success=False, error=str(exc)[:200])

            # Backoff sur 429 ou 5xx
            if resp.status_code == 429 or resp.status_code >= 500:
                if attempt < len(_mod.BACKOFF_DELAYS):
                    log.info("http_check.retry", url=url, status=resp.status_code, attempt=attempt)
                    continue
                return HTTPResult(
                    success=False,
                    status_code=resp.status_code,
                    final_url=str(resp.url),
                    response_time_ms=elapsed_ms,
                    error=f"HTTP_{resp.status_code}",
                )

            # 4xx → pas de retry
            if resp.status_code >= 400:
                return HTTPResult(
                    success=False,
                    status_code=resp.status_code,
                    final_url=str(resp.url),
                    response_time_ms=elapsed_ms,
                    error=f"HTTP_{resp.status_code}",
                )

            # 2xx / 3xx déjà suivis → succès
            html = resp.text
            return HTTPResult(
                success=True,
                status_code=resp.status_code,
                final_url=str(resp.url),
                html=html,
                html_size_bytes=len(resp.content),
                response_time_ms=elapsed_ms,
            )

    # Ne devrait pas atteindre ici
    return HTTPResult(success=False, error="EXHAUSTED_RETRIES")
