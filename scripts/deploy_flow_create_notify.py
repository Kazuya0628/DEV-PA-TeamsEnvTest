"""
Power Automate フローデプロイ -- インシデント起票通知（Teams チャネル投稿）

Flow API + Embedded モードでデプロイする。

使い方:
  1. .env に DATAVERSE_URL, TENANT_ID, TEAMS_TEAM_NAME, TEAMS_CHANNEL_NAME を設定
  2. Power Automate 接続ページで Dataverse / Microsoft Teams 接続を事前作成
  3. python scripts/deploy_flow_create_notify.py
"""

import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import requests
from dotenv import load_dotenv
from auth_helper import get_token as _get_token, DATAVERSE_URL

load_dotenv()

PREFIX = os.environ.get("PUBLISHER_PREFIX", "geek")

FLOW_API = "https://api.flow.microsoft.com"
POWERAPPS_API = "https://api.powerapps.com"
GRAPH_API = "https://graph.microsoft.com"
API_VER = "api-version=2016-11-01"

FLOW_DISPLAY_NAME = "インシデント起票通知"

CONNECTORS_NEEDED = {
    "shared_commondataserviceforapps": "Dataverse",
    "shared_teams": "Microsoft Teams",
}


def flow_api_call(method, path, body=None):
    url = f"{FLOW_API}{path}{'&' if '?' in path else '?'}{API_VER}"
    headers = {
        "Authorization": f"Bearer {_get_token(scope='https://service.flow.microsoft.com/.default')}",
        "Content-Type": "application/json",
    }
    r = requests.request(method, url, headers=headers, json=body)
    if not r.ok:
        print(f"  API ERROR {r.status_code}: {r.text[:500]}")
    r.raise_for_status()
    return r.json() if r.content else None


def powerapps_api_call(method, path, params=None):
    url = f"{POWERAPPS_API}{path}"
    headers = {
        "Authorization": f"Bearer {_get_token(scope='https://service.powerapps.com/.default')}",
        "Content-Type": "application/json",
    }
    r = requests.request(method, url, headers=headers,
                         params={**(params or {}), "api-version": "2016-11-01"})
    if not r.ok:
        print(f"  API ERROR {r.status_code}: {r.text[:500]}")
    r.raise_for_status()
    return r.json() if r.content else None


def graph_api_call(method, path):
    token = _get_token(scope="https://graph.microsoft.com/.default")
    r = requests.request(method, f"{GRAPH_API}{path}",
                         headers={"Authorization": f"Bearer {token}", "Accept": "application/json"})
    if not r.ok:
        print(f"  Graph API ERROR {r.status_code}: {r.text[:500]}")
    r.raise_for_status()
    return r.json()


def resolve_environment_id() -> str:
    print("\n=== Step 1: 環境 ID 解決 ===")
    envs = flow_api_call("GET", "/providers/Microsoft.ProcessSimple/environments")
    for env in envs.get("value", []):
        props = env.get("properties", {})
        linked = props.get("linkedEnvironmentMetadata", {})
        instance_url = (linked.get("instanceUrl") or "").rstrip("/")
        if instance_url == DATAVERSE_URL:
            env_id = env["name"]
            print(f"  環境 ID: {env_id}")
            return env_id
    raise RuntimeError(f"環境が見つかりません。DATAVERSE_URL='{DATAVERSE_URL}'")


def find_teams_channel() -> tuple:
    print("\n=== Step 1.5: Teams チャネル検索 ===")
    teams = graph_api_call("GET", "/v1.0/me/joinedTeams?$select=id,displayName")
    team_list = teams.get("value", [])
    target_team = os.environ.get("TEAMS_TEAM_NAME", "")
    target_channel = os.environ.get("TEAMS_CHANNEL_NAME", "")

    selected_team = None
    if target_team:
        for t in team_list:
            if t["displayName"] == target_team:
                selected_team = t
                break
    if not selected_team:
        selected_team = team_list[0]
    print(f"  選択チーム: {selected_team['displayName']}")

    team_id = selected_team["id"]
    channels = graph_api_call("GET", f"/v1.0/teams/{team_id}/channels?$select=id,displayName")
    ch_list = channels.get("value", [])

    selected_channel = None
    if target_channel:
        for c in ch_list:
            if c["displayName"] == target_channel:
                selected_channel = c
                break
    if not selected_channel:
        for c in ch_list:
            if c["displayName"] in ("General", "一般"):
                selected_channel = c
                break
        if not selected_channel:
            selected_channel = ch_list[0]
    print(f"  選択チャネル: {selected_channel['displayName']}")
    return team_id, selected_channel["id"]


