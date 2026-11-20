import hashlib
import os
import random
import re
import tempfile
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path

import httpx2 as http

MAX_BYTES = 64 * 1024 * 1024
PERMITTED = re.compile(
    r"https://(?:www\.sec\.gov/(?:files/company_tickers\.json|"
    r"Archives/edgar/data/[1-9][0-9]{0,9}/[0-9]{18}/[A-Za-z0-9][A-Za-z0-9_.-]{0,200}\.html?)"
    r"|data\.sec\.gov/(?:api/xbrl/companyfacts/CIK[0-9]{10}\.json"
    r"|submissions/CIK[0-9]{10}(?:-submissions-[0-9]{3,6})?\.json))"
)


class SecError(Exception):
    """Only fixed error codes and safe acquisition metadata cross the logging boundary."""

    def __init__(self, code, *, retryable=False, retry_at=None):
        super().__init__(code)
        self.code = code
        self.retryable = retryable
        self.retry_at = retry_at
        self.http_status = None
        self.attempts = 0
        self.source_bytes = None
        self.parse_diagnostics = None


def validate_url(url: str) -> str:
    if not isinstance(url, str) or ".." in url or not PERMITTED.fullmatch(url):
        raise SecError("unsafe_url")
    return url


def retained_bytes(directory: Path, digest: str, size: int) -> bytes:
    if not re.fullmatch(r"[a-f0-9]{64}", digest):
        raise SecError("checksum_mismatch")
    path = directory / digest
    if not path.is_file() or path.stat().st_size != size or size > MAX_BYTES:
        raise SecError("checksum_mismatch")
    body = path.read_bytes()
    if hashlib.sha256(body).hexdigest() != digest:
        raise SecError("checksum_mismatch")
    return body


def check_contact(contact: str | None) -> str:
    if contact and contact.isascii() and contact.isprintable() and len(contact) <= 256:
        email = re.search(r"[\w.+-]+@([A-Za-z0-9.-]+\.[a-zA-Z]{2,})", contact)
        if email and re.search(r"[A-Za-z]{2}", contact[: email.start()]):
            host = email[1].lower()
            if (
                host not in {"example.com", "example.net", "example.org"}
                and not host.endswith((".invalid", ".example", ".test", ".localhost"))
                and not any(
                    mark in contact.lower() for mark in ("replace-me", "your-email", "<your")
                )
            ):
                return contact
    raise SecError("sec_identity_required")


def retry_delay(header, now):
    if not header:
        return 0
    try:
        if re.fullmatch(r"[0-9]+", header.strip()):
            return min(int(header), 2_147_483_647)
        instant = parsedate_to_datetime(header)
        if instant.tzinfo is not None:
            return max(0, (instant - now).total_seconds())
    except (ValueError, TypeError, OverflowError):
        pass  # An invalid optional header leaves the configured backoff in effect.
    return 0


def validated(body, validate):
    sample = body[:16_384].lower()
    if any(
        marker in sample
        for marker in (
            b"your request originates from an undeclared automated tool",
            b"request rate threshold exceeded",
            b"<title>access denied",
        )
    ):
        raise SecError("sec_access_denied")
    try:
        return validate(body)
    except (ValueError, KeyError, TypeError, UnicodeError, RecursionError) as exc:
        raise SecError("malformed_response") from exc


