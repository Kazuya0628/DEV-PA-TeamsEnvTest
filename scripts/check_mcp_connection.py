"""MCP Server 接続の状態を診断するスクリプト"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from auth_helper import get_token, DATAVERSE_URL
from dotenv import load_dotenv
import requests

load_dotenv()

BOT_ID = os.environ.get("BOT_ID", "c1890f1f-ff36-f111-88b4-000d3a310a77")

def get_headers(token=None):
    if token is None:
        token = get_token()
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    }

def main():
    token = get_token()
    headers = get_headers(token)

    print("=" * 60)
    print("MCP Server 接続診断")
    print("=" * 60)

    # 1. Action component の接続参照を取得
    print("\n--- 1. Action Component (MCP) ---")
    r = requests.get(
        f"{DATAVERSE_URL}/api/data/v9.2/botcomponents",
        headers=headers,
        params={
            "$filter": f"schemaname eq 'geek_IncidentAgent.action.MicrosoftDataverse-MicrosoftDataverseMCP'",
            "$select": "botcomponentid,name,data,statecode,statuscode"
        }
    )
    r.raise_for_status()
    comps = r.json().get("value", [])
    if not comps:
        print("  ERROR: Action component not found!")
        return
    action = comps[0]
    print(f"  ID: {action['botcomponentid']}")
    print(f"  State: {action['statecode']}, Status: {action['statuscode']}")
    data_yaml = action.get("data", "")
    print(f"  Data:\n{data_yaml}")

    # connectionReference を抽出
    conn_ref = None
    for line in data_yaml.splitlines():
        if "connectionReference:" in line:
            conn_ref = line.split("connectionReference:")[-1].strip()
            break
    print(f"\n  Connection Reference: {conn_ref}")

    # 2. connectionreferences テーブルを確認
    print("\n--- 2. Connection References ---")
    r = requests.get(
        f"{DATAVERSE_URL}/api/data/v9.2/connectionreferences",
        headers=headers,
        params={
            "$filter": f"contains(connectionreferencelogicalname,'{conn_ref or 'commondataservice'}')",
            "$select": "connectionreferenceid,connectionreferencelogicalname,connectionid,connectorid,statecode,statuscode"
        }
    )
    if r.ok:
        refs = r.json().get("value", [])
        print(f"  Found: {len(refs)}")
        for ref in refs:
            print(f"    ID: {ref['connectionreferenceid']}")
            print(f"    LogicalName: {ref.get('connectionreferencelogicalname')}")
            print(f"    ConnectorId: {ref.get('connectorid')}")
            print(f"    ConnectionId: {ref.get('connectionid')}")
            print(f"    State: {ref.get('statecode')}, Status: {ref.get('statuscode')}")
    else:
        print(f"  Error: {r.status_code} - {r.text[:300]}")

    # 3. 全 connectionreferences で commondataservice を検索
    print("\n--- 3. All Dataverse Connection References ---")
    r = requests.get(
        f"{DATAVERSE_URL}/api/data/v9.2/connectionreferences",
        headers=headers,
        params={
            "$filter": "contains(connectorid,'commondataservice')",
            "$select": "connectionreferenceid,connectionreferencelogicalname,connectionid,connectorid,statecode,statuscode",
            "$top": "10"
        }
    )
    if r.ok:
        refs = r.json().get("value", [])
        print(f"  Found: {len(refs)}")
        for ref in refs:
            print(f"    LogicalName: {ref.get('connectionreferencelogicalname')}")
            print(f"    ConnectorId: {ref.get('connectorid')}")
            print(f"    ConnectionId: {ref.get('connectionid')}")
            print(f"    State: {ref.get('statecode')}, Status: {ref.get('statuscode')}")
    else:
        print(f"  Error: {r.status_code} - {r.text[:300]}")

    # 4. Bot の Escalate トピックの data を確認
    print("\n--- 4. Escalate Topic ---")
    r = requests.get(
        f"{DATAVERSE_URL}/api/data/v9.2/botcomponents",
        headers=headers,
        params={
            "$filter": "schemaname eq 'geek_IncidentAgent.topic.Escalate'",
            "$select": "botcomponentid,name,data,statecode,statuscode"
        }
    )
    if r.ok:
        comps = r.json().get("value", [])
        for comp in comps:
            print(f"  ID: {comp['botcomponentid']}")
            print(f"  State: {comp['statecode']}, Status: {comp['statuscode']}")
            print(f"  Data:\n{comp.get('data', '')}")
    else:
        print(f"  Error: {r.status_code}")

    # 5. Fallback トピックの data を確認
    print("\n--- 5. Fallback Topic ---")
    r = requests.get(
        f"{DATAVERSE_URL}/api/data/v9.2/botcomponents",
        headers=headers,
        params={
            "$filter": "schemaname eq 'geek_IncidentAgent.topic.Fallback'",
            "$select": "botcomponentid,name,data,statecode,statuscode"
        }
    )
    if r.ok:
        comps = r.json().get("value", [])
        for comp in comps:
            print(f"  ID: {comp['botcomponentid']}")
            print(f"  State: {comp['statecode']}, Status: {comp['statuscode']}")
            print(f"  Data:\n{comp.get('data', '')}")
    else:
        print(f"  Error: {r.status_code}")

    # 6. 環境の MCP Preview 設定確認
    print("\n--- 6. Environment Settings ---")
    r = requests.get(
        f"{DATAVERSE_URL}/api/data/v9.2/organizations",
        headers=headers,
        params={
            "$select": "orgid,name,uniquename"
        }
    )
    if r.ok:
        orgs = r.json().get("value", [])
        for org in orgs:
            print(f"  Org: {org.get('name')} ({org.get('uniquename')})")
            print(f"  OrgId: {org.get('orgid')}")
    else:
        print(f"  Error: {r.status_code}")

if __name__ == "__main__":
    main()
