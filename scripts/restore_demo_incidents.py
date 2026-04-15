"""
デモ用インシデント＋コメント復旧スクリプト
既存のカテゴリ・優先度・IT資産を参照してインシデントを再作成する
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import requests
from dotenv import load_dotenv
from auth_helper import get_token as _get_token

load_dotenv()

DATAVERSE_URL = os.environ["DATAVERSE_URL"].rstrip("/")
SOLUTION_NAME = os.environ.get("SOLUTION_NAME", "IncidentManagement")
PREFIX = os.environ.get("PUBLISHER_PREFIX", "geek")


def get_headers():
    return {
        "Authorization": f"Bearer {_get_token()}",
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
        print(f"  ERROR {r.status_code}: {r.text[:500]}")
    r.raise_for_status()
    return r


def lookup_ids(table, name_col):
    """テーブルから全レコードを取得し name→id の辞書を返す"""
    data = api_get(f"{PREFIX}_{table}?$select={PREFIX}_{name_col}")
    result = {}
    for rec in data.get("value", []):
        name = rec.get(f"{PREFIX}_{name_col}", "")
        rid = rec.get(f"{PREFIX}_{table[:-1]}id") or rec.get(f"{PREFIX}_{table.rstrip('s')}id")
        # Dataverse の entityid は tablename + "id" (singular)
        # テーブル名を推測
        for key in rec:
            if key.endswith("id") and key != "@odata.etag" and not key.startswith("_"):
                if len(rec[key]) == 36:  # GUID
                    rid = rec[key]
                    break
        result[name] = rid
    return result


def main():
    print("=== デモインシデント復旧 ===\n")

    # 既存データの ID を取得
    print("カテゴリ検索...")
    cat_data = api_get(f"{PREFIX}_incidentcategories?$select={PREFIX}_name")
    cat_ids = {}
    for r in cat_data["value"]:
        cat_ids[r[f"{PREFIX}_name"]] = r[f"{PREFIX}_incidentcategoryid"]
    print(f"  {len(cat_ids)} 件: {list(cat_ids.keys())}")

    print("優先度検索...")
    pri_data = api_get(f"{PREFIX}_priorities?$select={PREFIX}_name")
    pri_ids = {}
    for r in pri_data["value"]:
        pri_ids[r[f"{PREFIX}_name"]] = r[f"{PREFIX}_priorityid"]
    print(f"  {len(pri_ids)} 件: {list(pri_ids.keys())}")

    print("IT資産検索...")
    asset_data = api_get(f"{PREFIX}_itassets?$select={PREFIX}_name")
    asset_ids = {}
    for r in asset_data["value"]:
        asset_ids[r[f"{PREFIX}_name"]] = r[f"{PREFIX}_itassetid"]
    print(f"  {len(asset_ids)} 件: {list(asset_ids.keys())}")

    # 既存インシデント確認
    existing = api_get(f"{PREFIX}_incidents?$select={PREFIX}_name")
    print(f"\n既存インシデント: {len(existing['value'])} 件")
    if existing["value"]:
        for e in existing["value"]:
            print(f"  - {e.get(f'{PREFIX}_name', '?')}")
        print("  ※既にインシデントが存在します。重複を避ける場合は中断してください。")

    # インシデント作成
    incidents = [
        {
            "name": "営業部PC-001 ブルースクリーン頻発",
            "desc": "営業部の田中さんのPC（AST-2024-001）で起動時にブルースクリーンが発生します。今週に入り3回目です。",
            "status": 100000001,
            "category": "ハードウェア故障",
            "priority": "高",
            "asset": "営業部PC-001",
        },
        {
            "name": "VPN接続不可 — リモートワーク影響",
            "desc": "本日朝からVPN装置経由のリモート接続ができない状態です。リモートワーク社員約30名が影響を受けています。",
            "status": 100000000,
            "category": "ネットワーク障害",
            "priority": "高",
            "asset": "VPN装置",
        },
        {
            "name": "基幹システム ログインエラー",
            "desc": "基幹業務システムに一部ユーザーがログインできません。「認証エラー」と表示されます。",
            "status": 100000002,
            "category": "ソフトウェア不具合",
            "priority": "中",
            "asset": "基幹業務システム",
        },
        {
            "name": "新入社員 アカウント作成依頼",
            "desc": "4月入社の新入社員5名のActive DirectoryアカウントとMicrosoft 365ライセンスの付与をお願いします。",
            "status": 100000003,
            "category": "アカウント/権限",
            "priority": "低",
            "asset": None,
        },
        {
            "name": "会議室Aプリンター 紙詰まり",
            "desc": "会議室AのプリンターでA4用紙が頻繁に紙詰まりを起こします。今日だけで4回発生しています。",
            "status": 100000001,
            "category": "ハードウェア故障",
            "priority": "中",
            "asset": "会議室Aプリンター",
        },
    ]

    print("\nインシデント作成中...")
    inc_ids = []
    for inc in incidents:
        body = {
            f"{PREFIX}_name": inc["name"],
            f"{PREFIX}_description": inc["desc"],
            f"{PREFIX}_status": inc["status"],
        }
        cat = inc.get("category")
        if cat and cat_ids.get(cat):
            body[f"{PREFIX}_categoryid@odata.bind"] = \
                f"/{PREFIX}_incidentcategories({cat_ids[cat]})"
        pri = inc.get("priority")
        if pri and pri_ids.get(pri):
            body[f"{PREFIX}_priorityid@odata.bind"] = \
                f"/{PREFIX}_priorities({pri_ids[pri]})"
        asset = inc.get("asset")
        if asset and asset_ids.get(asset):
            body[f"{PREFIX}_itassetid@odata.bind"] = \
                f"/{PREFIX}_itassets({asset_ids[asset]})"

        r = api_post(f"{PREFIX}_incidents", body)
        inc_id = r.headers.get("OData-EntityId", "").split("(")[-1].rstrip(")")
        inc_ids.append(inc_id)
        print(f"  ✅ {inc['name']}")

    # コメント作成
    comments = [
        (0, "ディスク診断を実施。S.M.A.R.T.エラーを検出しました。SSD交換が必要です。"),
        (0, "Dell サポートに連絡済み。翌営業日にオンサイト対応予定。代替PCを田中さんに貸出済み。"),
        (1, "VPN装置のログを確認中。ファームウェアの自動アップデートが原因の可能性があります。"),
        (1, "ファームウェアをロールバックし、VPN接続が復旧しました。恒久対策のため次回メンテナンス窓口でアップデートを再適用予定。"),
        (2, "認証サーバーの証明書期限切れが原因と判明。証明書を更新し、全ユーザーのログインを確認済み。"),
        (3, "5名分のアカウント作成完了。各ユーザーにパスワード通知済み。ライセンスも割当済みです。"),
        (4, "給紙ローラーの摩耗が原因と思われます。Canonサービスセンターに部品を発注しました。"),
        (4, "到着まで約3営業日。それまでは本社2Fの複合機を使用するよう案内済みです。"),
    ]

    print("\nコメント作成中...")
    for idx, content in comments:
        if idx < len(inc_ids) and inc_ids[idx]:
            body = {
                f"{PREFIX}_name": content[:200],
                f"{PREFIX}_content": content,
                f"{PREFIX}_incidentid@odata.bind": f"/{PREFIX}_incidents({inc_ids[idx]})",
            }
            api_post(f"{PREFIX}_incidentcomments", body)
            print(f"  ✅ [{idx}] {content[:60]}...")

    print(f"\n=== 復旧完了: {len(inc_ids)} 件のインシデント + {len(comments)} 件のコメント ===")


if __name__ == "__main__":
    main()
