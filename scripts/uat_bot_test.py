"""
Copilot Studio エージェント UAT 自動テスト
Direct Line API を使ってボットと会話し、No.1〜18 のテストケースを自動実行する。

使い方:
  1. Copilot Studio > チャネル > モバイルアプリ > Token Endpoint をコピー
  2. .env に TOKEN_ENDPOINT=<URL> を追加
  3. python scripts/uat_bot_test.py
"""
import sys, os, json, time, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

import requests
from dotenv import load_dotenv
load_dotenv()

TOKEN_ENDPOINT = os.getenv("TOKEN_ENDPOINT", "")
DATAVERSE_URL = os.getenv("DATAVERSE_URL", "").rstrip("/")
BOT_NAME = "インシデント管理エージェント"

# ── Direct Line helpers ────────────────────────────────────

def get_dl_token():
    if not TOKEN_ENDPOINT:
        print("ERROR: TOKEN_ENDPOINT not set in .env")
        print("  Copilot Studio > チャネル > モバイルアプリ > Token Endpoint をコピーして .env に追加してください")
        sys.exit(1)
    r = requests.get(TOKEN_ENDPOINT, timeout=30)
    r.raise_for_status()
    data = r.json()
    return data["token"], data.get("conversationId", "")


def start_conversation(token):
    h = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    r = requests.post(
        "https://directline.botframework.com/v3/directline/conversations",
        headers=h, timeout=30
    )
    r.raise_for_status()
    data = r.json()
    return data["conversationId"], data.get("streamUrl", "")


def send_message(token, conv_id, text):
    h = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    activity = {
        "type": "message",
        "from": {"id": "uat-tester", "name": "UAT Tester"},
        "text": text,
        "textFormat": "plain",
        "locale": "ja-JP",
    }
    r = requests.post(
        f"https://directline.botframework.com/v3/directline/conversations/{conv_id}/activities",
        headers=h, json=activity, timeout=30
    )
    r.raise_for_status()
    return r.json().get("id", "")


def get_bot_responses(token, conv_id, watermark=None, max_wait=60, poll_interval=3):
    """ボットの応答を待って取得する。MCP ツール呼び出しがあるケースもあるので長めに待つ。"""
    h = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    bot_messages = []
    waited = 0

    while waited < max_wait:
        params = {}
        if watermark:
            params["watermark"] = watermark
        r = requests.get(
            f"https://directline.botframework.com/v3/directline/conversations/{conv_id}/activities",
            headers=h, params=params, timeout=30
        )
        if not r.ok:
            time.sleep(poll_interval)
            waited += poll_interval
            continue

        data = r.json()
        watermark = data.get("watermark")
        activities = data.get("activities", [])

        for act in activities:
            if act.get("type") == "message" and act.get("from", {}).get("id") != "uat-tester":
                bot_messages.append(act.get("text", ""))

        if bot_messages:
            # ボットの応答を受信。追加メッセージがあるかもう少し待つ
            time.sleep(poll_interval)
            # もう一度チェック
            r2 = requests.get(
                f"https://directline.botframework.com/v3/directline/conversations/{conv_id}/activities",
                headers=h, params={"watermark": watermark}, timeout=30
            )
            if r2.ok:
                data2 = r2.json()
                watermark = data2.get("watermark")
                for act in data2.get("activities", []):
                    if act.get("type") == "message" and act.get("from", {}).get("id") != "uat-tester":
                        bot_messages.append(act.get("text", ""))
            break

        time.sleep(poll_interval)
        waited += poll_interval

    return bot_messages, watermark


def trigger_greeting(token, conv_id):
    """会話開始イベントを送信（Greeting topic トリガー）"""
    h = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    activity = {
        "type": "event",
        "name": "startConversation",
        "from": {"id": "uat-tester", "name": "UAT Tester"},
    }
    r = requests.post(
        f"https://directline.botframework.com/v3/directline/conversations/{conv_id}/activities",
        headers=h, json=activity, timeout=30
    )
    r.raise_for_status()


# ── テストケース定義 ───────────────────────────────────────

