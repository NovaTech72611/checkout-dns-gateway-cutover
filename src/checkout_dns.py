"""Small DNS gateway client for a storefront cutover."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.status = status
        self.detail = detail


@dataclass(frozen=True)
class RecordChange:
    record_type: str
    name: str
    content: str
    ttl: int = 300
    priority: int | None = None


class InfraiDns:
    def __init__(self, base_url: str = "https://api.infrai.cc"):
        key = os.environ.get("INFRAI_API_KEY")
        if not key:
            raise ValueError("INFRAI_API_KEY is required")
        self.base_url = base_url.rstrip("/")
        self.key = key

    def _request(self, method: str, path: str, *, query: dict[str, str] | None = None,
                 body: dict[str, Any] | None = None) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        if query:
            url = f"{url}?{urlencode(query)}"
        payload = None if body is None else json.dumps(body).encode("utf-8")
        request = Request(url, data=payload, method=method)
        request.add_header("Authorization", f"Bearer {self.key}")
        request.add_header("Content-Type", "application/json")
        for attempt in range(3):
            try:
                with urlopen(request, timeout=15) as response:
                    status = response.status
                    envelope = json.loads(response.read().decode("utf-8"))
            except HTTPError as error:
                status = error.code
                try:
                    envelope = json.loads(error.read().decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    if status >= 500:
                        raise InfraiError("HTTP_ERROR", error.reason, status) from error
                    raise InfraiError("HTTP_ERROR", error.reason, status) from error
                if status == 429 and attempt < 2:
                    delay = error.headers.get("Retry-After")
                    time.sleep(float(delay) if delay else 2 ** attempt)
                    continue
            except URLError as error:
                raise InfraiError("TRANSPORT_ERROR", str(error.reason), 0) from error
            if not envelope.get("ok"):
                detail = envelope.get("error", {})
                code = detail.get("code", "REQUEST_REJECTED") if isinstance(detail, dict) else "REQUEST_REJECTED"
                raise InfraiError(code, detail, status)
            return envelope
        raise InfraiError("RATE_LIMITED", "request retries exhausted", 429)

    def zone_id(self, domain: str) -> str:
        envelope = self._request("GET", "/v1/dns/domain/get", query={"domain": domain})
        zone_id = envelope["data"]["zone_id"]
        if not zone_id:
            raise InfraiError("INVALID_RESPONSE", "domain lookup returned an empty zone_id", 200)
        return str(zone_id)

    def upsert_record(self, zone_id: str, change: RecordChange) -> dict[str, Any]:
        body: dict[str, Any] = {
            "zone_id": zone_id,
            "record_type": change.record_type,
            "name": change.name,
            "content": change.content,
            "ttl": change.ttl,
        }
        if change.priority is not None:
            body["priority"] = change.priority
        return self._request("PUT", "/v1/dns/record/upsert", body=body)


def prepare_checkout_cutover(client: InfraiDns, domain: str, target: str) -> dict[str, Any]:
    """Point the storefront and return the zone used for the change."""
    zone_id = client.zone_id(domain)
    client.upsert_record(zone_id, RecordChange("CNAME", "checkout", target))
    return {"domain": domain, "zone_id": zone_id, "checkout_target": target}


if __name__ == "__main__":
    domain = os.environ.get("STOREFRONT_DOMAIN", "shop.example.com")
    target = os.environ.get("CHECKOUT_TARGET", "checkout.gateway.example.net")
    result = prepare_checkout_cutover(InfraiDns(), domain, target)
    print(json.dumps(result, indent=2))
