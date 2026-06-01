"""
Coding platform data fetchers for Codeforces and other competitive programming platforms.

Follows the same architecture as github.py: fetch → cache → return structured dict.
"""

import json
import logging
import os
import requests

from pathlib import Path
from config import DEVELOPMENT_MODE

logger = logging.getLogger(__name__)

CODEFORCES_API_BASE = "https://codeforces.com/api"
REQUEST_TIMEOUT = 10


def fetch_codeforces_data(profile_url: str) -> dict:
    """Fetch user statistics from the Codeforces public REST API.

    Uses https://codeforces.com/api/user.info — no authentication required.

    Args:
        profile_url: Full Codeforces profile URL, e.g.
                     "https://codeforces.com/profile/Deep6908"

    Returns:
        dict with keys: platform, username, rating, max_rating, rank,
        max_rank, contribution, organization.
        Returns an empty dict on error.
    """
    handle = _extract_codeforces_handle(profile_url)
    if not handle:
        logger.warning(
            f"⚠️  Could not extract Codeforces handle from URL: {profile_url}"
        )
        return {}

    cache_filename = f"cache/codeforces_{handle}.json"

    # Return cached result in development mode
    if DEVELOPMENT_MODE and os.path.exists(cache_filename):
        logger.info(f"Loading cached Codeforces data from {cache_filename}")
        try:
            return json.loads(Path(cache_filename).read_text(encoding="utf-8"))
        except Exception as exc:
            logger.warning(f"Failed to read Codeforces cache {cache_filename}: {exc}")

    data = _call_codeforces_api(handle)

    if DEVELOPMENT_MODE and data:
        os.makedirs("cache", exist_ok=True)
        Path(cache_filename).write_text(
            json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    return data


def _extract_codeforces_handle(profile_url: str) -> str:
    """Extract the Codeforces handle from a profile URL.

    Handles both formats:
      - https://codeforces.com/profile/Deep6908  → "Deep6908"
      - https://codeforces.com/Deep6908          → "Deep6908"
    """
    try:
        url = profile_url.rstrip("/")
        parts = [p for p in url.split("/") if p]
        # The handle is always the last non-empty path segment
        return parts[-1] if parts else ""
    except Exception:
        return ""


def _call_codeforces_api(handle: str) -> dict:
    """Make the Codeforces user.info API call and return a normalised dict."""
    url = f"{CODEFORCES_API_BASE}/user.info"
    params = {"handles": handle}

    try:
        response = requests.get(url, params=params, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        payload = response.json()

        if payload.get("status") != "OK":
            logger.warning(
                f"Codeforces API returned non-OK status for handle '{handle}': "
                f"{payload.get('comment', 'unknown error')}"
            )
            return {}

        user = payload["result"][0]

        return {
            "platform": "codeforces",
            "username": user.get("handle", handle),
            "rating": user.get("rating", 0),
            "max_rating": user.get("maxRating", 0),
            "rank": user.get("rank", "unrated"),
            "max_rank": user.get("maxRank", "unrated"),
            "contribution": user.get("contribution", 0),
            "organization": user.get("organization", ""),
            "friend_of_count": user.get("friendOfCount", 0),
            "registered_at": user.get("registrationTimeSeconds", 0),
        }

    except requests.exceptions.Timeout:
        logger.error(f"Codeforces API timed out for handle '{handle}'")
    except requests.exceptions.RequestException as exc:
        logger.error(f"Codeforces API request failed for handle '{handle}': {exc}")
    except (KeyError, IndexError, ValueError) as exc:
        logger.error(
            f"Unexpected Codeforces API response structure for handle '{handle}': {exc}"
        )

    return {}
