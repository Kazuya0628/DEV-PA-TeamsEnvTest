"""
Teams チャネル公開スクリプト
- Copilot Studio エージェントを Teams チャネルに公開
- Power Apps Code App の Teams 追加パッケージを出力

使い方:
  python scripts/publish_to_teams.py
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import requests
from dotenv import load_dotenv
from auth_helper import get_token, DATAVERSE_URL as _DV_URL

load_dotenv()

DATAVERSE_URL = _DV_URL
SOLUTION_NAME = os.environ.get("SOLUTION_NAME", "IncidentManagement")
BOT_ID = os.environ.get("BOT_ID", "")
PREFIX = os.environ.get("PUBLISHER_PREFIX", "geek")
ENVIRONMENT_ID = os.environ.get("ENVIRONMENT_ID", "")

# Teams マニフェスト設定
TEAMS_SHORT_DESCRIPTION = "社内インシデントの起票・検索・管理を行うAIアシスタント"
TEAMS_LONG_DESCRIPTION = (
    "インシデント管理アシスタントは、社内のITインシデントを効率的に管理するためのAIエージェントです。"
    "インシデントの起票・検索・ステータス確認・担当者への通知など、インシデント管理業務を自然言語でサポートします。"
)
TEAMS_ACCENT_COLOR = "#1e293b"
TEAMS_DEVELOPER_NAME = "IT管理部門"


def get_headers() -> dict:
    token = get_token()
    return {
        "Authorization": f"Bearer {token}",
        "OData-MaxVersion": "4.0",
        "OData-Version": "4.0",
        "Accept": "application/json",
        "Content-Type": "application/json; charset=utf-8",
        "MSCRM.SolutionName": SOLUTION_NAME,
    }


def api_get(path, params=None):
    r = requests.get(f"{DATAVERSE_URL}/api/data/v9.2/{path}",
                     headers=get_headers(), params=params)
    r.raise_for_status()
    return r.json()


def api_patch(path, body):
    h = get_headers()
    h["If-Match"] = "*"
    r = requests.patch(f"{DATAVERSE_URL}/api/data/v9.2/{path}",
                       headers=h, json=body)
    if not r.ok:
        print(f"  API ERROR {r.status_code}: {r.text[:500]}")
    r.raise_for_status()
    return r


def api_post(path, body):
    r = requests.post(f"{DATAVERSE_URL}/api/data/v9.2/{path}",
                      headers=get_headers(), json=body)
    if not r.ok:
        print(f"  API ERROR {r.status_code}: {r.text[:500]}")
    r.raise_for_status()
    return r


# ── Step 1: エージェント Teams チャネル設定 ──────────────────

def step1_set_channel_manifest(bot_id: str):
    print("\n=== Step 1: Teams チャネルマニフェスト設定 ===")

    bot_data = api_get(f"bots({bot_id})?$select=applicationmanifestinformation,iconbase64,name")
    existing_ami = json.loads(bot_data.get("applicationmanifestinformation", "{}") or "{}")
    existing_teams = existing_ami.get("teams", {})
    print(f"  既存 teams キー: {list(existing_teams.keys())}")

    existing_teams["shortDescription"] = TEAMS_SHORT_DESCRIPTION[:80]
    existing_teams["longDescription"] = TEAMS_LONG_DESCRIPTION[:3400]
    existing_teams["accentColor"] = TEAMS_ACCENT_COLOR
    existing_teams["developerName"] = TEAMS_DEVELOPER_NAME[:32]

    # アイコン設定
    try:
        from generate_icon_png import generate_icons
        icons = generate_icons()
        existing_teams["colorIcon"] = icons["color"]["base64"]
        existing_teams["outlineIcon"] = icons["outline"]["base64"]
        print(f"  アイコン設定: {icons['color']['dimensions']}, {icons['outline']['dimensions']}")
    except Exception as e:
        icon_b64 = bot_data.get("iconbase64")
        if icon_b64:
            existing_teams["colorIcon"] = icon_b64
            existing_teams["outlineIcon"] = icon_b64
        print(f"  アイコン: iconbase64 をフォールバック使用 ({e})")

    existing_ami["teams"] = existing_teams
    copilot_chat = existing_ami.get("copilotChat", {})
    copilot_chat["isEnabled"] = True
    existing_ami["copilotChat"] = copilot_chat

    api_patch(f"bots({bot_id})", {
        "name": bot_data["name"],
        "applicationmanifestinformation": json.dumps(existing_ami),
    })
    print("  チャネルマニフェスト更新完了")


# ── Step 2: チャネル有効化 & 公開 ─────────────────────────────

def step2_publish_to_channels(bot_id: str):
    print("\n=== Step 2: Teams チャネル公開 ===")

    # PvaPublish
    try:
        api_post(f"bots({bot_id})/Microsoft.Dynamics.CRM.PvaPublish", {})
        print("  エージェント公開完了")
    except Exception as e:
        print(f"  ⚠️ 公開エラー: {e}")

    # チャネル設定
    bot_data = api_get(f"bots({bot_id})?$select=configuration")
    config = json.loads(bot_data.get("configuration", "{}") or "{}")
    channels = config.get("channels", [])
    channel_ids = [ch.get("channelId") for ch in channels]
    print(f"  現在のチャネル: {channel_ids}")

    updated = False
    if "msteams" not in channel_ids:
        channels.append({"id": None, "channelId": "msteams", "channelSpecifier": None, "displayName": None})
        print("  Teams チャネルを追加")
        updated = True
    else:
        print("  Teams チャネル: 設定済み")

    if "Microsoft365Copilot" not in channel_ids:
        channels.append({"id": None, "channelId": "Microsoft365Copilot", "channelSpecifier": None, "displayName": None})
        print("  Microsoft 365 Copilot チャネルを追加")
        updated = True
    else:
        print("  Microsoft 365 Copilot チャネル: 設定済み")

    if updated:
        config["channels"] = channels
        api_patch(f"bots({bot_id})", {"configuration": json.dumps(config)})
        print("  チャネル設定更新完了")

    # 最終公開
    try:
        api_post(f"bots({bot_id})/Microsoft.Dynamics.CRM.PvaPublish", {})
        print("  最終公開完了")
    except Exception as e:
        print(f"  ⚠️ 最終公開エラー: {e}")


# ── Step 3: Power Apps の Teams URL 取得 ──────────────────────

def step3_print_app_info():
    print("\n=== Step 3: Power Apps Teams 追加手順 ===")
    env_id = ENVIRONMENT_ID
    app_id = "f32cbe9f-df6f-42e3-a267-c1e62c88448d"  # power.config.json から

    print(f"""
  Power Apps をチームに追加するには 2 種類の方法があります。

  【方法 A】個人アプリとして追加（簡単）
  ─────────────────────────────────────
  1. Teams アプリ → 「Power Apps」を検索してインストール
  2. Power Apps アプリ内 → 「ビルド」タブ
  3. 環境を選択 → インシデント管理アプリを選択 → 「追加」

  【方法 B】チャネルタブとして追加（チーム共有）
  ─────────────────────────────────────────────
  1. Teams のチャネル → 「+」タブ追加
  2. 「Power Apps」を選択
  3. アプリ一覧から「インシデント管理」を選択
  4. 「保存」

  【アプリ情報】
    環境 ID: {env_id}
    アプリ直接URL: https://apps.powerapps.com/play/e/{env_id}/app/{app_id}
""")


# ── メイン ────────────────────────────────────────────────────

def main():
    print("=" * 60)
    print("  Teams 公開スクリプト")
    print("=" * 60)

    if not BOT_ID:
        print("  ERROR: .env に BOT_ID が設定されていません")
        return

    print(f"  BOT_ID: {BOT_ID}")

    step1_set_channel_manifest(BOT_ID)
    step2_publish_to_channels(BOT_ID)
    step3_print_app_info()

    print("\n" + "=" * 60)
    print("  ✅ 完了！")
    print()
    print("  【Copilot Studio エージェントを Teams で使う手順】")
    print("  1. Copilot Studio (https://copilotstudio.microsoft.com) を開く")
    print("  2. 「インシデント管理アシスタント」を選択")
    print("  3. 「チャネル」タブ → 「Microsoft Teams」")
    print("  4. 「Teams で開く」または「アプリを開く」をクリック")
    print("  5. Teams アプリとして組織内に配布可能")
    print("=" * 60)


if __name__ == "__main__":
    main()