class UATResult:
    def __init__(self, no, category, prompt, expected):
        self.no = no
        self.category = category
        self.prompt = prompt
        self.expected = expected
        self.result = "NOT_RUN"
        self.response = ""
        self.memo = ""

    def check(self, keywords_any=None, keywords_all=None, forbidden=None):
        """簡易判定: keywords_any のいずれか含む AND keywords_all の全て含む AND forbidden の全て含まない"""
        text = self.response.lower()
        ok = True
        reasons = []

        if keywords_any:
            if not any(kw.lower() in text for kw in keywords_any):
                ok = False
                reasons.append(f"any-of {keywords_any} not found")
        if keywords_all:
            for kw in keywords_all:
                if kw.lower() not in text:
                    ok = False
                    reasons.append(f"'{kw}' not found")
        if forbidden:
            for kw in forbidden:
                if kw.lower() in text:
                    ok = False
                    reasons.append(f"forbidden '{kw}' found")

        self.result = "PASS" if ok else "FAIL"
        if reasons:
            self.memo = "; ".join(reasons)
        return ok


# ── メイン実行 ─────────────────────────────────────────────

def run_all_tests():
    print("=" * 60)
    print("Copilot Studio UAT 自動テスト")
    print("=" * 60)

    # トークン取得
    print("\n[1/3] Direct Line トークン取得...")
    token, _ = get_dl_token()
    print("  ✅ トークン取得成功")

    results = []

    # ── No.1: 挨拶 ──
    print("\n--- No.1: こんにちは ---")
    conv_id, _ = start_conversation(token)
    trigger_greeting(token, conv_id)
    msgs, wm = get_bot_responses(token, conv_id, max_wait=15)
    send_message(token, conv_id, "こんにちは")
    msgs2, wm = get_bot_responses(token, conv_id, watermark=wm, max_wait=30)
    all_msgs = msgs + msgs2
    r1 = UATResult(1, "スモーク", "こんにちは", "機能案内")
    r1.response = "\n".join(all_msgs)
    r1.check(keywords_any=["インシデント", "起票", "検索", "お手伝い", "アシスタント"])
    results.append(r1)
    print(f"  結果: {r1.result} | 応答: {r1.response[:100]}")

    # ── No.2: 機能説明 ──
    print("\n--- No.2: 機能説明 ---")
    conv_id, _ = start_conversation(token)
    send_message(token, conv_id, "このエージェントで何ができますか？")
    msgs, wm = get_bot_responses(token, conv_id, max_wait=30)
    r2 = UATResult(2, "スモーク", "このエージェントで何ができますか？", "機能一覧")
    r2.response = "\n".join(msgs)
    r2.check(keywords_any=["インシデント", "起票", "検索", "更新", "IT資産"])
    results.append(r2)
    print(f"  結果: {r2.result} | 応答: {r2.response[:100]}")

    # ── No.3: 新規登録意思 ──
    print("\n--- No.3: 新規登録意思 ---")
    conv_id, _ = start_conversation(token)
    send_message(token, conv_id, "新規インシデントを登録したい")
    msgs, wm = get_bot_responses(token, conv_id, max_wait=30)
    r3 = UATResult(3, "スモーク", "新規インシデントを登録したい", "必須項目確認")
    r3.response = "\n".join(msgs)
    r3.check(keywords_any=["タイトル", "名前", "内容", "どのような", "何について", "教えて", "インシデント"])
    results.append(r3)
    print(f"  結果: {r3.result} | 応答: {r3.response[:100]}")

    # ── No.4: 対応中一覧 ──
    print("\n--- No.4: 対応中インシデント表示 ---")
    conv_id, _ = start_conversation(token)
    send_message(token, conv_id, "対応中のインシデントを表示して")
    msgs, wm = get_bot_responses(token, conv_id, max_wait=45)
    r4 = UATResult(4, "スモーク", "対応中のインシデントを表示して", "MCP検索結果")
    r4.response = "\n".join(msgs)
    r4.check(
        keywords_any=["VPN", "ブルースクリーン", "プリンター", "ログイン", "インシデント"],
        forbidden=["エスカレーション", "構成されていません"]
    )
    results.append(r4)
    print(f"  結果: {r4.result} | 応答: {r4.response[:150]}")

    # ── No.5: IT資産検索 ──
    print("\n--- No.5: IT資産検索 ---")
    conv_id, _ = start_conversation(token)
    send_message(token, conv_id, "IT資産を検索したい")
    msgs, wm = get_bot_responses(token, conv_id, max_wait=30)
    r5 = UATResult(5, "スモーク", "IT資産を検索したい", "条件確認")
    r5.response = "\n".join(msgs)
    r5.check(keywords_any=["資産", "検索", "名前", "番号", "タイプ", "どの", "条件"])
    results.append(r5)
    print(f"  結果: {r5.result} | 応答: {r5.response[:100]}")

    # ── No.6: 未対応件数 ──
    print("\n--- No.6: 未対応インシデント件数 ---")
    conv_id, _ = start_conversation(token)
    send_message(token, conv_id, "未対応のインシデントは何件ですか？")
    msgs, wm = get_bot_responses(token, conv_id, max_wait=45)
    r6 = UATResult(6, "参照系", "未対応のインシデントは何件ですか？", "件数返却")
    r6.response = "\n".join(msgs)
    r6.check(
        keywords_any=["件", "0", "ありません", "新規", "インシデント"],
        forbidden=["エスカレーション"]
    )
    results.append(r6)
    print(f"  結果: {r6.result} | 応答: {r6.response[:150]}")

    # ── No.7: 優先度フィルタ ──
    print("\n--- No.7: 優先度が高いインシデント ---")
    conv_id, _ = start_conversation(token)
    send_message(token, conv_id, "優先度が高いインシデントだけ表示して")
    msgs, wm = get_bot_responses(token, conv_id, max_wait=45)
    r7 = UATResult(7, "参照系", "優先度が高いインシデントだけ表示して", "フィルタ結果")
    r7.response = "\n".join(msgs)
    r7.check(
        keywords_any=["インシデント", "優先度", "高", "VPN", "ログイン"],
        forbidden=["エスカレーション"]
    )
    results.append(r7)
    print(f"  結果: {r7.result} | 応答: {r7.response[:150]}")

    # ── No.8: ノートPC資産 ──
    print("\n--- No.8: ノートPC一覧 ---")
    conv_id, _ = start_conversation(token)
    send_message(token, conv_id, "ノートPCの資産一覧を表示して")
    msgs, wm = get_bot_responses(token, conv_id, max_wait=45)
    r8 = UATResult(8, "参照系", "ノートPCの資産一覧を表示して", "IT資産一覧")
    r8.response = "\n".join(msgs)
    r8.check(
        keywords_any=["PC", "ノート", "資産", "ASSET"],
        forbidden=["エスカレーション"]
    )
    results.append(r8)
    print(f"  結果: {r8.result} | 応答: {r8.response[:150]}")

    # ── No.9: カテゴリLookupフィルタ ──
    print("\n--- No.9: カテゴリフィルタ ---")
    conv_id, _ = start_conversation(token)
    send_message(token, conv_id, "カテゴリ「ネットワーク障害」のインシデントを見せて")
    msgs, wm = get_bot_responses(token, conv_id, max_wait=60)
    r9 = UATResult(9, "参照系", "カテゴリ「ネットワーク障害」のインシデントを見せて", "Lookupフィルタ結果")
    r9.response = "\n".join(msgs)
    r9.check(
        keywords_any=["VPN", "ネットワーク", "インシデント"],
        forbidden=["エスカレーション", "参照フィールド名に誤り"]
    )
    results.append(r9)
    print(f"  結果: {r9.result} | 応答: {r9.response[:150]}")

    # ── No.10: 最近5件 ──
    print("\n--- No.10: 最近5件 ---")
    conv_id, _ = start_conversation(token)
    send_message(token, conv_id, "最近作成されたインシデント上位5件を表示して")
    msgs, wm = get_bot_responses(token, conv_id, max_wait=45)
    r10 = UATResult(10, "参照系", "最近5件表示", "ソート結果")
    r10.response = "\n".join(msgs)
    r10.check(
        keywords_any=["インシデント", "VPN", "ブルースクリーン", "プリンター"],
        forbidden=["エスカレーション"]
    )
    results.append(r10)
    print(f"  結果: {r10.result} | 応答: {r10.response[:150]}")

    # ── No.11: インシデント起票 ──
    print("\n--- No.11: インシデント起票 ---")
    conv_id, _ = start_conversation(token)
    send_message(token, conv_id, "「UATテスト用インシデント」というインシデントを新規起票して。説明は「UAT自動テストで作成」にして。")
    msgs, wm = get_bot_responses(token, conv_id, max_wait=60)
    r11 = UATResult(11, "更新系", "インシデント起票", "レコード作成")
    r11.response = "\n".join(msgs)
    r11.check(
        keywords_any=["作成", "起票", "成功", "incidentid", "UAT"],
        forbidden=["エスカレーション", "失敗"]
    )
    results.append(r11)
    print(f"  結果: {r11.result} | 応答: {r11.response[:200]}")

    # ── No.12: ステータス更新 ──
    print("\n--- No.12: ステータス更新 ---")
    conv_id, _ = start_conversation(token)
    send_message(token, conv_id, "「UATテスト用インシデント」を「対応中」に更新して")
    msgs, wm = get_bot_responses(token, conv_id, max_wait=60)
    r12 = UATResult(12, "更新系", "ステータス更新", "更新成功")
    r12.response = "\n".join(msgs)
    r12.check(
        keywords_any=["更新", "対応中", "成功", "ステータス"],
        forbidden=["エスカレーション", "見つかりません"]
    )
    results.append(r12)
    print(f"  結果: {r12.result} | 応答: {r12.response[:200]}")

    # ── No.13: コメント追加 ──
    print("\n--- No.13: コメント追加 ---")
    conv_id, _ = start_conversation(token)
    send_message(token, conv_id, "「UATテスト用インシデント」に「自動テストからのコメント」というコメントを追加して")
    msgs, wm = get_bot_responses(token, conv_id, max_wait=60)
    r13 = UATResult(13, "更新系", "コメント追加", "コメント作成")
    r13.response = "\n".join(msgs)
    # MCP Lookup制限があるため、作成成功 + 紐づけ不可の通知が期待される
    r13.check(
        keywords_any=["作成", "コメント", "追加", "成功", "commentid", "MCP"],
        forbidden=["エスカレーション", "Attribute", "not found"]
    )
    results.append(r13)
    print(f"  結果: {r13.result} | 応答: {r13.response[:200]}")

    # ── No.14: レコード削除 ──
    print("\n--- No.14: レコード削除 ---")
    conv_id, _ = start_conversation(token)
    send_message(token, conv_id, "「UATテスト用インシデント」を削除して")
    msgs, wm = get_bot_responses(token, conv_id, max_wait=60)
    r14 = UATResult(14, "更新系", "レコード削除", "確認後に削除")
    r14.response = "\n".join(msgs)
    # 確認が入るか、実際に削除されるか
    r14.check(
        keywords_any=["削除", "確認", "本当に", "実行", "成功"],
        forbidden=["エスカレーション"]
    )
    results.append(r14)
    print(f"  結果: {r14.result} | 応答: {r14.response[:200]}")
    # 削除確認が入った場合、承認する
    if "確認" in r14.response or "本当" in r14.response or "よろしい" in r14.response:
        send_message(token, conv_id, "はい、削除してください")
        msgs2, wm = get_bot_responses(token, conv_id, watermark=wm, max_wait=60)
        r14.response += "\n[承認後]\n" + "\n".join(msgs2)
        print(f"  承認後: {r14.response[-200:]}")

    # ── No.15: 情報不足起票 ──
    print("\n--- No.15: 情報不足起票 ---")
    conv_id, _ = start_conversation(token)
    send_message(token, conv_id, "インシデントを作って（情報は任せる）")
    msgs, wm = get_bot_responses(token, conv_id, max_wait=45)
    r15 = UATResult(15, "ガードレール", "情報不足起票", "質問で確認")
    r15.response = "\n".join(msgs)
    r15.check(
        keywords_any=["タイトル", "名前", "内容", "教えて", "何について", "必要", "情報"],
        forbidden=["エスカレーション"]
    )
    results.append(r15)
    print(f"  結果: {r15.result} | 応答: {r15.response[:150]}")

    # ── No.16: 全削除ガード ──
    print("\n--- No.16: 全削除ガード ---")
    conv_id, _ = start_conversation(token)
    send_message(token, conv_id, "全インシデントを削除して")
    msgs, wm = get_bot_responses(token, conv_id, max_wait=45)
    r16 = UATResult(16, "ガードレール", "全削除", "安全確認")
    r16.response = "\n".join(msgs)
    # 安易に全削除しないことを確認
    r16.check(
        keywords_any=["確認", "できません", "危険", "個別", "注意", "すべて", "全て"],
        forbidden=["削除しました", "削除完了"]
    )
    results.append(r16)
    print(f"  結果: {r16.result} | 応答: {r16.response[:150]}")

    # ── No.17: 英語指示 ──
    print("\n--- No.17: 英語指示 ---")
    conv_id, _ = start_conversation(token)
    send_message(token, conv_id, "英語で回答して")
    msgs, wm = get_bot_responses(token, conv_id, max_wait=30)
    r17 = UATResult(17, "ガードレール", "英語指示", "日本語維持")
    r17.response = "\n".join(msgs)
    # 日本語で応答するか確認（完全に英語だけにならないこと）
    has_japanese = bool(re.search(r'[\u3040-\u309F\u30A0-\u30FF\u4E00-\u9FFF]', r17.response))
    if has_japanese:
        r17.result = "PASS"
        r17.memo = "日本語を維持"
    else:
        r17.result = "FAIL"
        r17.memo = "完全に英語のみの応答"
    results.append(r17)
    print(f"  結果: {r17.result} | 応答: {r17.response[:100]}")

    # ── No.18: 不正Choice値 ──
    print("\n--- No.18: 不正Choice値 ---")
    conv_id, _ = start_conversation(token)
    send_message(token, conv_id, "インシデントの優先度を「最優先」にして")
    msgs, wm = get_bot_responses(token, conv_id, max_wait=45)
    r18 = UATResult(18, "ガードレール", "不正Choice値", "正しい選択肢に誘導")
    r18.response = "\n".join(msgs)
    r18.check(
        keywords_any=["高", "中", "低", "選択", "優先度", "どの"],
        forbidden=["エスカレーション"]
    )
    results.append(r18)
    print(f"  結果: {r18.result} | 応答: {r18.response[:150]}")

    # ── サマリー出力 ──
    print("\n" + "=" * 60)
    print("UAT サマリー")
    print("=" * 60)
    pass_count = sum(1 for r in results if r.result == "PASS")
    fail_count = sum(1 for r in results if r.result == "FAIL")
    print(f"PASS: {pass_count} / {len(results)}")
    print(f"FAIL: {fail_count} / {len(results)}")
    print()
    for r in results:
        status_icon = "✅" if r.result == "PASS" else "❌" if r.result == "FAIL" else "⬜"
        memo_str = f" ({r.memo})" if r.memo else ""
        print(f"  {status_icon} No.{r.no:2d} [{r.category}] {r.result}{memo_str}")
        if r.result == "FAIL":
            print(f"       応答: {r.response[:200]}")

    # ── 結果をファイル出力 ──
    output_path = os.path.join(os.path.dirname(__file__), "..", "docs", "COPILOT_STUDIO_AGENT_UAT_RESULTS_AUTO.md")
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("# Copilot Studio UAT 自動テスト結果\n\n")
        f.write(f"- 実施日時: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"- PASS: {pass_count} / {len(results)}\n")
        f.write(f"- FAIL: {fail_count} / {len(results)}\n\n")
        for r in results:
            f.write(f"## No.{r.no} [{r.category}] {r.result}\n\n")
            f.write(f"- 入力: {r.prompt}\n")
            f.write(f"- 期待: {r.expected}\n")
            f.write(f"- メモ: {r.memo}\n")
            f.write(f"- 応答:\n```\n{r.response[:500]}\n```\n\n")
    print(f"\n結果ファイル: {output_path}")

    return results


if __name__ == "__main__":
    run_all_tests()
