"""Polite HTTP helper: retries, on-disk cache, simple rate limiting."""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import requests

from ..config import CACHE

UA = {"User-Agent": "CycloneScope-research/0.1 (non-commercial student project)"}
_last_call: dict[str, float] = {}


def _throttle(host: str, min_interval: float) -> None:
    now = time.monotonic()
    wait = _last_call.get(host, 0) + min_interval - now
    if wait > 0:
        time.sleep(wait)
    _last_call[host] = time.monotonic()


def get(url: str, params: dict | None = None, timeout: int = 120, retries: int = 4,
        min_interval: float = 0.0) -> requests.Response:
    host = url.split("/")[2]
    last_err: Exception | None = None
    for attempt in range(retries):
        _throttle(host, min_interval)
        try:
            r = requests.get(url, params=params, headers=UA, timeout=timeout)
            if r.status_code == 429:  # rate limited: back off hard
                wait = 60 * (attempt + 1)
                print(f"  429 from {host}; sleeping {wait}s")
                time.sleep(wait)
                continue
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            last_err = e
            print(f"  retry {attempt + 1}/{retries} {url}: {e}")
            time.sleep(2 ** attempt)
    raise RuntimeError(f"failed: {url}: {last_err}")


def get_json_cached(url: str, params: dict, namespace: str, min_interval: float = 0.0,
                    timeout: int = 180) -> object:
    """GET JSON with a content-addressed cache under data/raw/cache/<namespace>/."""
    key = hashlib.sha1((url + json.dumps(params, sort_keys=True)).encode()).hexdigest()[:20]
    folder = CACHE / namespace
    folder.mkdir(parents=True, exist_ok=True)
    path: Path = folder / f"{key}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    data = get(url, params=params, min_interval=min_interval, timeout=timeout).json()
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    tmp.replace(path)  # atomic
    return data