def find_connections(env_id: str) -> dict:
    print("\n=== Step 2: 接続検索 ===")
    connections = {}
    for connector_name, display in CONNECTORS_NEEDED.items():
        resp = None
        for attempt in range(6):
            try:
                resp = powerapps_api_call(
                    "GET",
                    f"/providers/Microsoft.PowerApps/apis/{connector_name}/connections",
                    {"$filter": f"environment eq '{env_id}'"},
                )
                break
            except Exception as e:
                if attempt < 5 and ("504" in str(e) or "502" in str(e) or "Timeout" in str(e)):
                    wait = 30 * (attempt + 1)
                    print(f"  ⏳ {display}: タイムアウト、{wait}秒後にリトライ ({attempt + 1}/6)")
                    time.sleep(wait)
                else:
                    raise
        if resp is None:
            print(f"  ❌ {display}: API 応答なし")
            sys.exit(1)
        found = None
        for conn in resp.get("value", []):
            statuses = conn.get("properties", {}).get("statuses", [])
            if any(s.get("status") == "Connected" for s in statuses):
                found = conn["name"]
                break
        if not found:
            print(f"  ❌ {display} ({connector_name}): 接続が見つかりません")
            print(f"     → https://make.powerautomate.com/connections で作成してください")
            sys.exit(1)
        connections[connector_name] = found
        print(f"  ✅ {display}: {found}")
    return connections


def build_flow_definition(connections: dict, team_id: str, channel_id: str) -> dict:
    print("\n=== Step 3: フロー定義構築 ===")

    dataverse_conn = connections["shared_commondataserviceforapps"]
    teams_conn = connections["shared_teams"]

    status_expr = (
        "@if(equals(triggerOutputs()?['body/{prefix}_status'],100000000),'新規',"
        "if(equals(triggerOutputs()?['body/{prefix}_status'],100000001),'対応中',"
        "if(equals(triggerOutputs()?['body/{prefix}_status'],100000002),'解決済',"
        "if(equals(triggerOutputs()?['body/{prefix}_status'],100000003),'クローズ','不明'))))"
    ).replace("{prefix}", PREFIX)

    teams_body = (
        "<h3>&#128680; 新しいインシデントが起票されました</h3>"
        "<table border='1' cellpadding='8' cellspacing='0' style='border-collapse:collapse;'>"
        "<tr><td><b>タイトル</b></td><td>@{triggerOutputs()?['body/{prefix}_name']}</td></tr>"
        "<tr><td><b>説明</b></td><td>@{coalesce(triggerOutputs()?['body/{prefix}_description'],'（説明なし）')}</td></tr>"
        "<tr><td><b>ステータス</b></td><td>@{outputs('Compose_Status_Label')}</td></tr>"
        "<tr><td><b>起票者</b></td><td>@{outputs('Get_Reporter')?['body/fullname']}</td></tr>"
        "<tr><td><b>起票日時</b></td><td>@{formatDateTime(triggerOutputs()?['body/createdon'],'yyyy/MM/dd HH:mm')}</td></tr>"
        "</table>"
    ).replace("{prefix}", PREFIX)

    definition = {
        "$schema": "https://schema.management.azure.com/providers/Microsoft.Logic/schemas/2016-06-01/workflowdefinition.json#",
        "contentVersion": "1.0.0.0",
        "parameters": {
            "$authentication": {"defaultValue": {}, "type": "SecureObject"},
            "$connections": {"defaultValue": {}, "type": "Object"},
        },
        "triggers": {
            "When_incident_created": {
                "type": "OpenApiConnectionWebhook",
                "inputs": {
                    "host": {
                        "apiId": "/providers/Microsoft.PowerApps/apis/shared_commondataserviceforapps",
                        "connectionName": "shared_commondataserviceforapps",
                        "operationId": "SubscribeWebhookTrigger",
                    },
                    "parameters": {
                        "subscriptionRequest/message": 1,
                        "subscriptionRequest/entityname": f"{PREFIX}_incident",
                        "subscriptionRequest/scope": 4,
                        "subscriptionRequest/runas": 3,
                    },
                    "authentication": "@parameters('$authentication')",
                },
            },
        },
        "actions": {
            "Get_Reporter": {
                "type": "OpenApiConnection",
                "runAfter": {},
                "inputs": {
                    "host": {
                        "apiId": "/providers/Microsoft.PowerApps/apis/shared_commondataserviceforapps",
                        "connectionName": "shared_commondataserviceforapps",
                        "operationId": "GetItem",
                    },
                    "parameters": {
                        "entityName": "systemusers",
                        "recordId": "@triggerOutputs()?['body/_createdby_value']",
                        "$select": "fullname",
                    },
                    "authentication": "@parameters('$authentication')",
                },
            },
            "Compose_Status_Label": {
                "type": "Compose",
                "runAfter": {"Get_Reporter": ["Succeeded"]},
                "inputs": status_expr,
            },
            "Post_to_Teams_Channel": {
                "type": "OpenApiConnection",
                "runAfter": {"Compose_Status_Label": ["Succeeded"]},
                "inputs": {
                    "host": {
                        "apiId": "/providers/Microsoft.PowerApps/apis/shared_teams",
                        "connectionName": "shared_teams",
                        "operationId": "PostMessageToConversation",
                    },
                    "parameters": {
                        "poster": "Flow bot",
                        "location": "Channel",
                        "body/recipient": {
                            "groupId": team_id,
                            "channelId": channel_id,
                        },
                        "body/messageBody": teams_body,
                    },
                    "authentication": "@parameters('$authentication')",
                },
            },
        },
    }

    connection_references = {
        "shared_commondataserviceforapps": {
            "connectionName": dataverse_conn,
            "source": "Embedded",
            "id": "/providers/Microsoft.PowerApps/apis/shared_commondataserviceforapps",
            "tier": "NotSpecified",
        },
        "shared_teams": {
            "connectionName": teams_conn,
            "source": "Embedded",
            "id": "/providers/Microsoft.PowerApps/apis/shared_teams",
            "tier": "NotSpecified",
        },
    }

    print("  フロー定義構築完了")
    return definition, connection_references


