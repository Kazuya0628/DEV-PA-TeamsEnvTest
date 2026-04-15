"""
Power Automate フローデプロイ -- インシデントステータス変更通知（Teams チャット）

Flow API + Embedded モードでデプロイする。

使い方:
  1. .env に DATAVERSE_URL, TENANT_ID を設定
  2. Power Automate 接続ページで Dataverse / Microsoft Teams 接続を事前作成
  3. python scripts/deploy_flow.py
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
API_VER = "api-version=2016-11-01"

FLOW_DISPLAY_NAME = "インシデントステータス変更通知"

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
            sys.exit(1)
        connections[connector_name] = found
        print(f"  ✅ {display}: {found}")
    return connections


def build_flow_definition(connections: dict) -> tuple:
    print("\n=== Step 3: フロー定義構築 ===")

    dataverse_conn = connections["shared_commondataserviceforapps"]
    teams_conn = connections["shared_teams"]

    status_expr = (
        "@if(equals(triggerOutputs()?['body/{prefix}_status'],100000000),'新規',"
        "if(equals(triggerOutputs()?['body/{prefix}_status'],100000001),'対応中',"
        "if(equals(triggerOutputs()?['body/{prefix}_status'],100000002),'解決済',"
        "if(equals(triggerOutputs()?['body/{prefix}_status'],100000003),'クローズ','不明'))))"
    ).replace("{prefix}", PREFIX)

    chat_body = (
        "<h3>&#128276; インシデントのステータスが変更されました</h3>"
        "<table border='1' cellpadding='8' cellspacing='0' style='border-collapse:collapse;'>"
        "<tr><td><b>タイトル</b></td><td>@{triggerOutputs()?['body/{prefix}_name']}</td></tr>"
        "<tr><td><b>新ステータス</b></td><td>@{outputs('Compose_Status_Label')}</td></tr>"
        "<tr><td><b>更新日時</b></td><td>"
        "@{formatDateTime(triggerOutputs()?['body/modifiedon'],'yyyy/MM/dd HH:mm')}"
        "</td></tr>"
        "</table>"
        "<p>このメッセージはインシデント管理システムから自動送信されています。</p>"
    ).replace("{prefix}", PREFIX)

    definition = {
        "$schema": "https://schema.management.azure.com/providers/Microsoft.Logic/schemas/2016-06-01/workflowdefinition.json#",
        "contentVersion": "1.0.0.0",
        "parameters": {
            "$authentication": {"defaultValue": {}, "type": "SecureObject"},
            "$connections": {"defaultValue": {}, "type": "Object"},
        },
        "triggers": {
            "When_status_changes": {
                "type": "OpenApiConnectionWebhook",
                "inputs": {
                    "host": {
                        "apiId": "/providers/Microsoft.PowerApps/apis/shared_commondataserviceforapps",
                        "connectionName": "shared_commondataserviceforapps",
                        "operationId": "SubscribeWebhookTrigger",
                    },
                    "parameters": {
                        "subscriptionRequest/message": 3,
                        "subscriptionRequest/entityname": f"{PREFIX}_incident",
                        "subscriptionRequest/scope": 4,
                        "subscriptionRequest/filteringattributes": f"{PREFIX}_status",
                        "subscriptionRequest/runas": 3,
                    },
                    "authentication": "@parameters('$authentication')",
                },
            },
        },
        "actions": {
            "Get_Creator": {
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
                        "$select": "fullname,azureactivedirectoryobjectid",
                    },
                    "authentication": "@parameters('$authentication')",
                },
            },
            "Compose_Status_Label": {
                "type": "Compose",
                "runAfter": {"Get_Creator": ["Succeeded"]},
                "inputs": status_expr,
            },
            "Check_User_Id": {
                "type": "If",
                "runAfter": {"Compose_Status_Label": ["Succeeded"]},
                "expression": {
                    "not": {
                        "equals": [
                            "@coalesce(outputs('Get_Creator')?['body/azureactivedirectoryobjectid'],'')",
                            "",
                        ]
                    }
                },
                "actions": {
                    "Post_Chat_to_Creator": {
                        "type": "OpenApiConnection",
                        "inputs": {
                            "host": {
                                "apiId": "/providers/Microsoft.PowerApps/apis/shared_teams",
                                "connectionName": "shared_teams",
                                "operationId": "PostMessageToConversation",
                            },
                            "parameters": {
                                "poster": "Flow bot",
                                "location": "Chat with Flow bot",
                                "body/recipient": "@{outputs('Get_Creator')?['body/azureactivedirectoryobjectid']};",
                                "body/messageBody": chat_body,
                            },
                            "authentication": "@parameters('$authentication')",
                        },
                    },
                },
                "else": {"actions": {}},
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
        debug_path = "scripts/flow_status_notify_debug.json"
        with open(debug_path, "w", encoding="utf-8") as ff:
            json.dump(flow_payload, ff, ensure_ascii=False, indent=2)
        print(f"\n  ❌ デプロイ失敗: {e}")
        print(f"  デバッグ JSON: {debug_path}")
        sys.exit(1)


def main():
    print("=" * 60)
    print("  Power Automate フローデプロイ -- ステータス変更通知")
    print(f"  フロー名: {FLOW_DISPLAY_NAME}")
    print("  通知先: 起票者の Teams チャット (Embedded モード)")
    print("=" * 60)

    env_id = resolve_environment_id()
    connections = find_connections(env_id)
    definition, conn_refs = build_flow_definition(connections)
    deploy_flow(env_id, definition, conn_refs)

    print("\n✅ 完了!")
    print("  トリガー: インシデントのステータス変更時")
    print("  アクション: 起票者に Teams チャットで通知")


if __name__ == "__main__":
    main()
