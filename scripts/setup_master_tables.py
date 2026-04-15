"""
マスタテーブル追加スクリプト

追加内容:
  - geek_assignee  : 担当者マスタ（新規テーブル）
  - geek_incidentstatus : ステータスマスタ（新規テーブル）
  - geek_incidents に geek_statusid Lookup 追加（→ geek_incidentstatus）
  - geek_incidents の geek_assigneeid を systemuser → geek_assignee に変更

使い方:
  python scripts/setup_master_tables.py
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import requests
from dotenv import load_dotenv
from auth_helper import get_token as _get_token

load_dotenv()

DATAVERSE_URL = os.environ["DATAVERSE_URL"].rstrip("/")
SOLUTION_NAME = os.environ.get("SOLUTION_NAME", "IncidentManagement")
PREFIX = os.environ.get("PUBLISHER_PREFIX", "geek")


# ── 認証 ──────────────────────────────────────────────────

def get_headers():
    token = _get_token()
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


def api_post(path, body):
    r = requests.post(f"{DATAVERSE_URL}/api/data/v9.2/{path}",
                      headers=get_headers(), json=body)
    if not r.ok:
        print(f"  API ERROR {r.status_code}: {r.text[:500]}")
    r.raise_for_status()
    return r


def api_patch(path, body):
    h = get_headers()
    h["If-Match"] = "*"
    r = requests.patch(f"{DATAVERSE_URL}/api/data/v9.2/{path}",
                       headers=h, json=body)
    if not r.ok:
        print(f"  API ERROR {r.status_code}: {r.text[:500]}")
    r.raise_for_status()
    return r


def api_put(path, body):
    h = get_headers()
    h["MSCRM.MergeLabels"] = "true"
    r = requests.put(f"{DATAVERSE_URL}/api/data/v9.2/{path}",
                     headers=h, json=body)
    r.raise_for_status()
    return r


def api_delete(path):
    r = requests.delete(f"{DATAVERSE_URL}/api/data/v9.2/{path}",
                        headers=get_headers())
    if not r.ok:
        print(f"  DELETE WARNING {r.status_code}: {r.text[:300]}")
    return r


def label_jp(text):
    return {"LocalizedLabels": [{"Label": text, "LanguageCode": 1041}]}


def retry_metadata(fn, description, max_attempts=5):
    for attempt in range(max_attempts):
        try:
            return fn()
        except requests.HTTPError as e:
            resp_text = ""
            if e.response is not None:
                try:
                    resp_text = e.response.text or ""
                except Exception:
                    pass
            err = str(e) + " " + resp_text
            err_lower = err.lower()
            if ("already exists" in err_lower or "same name" in err_lower
                    or "0x80044363" in err or "0x80048403" in err
                    or "not unique" in err_lower):
                print(f"  {description}: already exists — skipping")
                return None
            if "0x80040237" in err or "0x80040216" in err:
                wait = 10 * (attempt + 1)
                print(f"  {description}: lock contention, waiting {wait}s...")
                time.sleep(wait)
                continue
            raise
    raise RuntimeError(f"{description}: max retries exceeded")


def add_to_solution(component_id, component_type):
    try:
        api_post("AddSolutionComponent", {
            "ComponentId": component_id,
            "ComponentType": component_type,
            "SolutionUniqueName": SOLUTION_NAME,
            "AddRequiredComponents": False,
        })
        print(f"    ソリューション追加: type={component_type}, id={component_id}")
    except Exception as e:
        print(f"    AddSolutionComponent warning: {e}")


# ── Phase 1: テーブル作成 ──────────────────────────────────

def create_table(logical, display, plural, description, columns):
    def _create():
        body = {
            "@odata.type": "#Microsoft.Dynamics.CRM.EntityMetadata",
            "SchemaName": logical,
            "DisplayName": label_jp(display),
            "DisplayCollectionName": label_jp(plural),
            "Description": label_jp(description),
            "OwnershipType": "UserOwned",
            "IsActivity": False,
            "HasActivities": False,
            "HasNotes": False,
            "HasFeedback": False,
            "PrimaryNameAttribute": f"{PREFIX}_name",
            "Attributes": [
                {
                    "@odata.type": "#Microsoft.Dynamics.CRM.StringAttributeMetadata",
                    "SchemaName": f"{PREFIX}_name",
                    "DisplayName": label_jp("名前"),
                    "IsPrimaryName": True,
                    "RequiredLevel": {"Value": "ApplicationRequired"},
                    "FormatName": {"Value": "Text"},
                    "MaxLength": 200,
                }
            ],
        }
        r = api_post("EntityDefinitions", body)
        print(f"  テーブル '{logical}' 作成完了")
        return r

    retry_metadata(_create, f"テーブル {logical}")
    time.sleep(12)

    for col in columns:
        def _add_col(c=col):
            if c["type"] == "String":
                cb = {
                    "@odata.type": "#Microsoft.Dynamics.CRM.StringAttributeMetadata",
                    "SchemaName": c["logical"],
                    "DisplayName": label_jp(c["display"]),
                    "RequiredLevel": {"Value": "None"},
                    "FormatName": {"Value": "Text"},
                    "MaxLength": c.get("maxLength", 200),
                }
            elif c["type"] == "Integer":
                cb = {
                    "@odata.type": "#Microsoft.Dynamics.CRM.IntegerAttributeMetadata",
                    "SchemaName": c["logical"],
                    "DisplayName": label_jp(c["display"]),
                    "RequiredLevel": {"Value": "None"},
                    "MinValue": 0,
                    "MaxValue": 100000,
                }
            else:
                return
            api_post(f"EntityDefinitions(LogicalName='{logical}')/Attributes", cb)
            print(f"    列 '{c['logical']}' 追加完了")

        retry_metadata(_add_col, f"列 {col['logical']}")
        time.sleep(5)


def phase1_create_tables():
    print("\n=== Phase 1: テーブル作成 ===")

    # 担当者マスタ
    create_table(
        logical=f"{PREFIX}_assignee",
        display="担当者",
        plural="担当者",
        description="担当者マスタ",
        columns=[
            {"logical": f"{PREFIX}_email", "type": "String", "display": "メールアドレス", "maxLength": 300},
            {"logical": f"{PREFIX}_department", "type": "String", "display": "部署", "maxLength": 200},
            {"logical": f"{PREFIX}_phone", "type": "String", "display": "電話番号", "maxLength": 50},
        ],
    )

    # ステータスマスタ
    create_table(
        logical=f"{PREFIX}_incidentstatus",
        display="インシデントステータス",
        plural="インシデントステータス",
        description="インシデントステータスマスタ",
        columns=[
            {"logical": f"{PREFIX}_color", "type": "String", "display": "色（CSSクラス）", "maxLength": 200},
            {"logical": f"{PREFIX}_sortorder", "type": "Integer", "display": "表示順"},
        ],
    )


# ── Phase 2: 旧 Lookup 削除・新 Lookup 追加 ────────────────

def phase2_modify_incident_lookups():
    print("\n=== Phase 2: インシデント Lookup 変更 ===")

    # 2-1. 旧 systemuser 関係を削除
    print("  旧 assignee Lookup (systemuser) を削除します...")
    old_rel_schema = f"{PREFIX}_incident_systemuser_assignee"
    r = api_delete(f"RelationshipDefinitions(SchemaName='{old_rel_schema}')")
    if r.status_code in (200, 204):
        print(f"  関係 '{old_rel_schema}' 削除完了")
    elif r.status_code == 404:
        print(f"  関係 '{old_rel_schema}' は存在しない — スキップ")
    time.sleep(15)

    # 2-2. 新 Lookup: incident → geek_assignee
    print("  新 assignee Lookup (geek_assignee) を作成します...")
    def _create_assignee_lookup():
        api_post("RelationshipDefinitions", {
            "@odata.type": "#Microsoft.Dynamics.CRM.OneToManyRelationshipMetadata",
            "SchemaName": f"{PREFIX}_incident_{PREFIX}_assignee",
            "ReferencedEntity": f"{PREFIX}_assignee",
            "ReferencingEntity": f"{PREFIX}_incident",
            "Lookup": {
                "SchemaName": f"{PREFIX}_assigneeid",
                "DisplayName": label_jp("担当者"),
                "RequiredLevel": {"Value": "None"},
            },
        })
        print(f"  Lookup '{PREFIX}_assigneeid' → '{PREFIX}_assignee' 作成完了")

    retry_metadata(_create_assignee_lookup, f"Lookup {PREFIX}_assigneeid")
    time.sleep(10)

    # 2-3. 新 Lookup: incident → geek_incidentstatus
    print("  statusid Lookup (geek_incidentstatus) を作成します...")
    def _create_status_lookup():
        api_post("RelationshipDefinitions", {
            "@odata.type": "#Microsoft.Dynamics.CRM.OneToManyRelationshipMetadata",
            "SchemaName": f"{PREFIX}_incident_{PREFIX}_incidentstatus",
            "ReferencedEntity": f"{PREFIX}_incidentstatus",
            "ReferencingEntity": f"{PREFIX}_incident",
            "Lookup": {
                "SchemaName": f"{PREFIX}_statusid",
                "DisplayName": label_jp("ステータス"),
                "RequiredLevel": {"Value": "None"},
            },
        })
        print(f"  Lookup '{PREFIX}_statusid' → '{PREFIX}_incidentstatus' 作成完了")

    retry_metadata(_create_status_lookup, f"Lookup {PREFIX}_statusid")
    time.sleep(10)


# ── Phase 3: ソリューション追加 ───────────────────────────

def phase3_add_to_solution():
    print("\n=== Phase 3: ソリューション追加 ===")

    for table_logical in [f"{PREFIX}_assignee", f"{PREFIX}_incidentstatus"]:
        try:
            data = api_get(f"EntityDefinitions(LogicalName='{table_logical}')?$select=MetadataId")
            mid = data["MetadataId"]
            add_to_solution(mid, 1)  # 1 = Entity
        except Exception as e:
            print(f"  {table_logical} ソリューション追加エラー: {e}")


# ── Phase 4: デモデータ投入 ───────────────────────────────

def phase4_seed_data():
    print("\n=== Phase 4: デモデータ投入 ===")

    # ステータスマスタ（現行 Choice と同じ4種）
    statuses = [
        {
            f"{PREFIX}_name": "新規",
            f"{PREFIX}_color": "bg-blue-100 text-blue-800 dark:bg-blue-900 dark:text-blue-200",
            f"{PREFIX}_sortorder": 1,
        },
        {
            f"{PREFIX}_name": "対応中",
            f"{PREFIX}_color": "bg-yellow-100 text-yellow-800 dark:bg-yellow-900 dark:text-yellow-200",
            f"{PREFIX}_sortorder": 2,
        },
        {
            f"{PREFIX}_name": "解決済",
            f"{PREFIX}_color": "bg-green-100 text-green-800 dark:bg-green-900 dark:text-green-200",
            f"{PREFIX}_sortorder": 3,
        },
        {
            f"{PREFIX}_name": "クローズ",
            f"{PREFIX}_color": "bg-red-100 text-red-800 dark:bg-red-900 dark:text-red-200",
            f"{PREFIX}_sortorder": 4,
        },
    ]

    for s in statuses:
        try:
            api_post(f"{PREFIX}_incidentstatuses", s)
            print(f"  ステータス '{s[f'{PREFIX}_name']}' 追加完了")
        except Exception as e:
            print(f"  ステータス追加エラー: {e}")

    # 担当者デモデータ
    assignees = [
        {
            f"{PREFIX}_name": "山田 太郎",
            f"{PREFIX}_email": "taro.yamada@example.com",
            f"{PREFIX}_department": "IT部門",
            f"{PREFIX}_phone": "03-1234-5678",
        },
        {
            f"{PREFIX}_name": "鈴木 花子",
            f"{PREFIX}_email": "hanako.suzuki@example.com",
            f"{PREFIX}_department": "インフラ部門",
            f"{PREFIX}_phone": "03-2345-6789",
        },
        {
            f"{PREFIX}_name": "田中 一郎",
            f"{PREFIX}_email": "ichiro.tanaka@example.com",
            f"{PREFIX}_department": "セキュリティ部門",
            f"{PREFIX}_phone": "03-3456-7890",
        },
    ]

    for a in assignees:
        try:
            api_post(f"{PREFIX}_assignees", a)
            print(f"  担当者 '{a[f'{PREFIX}_name']}' 追加完了")
        except Exception as e:
            print(f"  担当者追加エラー: {e}")


# ── メイン ─────────────────────────────────────────────────

def main():
    print("=" * 60)
    print("マスタテーブル追加スクリプト")
    print(f"  環境: {DATAVERSE_URL}")
    print(f"  ソリューション: {SOLUTION_NAME}")
    print(f"  プレフィックス: {PREFIX}")
    print("=" * 60)

    phase1_create_tables()
    phase2_modify_incident_lookups()
    phase3_add_to_solution()
    phase4_seed_data()

    print("\n" + "=" * 60)
    print("完了！次のステップ:")
    print("  1. npx power-apps add-data-source  (geek_assignees と geek_incidentstatuses を追加)")
    print("  2. npm run build && npx power-apps push")
    print("=" * 60)


if __name__ == "__main__":
    main()