class SecClient:
    def __init__(
        self,
        root,
        contact,
        *,
        transport=None,
        clock=time.monotonic,
        sleep=time.sleep,
        cache_only=False,
    ):
        self.directory = Path(root) / "raw" / "sec"
        self.clock = clock
        self.sleep = sleep
        self.next_start = clock() + 0.5
        self.http = (
            None
            if cache_only
            else http.Client(
                transport=transport,
                trust_env=False,
                follow_redirects=False,
                timeout=http.Timeout(30, connect=5),
                headers={"User-Agent": check_contact(contact), "Accept-Encoding": "identity"},
            )
        )

    def __enter__(self):
        self.directory.mkdir(exist_ok=True, parents=True)
        return self

    def __exit__(self, *args):
        if self.http is not None:
            self.http.close()

    def fetch[T](
        self, url: str, validate: Callable[[bytes], T], cached: dict | None = None
    ) -> tuple[T, dict]:
        validate_url(url)
        if cached is not None:
            digest = cached["sha256"]
            if cached["url"] != url:
                raise SecError("checksum_mismatch")
            body = retained_bytes(self.directory, digest, cached["source_bytes"])
            return validated(body, validate), dict(cached, cache_hit=True, attempts=0)

        if self.http is None:
            raise SecError("cache_miss")
        attempts, status = 0, None
        try:
            for attempt in range(1, 4):
                self.sleep(max(0, self.next_start - self.clock()))
                self.next_start = self.clock() + 0.5
                attempts = attempt
                status = None
                delay = 0
                try:
                    with self.http.stream("GET", url) as response:
                        status = response.status_code
                        delay = retry_delay(response.headers.get("retry-after"), datetime.now(UTC))
                        if status == 200:
                            result, receipt = self._store(response, url, validate)
                            return result, dict(receipt, attempts=attempt, cache_hit=False)
                        if status in {408, 429, 500, 502, 503, 504}:
                            raise SecError(
                                "sec_throttled" if status == 429 else "sec_transient",
                                retryable=True,
                            )
                        if status in {401, 403}:
                            raise SecError("sec_access_denied")
                        if 300 <= status < 400:
                            raise SecError("sec_redirect")
                        raise SecError("sec_missing" if status == 404 else "sec_http_error")
                except OSError as exc:
                    failure = SecError("storage_failure", retryable=True)
                    failure.attempts, failure.http_status = attempt, status
                    raise failure from exc
                except http.TimeoutException:
                    failure = SecError("sec_timeout", retryable=True)
                except http.DecodingError:
                    failure = SecError("malformed_response")
                except http.TransportError:
                    failure = SecError("sec_connection", retryable=True)
                except SecError as exc:
                    failure = exc
                failure.attempts, failure.http_status = attempt, status
                if delay > 60 or not failure.retryable or attempt == 3:
                    if delay and failure.retryable:
                        failure.retry_at = datetime.now(UTC) + timedelta(seconds=delay)
                    raise failure
                self.sleep(max(delay, 2 ** (attempt - 1) + random.uniform(0, 0.25)))
        except KeyboardInterrupt as exc:
            failure = SecError("interrupted", retryable=True)
            failure.attempts, failure.http_status = attempts, status
            raise failure from exc

    def _store(self, response, url, validate):
        length = response.headers.get("content-length")
        identity = response.headers.get("content-encoding", "identity").lower() == "identity"
        if length is not None and (
            not length.isascii() or not length.isdigit() or len(length) > 19
        ):
            raise SecError("malformed_response")
        if identity and length and int(length) > MAX_BYTES:
            raise SecError("source_too_large")
        hasher = hashlib.sha256()
        size = 0
        path = None
        try:
            with tempfile.NamedTemporaryFile(dir=self.directory, delete=False, suffix=".part") as f:
                path = Path(f.name)
                for piece in response.iter_bytes(chunk_size=65_536):
                    size += len(piece)
                    if size > MAX_BYTES:
                        raise SecError("source_too_large")
                    f.write(piece)
                    hasher.update(piece)
            if identity and length and int(length) != size:
                raise SecError("malformed_response")
            body = path.read_bytes()
            try:
                value = validated(body, validate)
            except SecError as exc:
                exc.source_bytes = size
                raise
            digest = hasher.hexdigest()
            os.replace(path, self.directory / digest)
            return value, {
                "url": url,
                "sha256": digest,
                "source_bytes": size,
                "http_status": 200,
                "retrieved_at": datetime.now(UTC).isoformat(),
                "content_type": response.headers.get("content-type"),
                "etag": response.headers.get("etag"),
                "last_modified": response.headers.get("last-modified"),
            }
        finally:
            if path is not None:
                path.unlink(missing_ok=True)