def deploy_flow(env_id: str, definition: dict, connection_references: dict):
    print("\n=== Step 4: フローデプロイ ===")

    # 既存フロー検索・削除
    flows_resp = flow_api_call(
        "GET",
        f"/providers/Microsoft.ProcessSimple/environments/{env_id}/flows"
    )
    for f in flows_resp.get("value", []):
        if f.get("properties", {}).get("displayName") == FLOW_DISPLAY_NAME:
            fid = f["name"]
            print(f"  既存フロー削除: {fid}")
            try:
                flow_api_call("DELETE",
                    f"/providers/Microsoft.ProcessSimple/environments/{env_id}/flows/{fid}")
            except Exception:
                print("  ⚠️  削除失敗（続行）")
            break

    # 既存フロー（Dataverse workflow テーブル側）も削除
    try:
        dv_token = _get_token()
        dv_headers = {
            "Authorization": f"Bearer {dv_token}",
            "OData-MaxVersion": "4.0", "OData-Version": "4.0",
            "Accept": "application/json",
            "Content-Type": "application/json; charset=utf-8",
        }
        r = requests.get(
            f"{DATAVERSE_URL}/api/data/v9.2/workflows?"
            f"$filter=name eq '{FLOW_DISPLAY_NAME}' and category eq 5"
            f"&$select=workflowid,statecode",
            headers=dv_headers)
        if r.ok:
            for wf in r.json().get("value", []):
                wfid = wf["workflowid"]
                print(f"  Dataverse 側の既存フロー削除: {wfid}")
                requests.patch(f"{DATAVERSE_URL}/api/data/v9.2/workflows({wfid})",
                    headers=dv_headers, json={"statecode": 0, "statuscode": 1})
                requests.delete(f"{DATAVERSE_URL}/api/data/v9.2/workflows({wfid})",
                    headers=dv_headers)
    except Exception as e:
        print(f"  ⚠️  Dataverse 側クリーンアップ: {e}")

    flow_payload = {
        "properties": {
            "displayName": FLOW_DISPLAY_NAME,
            "definition": definition,
            "connectionReferences": connection_references,
            "state": "Started",
            "environment": {"name": env_id},
        }
    }

    try:
        print("  新規フロー作成")
        result = flow_api_call(
            "POST",
            f"/providers/Microsoft.ProcessSimple/environments/{env_id}/flows",
            flow_payload,
        )
        new_id = result.get("name", "unknown")
        print(f"  ✅ フローデプロイ成功! ID: {new_id}")
    except Exception as e:
        debug_path = "scripts/flow_create_notify_debug.json"
        with open(debug_path, "w", encoding="utf-8") as ff:
            json.dump(flow_payload, ff, ensure_ascii=False, indent=2)
        print(f"\n  ❌ デプロイ失敗: {e}")
        print(f"  デバッグ JSON: {debug_path}")
        sys.exit(1)


def main():
    print("=" * 60)
    print("  Power Automate フローデプロイ -- インシデント起票通知")
    print(f"  フロー名: {FLOW_DISPLAY_NAME}")
    print("  通知先: Teams チャネル (Embedded モード)")
    print("=" * 60)

    env_id = resolve_environment_id()
    team_id, channel_id = find_teams_channel()
    connections = find_connections(env_id)
    definition, conn_refs = build_flow_definition(connections, team_id, channel_id)
    deploy_flow(env_id, definition, conn_refs)

    print("\n✅ 完了!")
    print("  トリガー: インシデント新規作成時")
    print("  アクション: Teams チャネルに通知")


if __name__ == "__main__":
    main()
