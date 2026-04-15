"""Verify Copilot Studio bot setup from Dataverse state.

Usage:
  python scripts/verify_agent_setup.py

Reads BOT_ID from .env. BOT_ID may be either a full Copilot Studio URL or a GUID.
"""

from __future__ import annotations

import json
import os
import re
import sys
from typing import Any

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from auth_helper import DATAVERSE_URL, get_token


def _extract_bot_id(value: str) -> str | None:
    value = (value or "").strip()
    if not value:
        return None
    m = re.search(r"/bots/([0-9a-fA-F-]{36})", value)
    if m:
        return m.group(1).lower()
    m = re.fullmatch(r"[0-9a-fA-F-]{36}", value)
    if m:
        return m.group(0).lower()
    return None


def _headers() -> dict[str, str]:
    token = get_token()
    return {
        "Authorization": f"Bearer {token}",
        "OData-MaxVersion": "4.0",
        "OData-Version": "4.0",
        "Accept": "application/json",
        "Content-Type": "application/json; charset=utf-8",
    }


def _api_get(path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    url = f"{DATAVERSE_URL}/api/data/v9.2/{path}"
    resp = requests.get(url, headers=_headers(), params=params, timeout=60)
    resp.raise_for_status()
    return resp.json()


def _load_json(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            loaded = json.loads(raw)
            if isinstance(loaded, dict):
                return loaded
        except json.JSONDecodeError:
            return {}
    return {}


def _assert(condition: bool, label: str, failures: list[str], warnings: list[str], *, warning: bool = False) -> None:
    if condition:
        print(f"[PASS] {label}")
        return
    if warning:
        print(f"[WARN] {label}")
        warnings.append(label)
    else:
        print(f"[FAIL] {label}")
        failures.append(label)


def verify() -> int:
    bot_env = os.environ.get("BOT_ID", "")
    bot_id = _extract_bot_id(bot_env)
    if not bot_id:
        print("[FAIL] BOT_ID is missing or invalid. Set BOT_ID in .env as URL or GUID.")
        return 2

    if not DATAVERSE_URL:
        print("[FAIL] DATAVERSE_URL is missing in .env")
        return 2

    print("=" * 64)
    print("Copilot Studio agent setup verification")
    print(f"Dataverse: {DATAVERSE_URL}")
    print(f"Bot ID:    {bot_id}")
    print("=" * 64)

    failures: list[str] = []
    warnings: list[str] = []

    bot = _api_get(
        f"bots({bot_id})?$select=name,configuration,applicationmanifestinformation"
    )
    print(f"Bot name:  {bot.get('name', '(unknown)')}")

    config = _load_json(bot.get("configuration"))
    ami = _load_json(bot.get("applicationmanifestinformation"))

    settings = config.get("settings", {})
    ai_settings = config.get("aISettings", {})
    recognizer = config.get("recognizer", {})
    channels = config.get("channels", [])
    channel_ids = {
        c.get("channelId")
        for c in channels
        if isinstance(c, dict) and c.get("channelId")
    }

    teams = ami.get("teams", {}) if isinstance(ami.get("teams"), dict) else {}
    copilot_chat = (
        ami.get("copilotChat", {})
        if isinstance(ami.get("copilotChat"), dict)
        else {}
    )

    print("\n-- Core configuration --")
    _assert(
        settings.get("GenerativeActionsEnabled") is True,
        "GenerativeActionsEnabled is enabled",
        failures,
        warnings,
    )
    _assert(
        recognizer.get("$kind") == "GenerativeAIRecognizer",
        "Recognizer kind is GenerativeAIRecognizer",
        failures,
        warnings,
    )
    _assert(
        ai_settings.get("optInUseLatestModels") is False,
        "optInUseLatestModels is false (model override protection)",
        failures,
        warnings,
    )

    print("\n-- Channels and manifest --")
    _assert(
        "msteams" in channel_ids,
        "msteams channel is configured",
        failures,
        warnings,
    )
    _assert(
        "Microsoft365Copilot" in channel_ids,
        "Microsoft365Copilot channel is configured",
        failures,
        warnings,
    )
    _assert(
        copilot_chat.get("isEnabled") is True,
        "copilotChat.isEnabled is true",
        failures,
        warnings,
    )
    _assert(
        bool(teams.get("shortDescription")),
        "teams.shortDescription is set",
        failures,
        warnings,
        warning=True,
    )
    _assert(
        bool(teams.get("longDescription")),
        "teams.longDescription is set",
        failures,
        warnings,
        warning=True,
    )
    _assert(
        bool(teams.get("developerName")),
        "teams.developerName is set",
        failures,
        warnings,
        warning=True,
    )

    print("\n-- Bot components --")
    comps = _api_get(
        "botcomponents",
        {
            "$filter": f"_parentbotid_value eq '{bot_id}' and (componenttype eq 15 or componenttype eq 9 or componenttype eq 1)",
            "$select": "botcomponentid,name,componenttype,schemaname,data,description",
        },
    ).get("value", [])

    gpt_comps = [c for c in comps if c.get("componenttype") == 15]
    action_comps = [
        c for c in comps if ".action." in (c.get("schemaname") or "")
    ]
    conv_start = [
        c
        for c in comps
        if c.get("componenttype") == 9
        and "ConversationStart" in (c.get("schemaname") or "")
    ]

    _assert(
        len(gpt_comps) == 1,
        "Exactly one GPT component exists",
        failures,
        warnings,
        warning=True,
    )
    _assert(
        len(action_comps) >= 1,
        f"At least one action component exists (found: {len(action_comps)})",
        failures,
        warnings,
        warning=True,
    )

    if gpt_comps:
        gpt_data = gpt_comps[0].get("data", "") or ""
        _assert(
            "instructions:" in gpt_data,
            "GPT component has instructions block",
            failures,
            warnings,
        )
        _assert(
            "conversationStarters:" in gpt_data,
            "GPT component has conversationStarters",
            failures,
            warnings,
        )
        _assert(
            bool(gpt_comps[0].get("description", "").strip()),
            "GPT component description is set",
            failures,
            warnings,
            warning=True,
        )

    _assert(
        len(conv_start) >= 1,
        "ConversationStart topic exists",
        failures,
        warnings,
    )

    if conv_start:
        cs_data = conv_start[0].get("data", "") or ""
        quick_reply_count = cs_data.count("kind: MessageBack")
        _assert(
            "quickReplies:" in cs_data,
            "ConversationStart has quickReplies section",
            failures,
            warnings,
        )
        _assert(
            quick_reply_count >= 3,
            f"ConversationStart has at least 3 quick replies (found: {quick_reply_count})",
            failures,
            warnings,
            warning=True,
        )

    print("\n" + "=" * 64)
    print(f"Failures: {len(failures)}")
    print(f"Warnings: {len(warnings)}")

    if failures:
        print("Result: FAILED")
        return 1

    print("Result: PASSED")
    return 0


def main() -> None:
    try:
        code = verify()
    except requests.HTTPError as exc:
        response = exc.response
        status = response.status_code if response is not None else "?"
        body = response.text[:500] if response is not None else str(exc)
        print(f"[FAIL] HTTP error: {status}")
        print(body)
        code = 1
    except Exception as exc:  # pragma: no cover
        print(f"[FAIL] Unexpected error: {exc}")
        code = 1

    raise SystemExit(code)


if __name__ == "__main__":
    main()
