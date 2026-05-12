"""Résolution DNS d'un domaine — étape B du pipeline website check."""
from dataclasses import dataclass
from urllib.parse import urlparse

import dns.resolver
import dns.exception


@dataclass
class DNSResult:
    resolved: bool
    error: str | None = None          # "NXDOMAIN" | "TIMEOUT" | "NO_ANSWER" | ...
    a_records: list[str] | None = None


def extract_hostname(url: str) -> str | None:
    """Extrait le nom d'hôte d'une URL (avec ou sans schéma)."""
    if not url:
        return None
    if "://" not in url:
        url = "https://" + url
    try:
        parsed = urlparse(url)
        return parsed.hostname or None
    except Exception:
        return None


def check_dns(url: str) -> DNSResult:
    """
    Résout le domaine de l'URL.  Synchrone — appellé depuis un thread pool
    dans le runner async pour ne pas bloquer la boucle d'événements.
    """
    hostname = extract_hostname(url)
    if not hostname:
        return DNSResult(resolved=False, error="INVALID_URL")

    resolver = dns.resolver.Resolver()
    resolver.lifetime = 5.0  # timeout global pour la résolution

    # On tente A, puis AAAA — un seul suffit
    for rdtype in ("A", "AAAA"):
        try:
            answers = resolver.resolve(hostname, rdtype)
            records = [r.address for r in answers]
            return DNSResult(resolved=True, a_records=records)
        except dns.resolver.NXDOMAIN:
            return DNSResult(resolved=False, error="NXDOMAIN")
        except dns.resolver.NoAnswer:
            continue  # tente AAAA
        except dns.resolver.NoNameservers:
            return DNSResult(resolved=False, error="NO_NAMESERVERS")
        except dns.exception.Timeout:
            return DNSResult(resolved=False, error="TIMEOUT")
        except Exception as exc:
            return DNSResult(resolved=False, error=str(exc)[:120])

    return DNSResult(resolved=False, error="NO_ANSWER")
