---
name: copilot-studio-agent
description: "Copilot Studio エージェントを生成オーケストレーションモードで構築・設定する。Use when: Copilot Studio, エージェント作成, Bot, 生成オーケストレーション, Instructions, 指示, ナレッジ, MCP Server, PvaPublish, ボット設定, エージェント公開"
---

# Copilot Studio エージェント構築スキル

Copilot Studio エージェントを **生成オーケストレーション（Generative Orchestration）モード一択** で構築する。
トピックベース開発は行わない。

## 前提: 設計フェーズ完了後に構築に入る（必須）

**エージェントを構築する前に、エージェント設計をユーザーに提示し承認を得ていること。**

設計提示時に含める内容:

| 項目                     | 内容                                                                          |
| ------------------------ | ----------------------------------------------------------------------------- |
| エージェント名・説明     | 名前と役割の説明                                                              |
| Instructions             | 指示テキストの全文案                                                          |
| 推奨プロンプト           | 3〜5 個のタイトル＋プロンプト文（GPT コンポーネントの conversationStarters）  |
| 会話の開始のメッセージ   | エージェントに合った挨拶テキスト（ConversationStart トピックの SendActivity） |
| 会話の開始のクイック返信 | 3〜5 個のクイック返信テキスト（ConversationStart トピックの quickReplies）    |
| ナレッジ                 | データソース（Dataverse テーブル / SharePoint / ファイル等）                  |
| ツール                   | MCP Server の接続先・用途                                                     |
| チャネル公開設定         | 簡単な説明・詳細な説明・背景色・開発者名（デフォルト値を提案）                |

```
フロー: 設計提示 → ユーザー承認 → アイコン画像提案 → ユーザー選択 → UI で Bot 作成 → スクリプトで設定適用
```

## アイコン画像提案（設計承認後・構築前）

エージェント設計が承認されたら、**Bot 作成前にアイコン画像を提案**する。

### 提案方法

1. エージェントの目的・役割に合ったアイコンを **3〜4 パターン** テキストで提案
2. 各パターンに簡単な説明を付けて提示
3. ユーザーに選択してもらう
4. **選択されたパターンの SVG を生成 → Base64 → `bots.iconbase64` に API で登録**

### アイコン設計ガイドライン

- **サイズ**: 240x240px（`viewBox="0 0 240 240"`）
- **形式**: SVG（`data:image/svg+xml;base64,...` 形式で登録）
- **スタイル**: シンプルで視認性の高いデザイン。フラット or モダン
- **背景**: 角丸正方形（`rx="48" ry="48"`）。ブランドカラー推奨
- **モチーフ**: エージェントの目的を象徴するアイコン（例: インシデント管理 → 盾・ライトニング・レンチ）
- **バリエーション例**:
  - パターン A: 目的を象徴するアイコン + 企業カラー背景
  - パターン B: ロボット / AI エージェント風 + グラデーション
  - パターン C: ミニマル・モノライン + モダン
  - パターン D: キャラクター風 / 親しみやすいデザイン

### アイコン登録方法（PNG Base64 → API）

Teams チャネルは SVG を受け付けない。**PNG 形式**で登録する必要がある。

#### Teams アイコン要件

- **iconbase64**: `data:` prefix なしの生 Base64 PNG（任意サイズ）
- **colorIcon**: 192x192 PNG, < 100KB
- **outlineIcon**: 32x32 PNG, 白い透明背景
- 参照: https://learn.microsoft.com/en-us/microsoftteams/platform/concepts/build-and-test/apps-package#app-icons

#### PNG 生成（Pillow）

```python
from PIL import Image, ImageDraw
import io, base64

def draw_icon(size, transparent_bg=False, outline_only=False):
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    if not transparent_bg:
        draw.rounded_rectangle([0, 0, size-1, size-1], radius=int(size*0.2), fill=(30, 41, 59, 255))
    # ... シールド＋ライトニング等を描画 ...
    return img

# 3 サイズ生成
icon_main = draw_icon(240)                                    # iconbase64 用
icon_color = draw_icon(192)                                   # colorIcon 用
icon_outline = draw_icon(32, transparent_bg=True, outline_only=True)  # outlineIcon 用

def to_base64(img):
    buf = io.BytesIO()
    img.save(buf, format='PNG', optimize=True)
    return base64.b64encode(buf.getvalue()).decode('ascii')
```

#### API 登録

```python
# ★ iconbase64 は data: prefix なしの生 Base64 PNG
icon_b64 = to_base64(icon_main)

# ★ bots PATCH には name フィールドが必須
bot_info = api_get(f"bots({bot_id})?$select=name")
api_patch(f"bots({bot_id})", {"name": bot_info["name"], "iconbase64": icon_b64})

# Teams マニフェストの colorIcon / outlineIcon を専用サイズで設定
ami = json.loads(bot_data.get("applicationmanifestinformation", "{}") or "{}")
ami.setdefault("teams", {})["colorIcon"] = to_base64(icon_color)    # 192x192
ami["teams"]["outlineIcon"] = to_base64(icon_outline)                # 32x32
api_patch(f"bots({bot_id})", {"name": bot_info["name"], "applicationmanifestinformation": json.dumps(ami)})
```

```
❌ SVG で登録 → Teams チャネルのアイコンが表示されない
❌ data:image/svg+xml;base64,... 形式 → Teams が受け付けない
❌ colorIcon と outlineIcon を同じ画像で登録 → outlineIcon は 32x32 白い透明背景が必要
❌ bots PATCH で name を省略 → "Empty or null bot name" エラー (0x80040265)
✅ PNG 形式で 3 サイズ生成（240, 192, 32）
✅ data: prefix なしの生 Base64 PNG で登録
✅ outlineIcon は白い透明背景の 32x32 PNG
✅ PATCH 時は必ず name フィールドを含める
```

## 大前提: 一つのソリューション内に開発

Dataverse テーブル・Code Apps・Power Automate フロー・Copilot Studio エージェントは **すべて同一のソリューション内** に含める。

```
SOLUTION_NAME={SOLUTION_NAME}      ← .env で定義。全フェーズで同じ値を使用
PUBLISHER_PREFIX={PREFIX}           ← ソリューション発行者の prefix
```

- API ヘッダーに `MSCRM.SolutionName: {SOLUTION_NAME}` を付けることでソリューション内に作成

> **認証**: Python スクリプトの認証は `power-platform-standard` スキルに記載の `scripts/auth_helper.py` を使用。
> `from auth_helper import get_token, get_session, api_get, api_post, api_patch` で利用する。

- Bot 作成時（Copilot Studio UI）は「エージェント設定」でソリューションを明示的に選択
- ソリューション外で作成したコンポーネントはリリース管理・環境間移行ができない

## 絶対遵守ルール（検証済み教訓）

### Bot 作成は API 不可 → Copilot Studio UI 必須

```
❌ Dataverse bots テーブルへの直接 INSERT
   → PVA Bot Management Service にプロビジョニングされない
   → Copilot Studio UI で「エージェントの作成中に問題が発生しました」エラー
   → botroutinginfo が 404 になる

✅ Copilot Studio UI で手動作成 → API で設定変更のみ
```

### GPT コンポーネント（componenttype=15）の扱い

1. **UI が作成したコンポーネントを特定して更新する**
   - `bots(id)?$select=configuration` → `configuration.gPTSettings.defaultSchemaName` で UI コンポーネントの schemaname を取得
   - API で新しい GPT コンポーネントを INSERT すると UI と API で別々のコンポーネントが存在し、UI は自分のコンポーネントしか読まない

2. **configuration を PATCH する際は既存値をディープマージする**
   - `configuration` を丸ごと上書きすると `gPTSettings.defaultSchemaName` やモデル設定が消える
   - 必ず GET → ディープマージ → PATCH
   - `optInUseLatestModels` は明示的に `False` を設定 — `True` だと UI で選択した基盤モデル（Claude Sonnet 等）が GPT に強制変更される
   - `aISettings` も丸ごと上書きせずディープマージで既存のモデル選択を保持

3. **余分な GPT コンポーネントは削除する**
   - `componenttype eq 15` で全取得 → `defaultSchemaName` と一致するものを UI コンポーネントとして特定 → それ以外を削除

### 指示（Instructions）の YAML 形式 — PVA ダブル改行フォーマット

PVA パーサーは標準 YAML のシングル改行 (`\n`) を**構造行**として認識しない。
YAML の**構造行**（kind, displayName, conversationStarters 等）はダブル改行 (`\n\n`) で区切る必要がある。
ただし `instructions: |-` ブロック内のテキストはシングル改行で記述する。

```python
# ✅ 正しい構築方法
def _build_gpt_yaml():
    # instructions ブロック（シングル改行）
    inst_block = "\n".join(f"  {line}" for line in GPT_INSTRUCTIONS.splitlines())

    # conversationStarters（ダブル改行）
    starter_lines = []
    for p in PREFERRED_PROMPTS:
        starter_lines.append(f"  - title: {p['title']}")
        starter_lines.append(f"    text: {p['text']}")
    starters_block = "\n\n".join(starter_lines)

    return (
        "kind: GptComponentMetadata\n\n"
        f"displayName: {BOT_NAME}\n\n"
        f"instructions: |-\n{inst_block}\n\n"
        f"conversationStarters:\n\n{starters_block}\n\n"
    )
```

```
❌ yaml.dump() → PVA パーサーと非互換
❌ 全行シングル改行 → conversationStarters / quickReplies が UI に反映されない
❌ 全行ダブル改行 → instructions テキストが空行だらけになる
❌ conversationStarters の title/text をダブルクォートで囲む → PVA に反映されない
✅ 構造行はダブル改行、instructions ブロック内はシングル改行
✅ conversationStarters の title/text はクォートなし
✅ displayName キーを含める（UI が表示に使用）
```

### ConversationStart トピックの YAML 形式

ConversationStart トピック（componenttype=9）も同じダブル改行フォーマット。

```python
lines = []
lines.append("kind: AdaptiveDialog")
lines.append("beginDialog:")
lines.append("  kind: OnConversationStart")
lines.append("  id: main")
lines.append("  actions:")
lines.append("    - kind: SendActivity")
lines.append(f"      id: {send_id}")
lines.append("      activity:")
lines.append("        text:")
lines.append(f"          - {greeting_text}")  # クォートなし
lines.append("        speak:")
lines.append(f'          - "{greeting_text}"')
lines.append("        quickReplies:")
for qr in QUICK_REPLIES:
    lines.append(f"          - kind: MessageBack")
    lines.append(f"            text: {qr}")
# ダブル改行で結合
new_data = "\n\n".join(lines) + "\n\n"
```

```
❌ シングル改行 → 送信ノードが消え、quickReplies が UI に反映されない
❌ 挨拶テキストに生改行 \n を含める → YAML が壊れる（スペースに置換する）
✅ 全行ダブル改行で結合
✅ actions 配下は 4 スペースインデント
```

### 基盤モデル選択の保持（aISettings）

PVA は GPT コンポーネントの `data` YAML 末尾に基盤モデル情報を格納する:

```yaml
aISettings:
  model:
    modelNameHint: Sonnet46
```

GPT コンポーネントの `data` を上書きすると、この `aISettings` セクションが消えて
デフォルトモデル（GPT 4.1）に戻る。

```python
# ✅ 更新前に既存データから aISettings セクションを抽出 → 新 YAML の末尾に付加
existing_data = ui_comp.get("data", "")
ai_idx = existing_data.find("\naISettings:")
if ai_idx < 0:
    ai_idx = existing_data.find("aISettings:")
if ai_idx >= 0:
    ai_settings_section = existing_data[ai_idx:].rstrip()
    final_yaml = new_yaml.rstrip("\n") + "\n\n" + ai_settings_section + "\n\n"
```

```
❌ GPT data を丸ごと上書き → 基盤モデルがデフォルトに戻る
✅ 更新前に aISettings セクションを抽出して保持
✅ 初回デプロイ後にユーザーが UI でモデルを設定 → 2 回目以降のデプロイで保持される
```

### 説明（Description）の保存場所

```
❌ YAML 内の description キー → UI が読まない
❌ bot エンティティの description プロパティ → 存在しない
✅ botcomponents テーブルの description カラム

注意: data PATCH の非同期処理が description を上書きする
→ 対策: publish 後に description を別途 PATCH する
```

## 構築手順

### Step 0: Copilot Studio UI での Bot 作成（ユーザー手動）

ユーザーに依頼する際は、ソリューションの **スキーマ名（`SOLUTION_NAME`）** と **表示名** の両方を伝える。
Copilot Studio UI のドロップダウンには表示名が表示されるため、スキーマ名だけではユーザーが特定できない。

**⚠️ プロビジョニング完了を待つこと（重要）**

Bot を「作成」した直後は Dataverse に `bots` レコードが即座に作成されるが、
**デフォルトトピック・GPT コンポーネント等は PVA Bot Management Service が非同期でプロビジョニング**する。
Bot ID URL をコピーしてすぐにスクリプトを実行すると、カスタムトピック削除が 0 件になる。

ユーザーには以下を案内する:

```
1. Copilot Studio UI でエージェントを作成
2. ★ 作成後、Copilot Studio UI でエージェントが完全にロードされるまで待つ
   （トピック一覧・概要ページが表示されるまで）
3. ブラウザ URL を .env に貼り付け
4. python scripts/deploy_agent.py を実行
```

```
1. https://copilotstudio.microsoft.com/ にアクセス
2. 「+ 作成」をクリック
3. エージェント名を入力
4. ★「エージェント設定 (オプション)」を展開:
   - 言語: 日本語 (日本)
   - ソリューション: 「{SOLUTION_DISPLAY_NAME}」を選択
     （スキーマ名: {SOLUTION_NAME}、表示名: {SOLUTION_DISPLAY_NAME}）
   - スキーマ名: {prefix}_agent_name
5. 「作成」をクリック
6. ★ エージェントが完全にロードされるまで待つ（トピック一覧が表示されるまで）
7. ブラウザ URL を .env に貼り付け:
   BOT_ID=https://copilotstudio.../bots/xxxxxxxx-xxxx-.../overview
```

> **教訓**: UI のドロップダウンにはソリューションの「表示名」が表示される。スキーマ名だけ伝えるとユーザーがどれを選ぶか迷う。必ず「表示名: ○○○（スキーマ名: △△△）」の形式で伝える。

### Step 1: Bot 検索

- `.env` の `BOT_ID` から取得（URL でも GUID でも可）
- URL の場合: `/bots/([0-9a-f-]{36})` で抽出
- なければ `bots` テーブルを `name` で検索

### Step 1.5: プロビジョニング完了待ち（スクリプト内で自動）

```python
# Bot 作成後、デフォルトトピック・GPT コンポーネントが非同期プロビジョニングされる
# トピック（componenttype=1）または GPT コンポーネント（componenttype=15）が
# 出現するまで最大 120 秒リトライする
# → 0 件のままトピック削除に進むことを防止
```

### Step 2: カスタムトピック削除（システムトピック保護）

**削除対象**: ユーザー作成のカスタムトピック（あいさつ、ありがとう、お問い合わせありがとう、最初からやり直す等）
**保護対象**: システムトピック（ConversationStart, Escalate, Fallback, OnError, Search, Signin 等）と MCP Server アクション

```python
# 保護対象の schemaname パターン
PROTECTED_TOPIC_PATTERNS = [
    "ConversationStart", "Escalate", "Fallback", "OnError",
    "EndofConversation", "MultipleTopicsMatched", "Search",
    "Signin", "ResetConversation",
]

# componenttype=1 と 9 の両方を取得
topics = api_get("botcomponents",
    {"$filter": f"_parentbotid_value eq '{bot_id}' and (componenttype eq 1 or componenttype eq 9)",
     "$select": "botcomponentid,name,schemaname,componenttype"})
for topic in topics["value"]:
    schema = topic.get("schemaname", "")
    # システムトピック・アクションは保護
    if any(p in schema for p in PROTECTED_TOPIC_PATTERNS):
        continue
    if ".action." in schema:
        continue
    api_delete(f"botcomponents({topic['botcomponentid']})")
```

```
❌ system_ プレフィックスだけで判定 → ConversationStart 等が削除されるリスク
❌ componenttype=1 だけを対象 → プロビジョニング時のトピックタイプが変わる可能性
✅ schemaname パターンでシステムトピックを明示的に保護
✅ .action. を含む MCP Server アクションも保護
```

### Step 3: 生成オーケストレーション有効化

**⚠️ 基盤モデル（Claude / GPT 等）を変更しないこと（重要）**

```python
# 既存 configuration を読み込み → ディープマージで既存設定を保持
bot_data = api_get(f"bots({bot_id})?$select=configuration")
existing_config = json.loads(bot_data.get("configuration", "{}") or "{}")

# ★ 必要最小限のオーバーライドのみ指定
overrides = {
    "$kind": "BotConfiguration",
    "settings": {"GenerativeActionsEnabled": True},
    "aISettings": {
        "$kind": "AISettings",
        "useModelKnowledge": True,
        "isFileAnalysisEnabled": True,
        "isSemanticSearchEnabled": True,
        "optInUseLatestModels": False,  # ★ 明示的に False — True だと基盤モデルが GPT に強制変更される
    },
    "recognizer": {"$kind": "GenerativeAIRecognizer"},
}

# ★ ディープマージ: 既存の gPTSettings・モデル選択・その他 UI 設定を全て保持
merged = _deep_merge(existing_config, overrides)

api_patch(f"bots({bot_id})", {"configuration": json.dumps(merged)})
```

```
❌ optInUseLatestModels: True → UI で選択した基盤モデル（Claude 等）が GPT に強制変更される
❌ aISettings を丸ごと上書き → モデル設定が消える
❌ gPTSettings だけ保持して他の既存キーを落とす → 設定が欠損
✅ ディープマージで既存 configuration を保持し、必要な設定のみ追加・更新
✅ optInUseLatestModels は明示的に False — UI で選択した基盤モデルを維持
✅ 既存 config に True が残っていても False で上書きする
```

### Step 4: 指示（Instructions）設定

```python
# UI コンポーネント特定 → defaultSchemaName で照合
default_schema = saved_config.get("gPTSettings", {}).get("defaultSchemaName", "")

existing = api_get("botcomponents",
    {"$filter": f"_parentbotid_value eq '{bot_id}' and componenttype eq 15",
     "$select": "botcomponentid,name,schemaname,data"})

# defaultSchemaName と一致 → UI コンポーネント、それ以外 → 削除対象
# フォールバック: defaultSchemaName がなければ最初のものを使う
# 更新: api_patch("botcomponents(comp_id)", {"data": GPT_YAML})
```

### Step 4.5: 会話の開始設定（メッセージ + クイック返信）

**⚠️ yaml.dump() / yaml.safe_load() → yaml.dump() のパイプラインは使用禁止（最重要）**

```
❌ yaml.safe_load() → 値を変更 → yaml.dump() で書き戻す
   → yaml.dump() が PVA パーサーと非互換な YAML を出力する
   → 改行入り文字列が single-quoted multiline になり UI が認識しない
   → quickReplies が消える / 会話の開始メッセージが空になる

✅ ConversationStart YAML は全体を手動で文字列構築する
   → 既存の SendActivity ID のみ正規表現で抽出して再利用
   → YAML テンプレートに変数を埋め込んで生成
```

```python
import re

# ConversationStart トピック（componenttype=9）を検索
result = api_get("botcomponents", {
    "$filter": f"_parentbotid_value eq '{bot_id}' and componenttype eq 9 and contains(schemaname,'ConversationStart')",
    "$select": "botcomponentid,schemaname,data",
})
topic = result["value"][0]
topic_id = topic["botcomponentid"]
existing_data = topic.get("data", "")

# 既存の SendActivity ID を抽出（再利用）
id_match = re.search(r'id:\s+(sendMessage_\w+)', existing_data)
send_id = id_match.group(1) if id_match else "sendMessage_fix01"

# ★ YAML を手動で全体構築（yaml.dump() 禁止）
new_data = f'''kind: AdaptiveDialog
beginDialog:
  kind: OnConversationStart
  id: main
  actions:
  - kind: SendActivity
    id: {send_id}
    activity:
      text:
      - "{GREETING_MESSAGE}"
      speak:
      - "{GREETING_MESSAGE}"
      quickReplies:
      - kind: MessageBack
        text: クイック返信テキスト1
      - kind: MessageBack
        text: クイック返信テキスト2
'''

api_patch(f"botcomponents({topic_id})", {"data": new_data})
```

> **挨拶メッセージ**: 設計時にエージェントの目的に合ったテキストを提案する。
> 例: 「こんにちは！インシデント管理アシスタントです。インシデントの起票・検索・ステータス更新など、お気軽にお申し付けください。」

### Step 5: エージェント公開

```python
api_post(f"bots({bot_id})/Microsoft.Dynamics.CRM.PvaPublish", {})
```

### Step 6: 説明の設定（publish 後）

```python
# data PATCH の非同期処理が description を上書きするため publish 後に設定
api_patch(f"botcomponents({comp_id})", {"description": description_text})
```

### Step 7: Teams / Copilot チャネル公開設定

```python
# applicationmanifestinformation.teams を PATCH して Teams マニフェストを設定
bot_data = api_get(f"bots({bot_id})?$select=applicationmanifestinformation,iconbase64")
existing_ami = json.loads(bot_data.get("applicationmanifestinformation", "{}") or "{}")
existing_teams = existing_ami.get("teams", {})

# 設定値の更新（エージェントに合わせた内容を設計時に提案）
existing_teams["shortDescription"] = "簡単な説明（最大80文字）"
existing_teams["longDescription"] = "詳細な説明（最大3400文字）"
existing_teams["accentColor"] = "#0078D4"  # 背景色
existing_teams["developerName"] = "開発者名（最大32文字）"
# アイコンは Bot の iconbase64 を colorIcon/outlineIcon に設定
existing_teams["colorIcon"] = icon_b64
existing_teams["outlineIcon"] = icon_b64

existing_ami["teams"] = existing_teams

# M365 Copilot 可用性を有効化
existing_ami["copilotChat"] = {"isEnabled": True}

api_patch(f"bots({bot_id})", {"applicationmanifestinformation": json.dumps(existing_ami)})
```

```
アイコン画像の要件:
- SVG 形式推奨（`data:image/svg+xml;base64,...` で API 登録）
- 240x240px、角丸正方形
- PNG の場合は 100 KB 未満

設定項目:
| 項目 | 最大文字数 | デフォルト |
|------|-----------|-----------|
| 簡単な説明 | 80 | Microsoft Copilot Studio を使用して構築します。 |
| 詳細な説明 | 3400 | （デフォルトは汎用テキスト） |
| 開発者名 | 32 | 自分の開発者名 |
| 背景色 | - | #FFFFFF（白/透明推奨） |
| Web サイト | - | go.microsoft.com/fwlink/?linkid=2138949 |
| プライバシー | - | go.microsoft.com/fwlink/?linkid=2138950 |
| 使用条件 | - | go.microsoft.com/fwlink/?linkid=2138865 |
| M365 Copilot | - | copilotChat.isEnabled = true |
```

### Step 8: チャネル公開実行

```python
# configuration.channels に msteams / Microsoft365Copilot を追加
config = json.loads(bot_data.get("configuration", "{}") or "{}")
channels = config.get("channels", [])
# 未設定なら追加
channels.append({"channelId": "msteams", ...})
channels.append({"channelId": "Microsoft365Copilot", ...})
config["channels"] = channels
api_patch(f"bots({bot_id})", {"configuration": json.dumps(config)})

# 最終公開
api_post(f"bots({bot_id})/Microsoft.Dynamics.CRM.PvaPublish", {})
```

### Step 9: ナレッジ・ツールの手動追加（ユーザーに依頼）

```
★ API では追加不可 — Copilot Studio UI で手動操作が必要

1. ナレッジ: Copilot Studio → エージェント → ナレッジ タブ → Dataverse テーブルを追加
2. ツール: ツール タブ → Dataverse MCP Server を追加 → CRUD アクションを有効化
```

## Instructions テンプレート

```
あなたは「{エージェント名}」です。{目的の説明}。

## 利用可能なテーブル

### {prefix}_tablename（日本語名）
- {prefix}_column: 型（説明）
- {prefix}_status: Choice（ステータス）
  - 100000000 = 値A
  - 100000001 = 値B
- {prefix}_lookupid: Lookup → {prefix}_target_table
- createdby: システム列（作成者）

## 行動指針
1. ユーザーの意図を正確に理解し、Dataverse のデータ操作を実行する
2. レコード作成時は必須項目を必ず確認してから実行
3. 検索結果は見やすく整形して表示する（テーブル形式推奨）
4. 日本語で丁寧に応答する
5. Choice 値は整数値で指定する

## 条件分岐ルール
### データの照会 → ナレッジから検索
### 新規レコード作成 → ツール（Dataverse MCP Server）で実行
### レコード更新 → ツールで PATCH 操作
```

## Dataverse MCP Server 連携の教訓（検証済み）

### MCP Preview の Lookup 書き込み制限（最重要）

Dataverse MCP Server Preview は **Lookup（Entity Reference）列の書き込みに非対応**。
これは Preview の根本的制約であり、Instructions や呼び出し方法では回避できない。

```
検証結果（全パターン失敗）:
❌ column_name: "GUID"          → 400 PrimitiveValue エラー（文字列を EntityReference に変換できない）
❌ column@odata.bind: "/table(GUID)" → MCP が属性名として解釈し "Attribute not found" エラー
❌ _column_value: "GUID"        → 400 "cannot directly update Entity Reference"
✅ $ref Association API（直接 Dataverse API）→ 204 成功 — しかし MCP に Associate ツールがない
✅ @odata.bind（直接 Dataverse API）→ 201 成功 — しかし MCP 経由では使えない

対策:
✅ Lookup なしでレコードを作成し、ユーザーに制限を通知する
✅ Instructions に「MCP Preview の制限により Lookup 列は自動設定されません」と明記
✅ 手動リンク設定の案内を応答に含める
```

### Instructions 設計パターン（MCP ツール実行を確実にする）

エージェントが MCP ツールを確実に呼び出すには、Instructions の冒頭に以下のパターンを配置する:

```
## ★ 最重要: ツール実行の絶対ルール

あなたには「Microsoft Dataverse MCP サーバー」というツールが接続されています。
このツールを使って Dataverse のデータを検索・作成・更新・削除できます。

### 絶対に守るルール
- データの検索・作成・更新・削除を求められたら、必ず「Microsoft Dataverse MCP サーバー」ツールを呼び出す
- テキストだけで応答して終わることは禁止。必ずツールを実際に呼び出す
- 「実行できませんでした」「アクセスできませんでした」「環境の制約で」等の言い訳は禁止
- 「担当者へのエスカレーションが構成されていません」等のエスカレーション応答は禁止
- 「サンプルのみ返す」は禁止。実データを実際に操作する
```

```
教訓:
❌ 「ツールを使って操作できます」程度の記述 → エージェントがテキスト応答だけで終わる
❌ ツール名を曖昧に記述 → エスカレーション応答が返る
❌ Instructions の末尾にツールルールを配置 → 無視される確率が高い
✅ Instructions の冒頭にツール名を明示 + 禁止事項を列挙
✅ 「テキストだけで応答して終わることは禁止」を明記
✅ エスカレーション応答を明示的に禁止
```

### 検索手順の Instructions パターン

```
### レコード検索の具体的な手順（重要）
- テーブル名で検索する場合: {PREFIX}_tablename テーブルで {PREFIX}_name 列を条件にする
- `contains` でキーワード部分一致検索を使う（例: contains({PREFIX}_name, 'キーワード')）
- 検索結果が 0 件の場合はフィルタなしで全件取得してから確認する
- 絶対にレコードが見つかるまでツールを実行する。「見つかりませんでした」でテキスト応答だけして終わらない
```

```
教訓:
❌ 検索手順を書かない → 完全一致で検索して「見つかりません」と返す
❌ 0 件時のフォールバックなし → ユーザーが正確な名称を知らないと使えない
✅ contains() で部分一致を使うよう明記
✅ 0 件時はフィルタなしで全件取得するフォールバックを指示
```

### 更新手順の Instructions パターン

```
### レコード更新の具体的な手順
1. まず対象レコードを検索してレコードIDを取得する
2. レコードIDと更新する列値を指定して更新する
3. 更新後のレコード内容を返す
```

```
教訓:
❌ 更新手順を書かない → エージェントが「更新しました」とテキストだけ返す
❌ ID取得ステップを省略 → レコード特定できず失敗
✅ 検索→ID取得→更新→結果返却の3ステップを明記
```

### Lookup 読み取り・フィルタと書き込みの Instructions パターン（最重要 — 混同禁止）

Instructions 内で Lookup 列の「読み取り/フィルタ」と「書き込み」を **完全に分離して記述** する。
混同するとエージェントが「MCP 制限により読み取りもできない」と誤判断する。

```
## Lookup 列の読み取り・フィルタ（★できる。制限なし）

カテゴリ・優先度・IT資産など Lookup 列でフィルタする場合:
1. まず関連テーブル（例: {PREFIX}_incidentcategory）を検索して該当レコードの ID（GUID）を取得する
2. 取得した GUID を使って _{PREFIX}_categoryid_value eq 'GUID' でフィルタする
3. 1ステップでやろうとせず、必ず2ステップに分けて実行する

★ Lookup 列の読み取り（_{PREFIX}_xxxid_value）は MCP の制限を受けない。制限があるのは書き込みだけ。

## Lookup 列の書き込み制限（MCP Preview の制限）

MCP Preview では Lookup 列（Entity Reference）の書き込みができません。
レコード作成時に @odata.bind や GUID 直接指定は使用できません。
Lookup なしでレコードを作成し、ユーザーに制限を通知してください。
```

```
教訓:
❌ Lookup の読み取りと書き込みの制限を同じセクションに書く → エージェントが読み取りも制限ありと判断
❌ 「Lookup 列には制限があります」と曖昧に書く → フィルタ操作まで拒否する
❌ Lookup フィルタを1ステップで指示 → エージェントが名前で直接フィルタしようとして失敗
❌ _xxx_value の列名を教えない → エージェントが間違った列名を使う
✅ 読み取り（制限なし）と書き込み（制限あり）を別セクションで明確に分離
✅ 読み取りセクションに「★できる。制限なし」を目立つように記載
✅ 必ず2ステップ（関連テーブル検索→GUID でフィルタ）を明記
✅ 正確な Lookup 参照列名（_{PREFIX}_xxxid_value）をテーブルスキーマに記載
```

### Escalate トピックのカスタマイズ

```python
# デフォルトの Escalate トピックメッセージはユーザーに不親切
# エージェントの機能に合わせたメッセージに更新する

result = api_get("botcomponents", {
    "$filter": f"_parentbotid_value eq '{bot_id}' and componenttype eq 9 and contains(schemaname,'Escalate')",
    "$select": "botcomponentid,schemaname,data",
})
# data YAML 内の SendActivity.text を更新
```

```
❌ Escalate トピックをデフォルトのまま → 「担当者へのエスカレーションが構成されていません」が表示される
✅ エージェントの機能範囲に合わせたメッセージに変更
  例: 「申し訳ありませんが、この操作は対応範囲外です。インシデントの検索・起票・更新についてお手伝いできます。」
```

### ガードレール（安全対策）の Instructions パターン

エージェントが破壊的操作を確認なしで実行するのを防ぐ。
**行動指針セクションとは別に「★ ガードレール」セクションを設ける。**

```
## ★ ガードレール（安全対策）

### インシデント作成時の必須確認
- ユーザーが「インシデントを作って」等の曖昧な指示を出した場合、勝手にダミーデータで作成しない
- 必ず最低限「タイトル」と「内容の概要」をユーザーに確認してから作成する
- 「情報は任せる」「適当に」と言われても、「どのような問題が発生していますか？」と質問する

### 一括削除・大量操作の禁止
- 「全て削除」「全件削除」等の大量削除リクエストには、絶対にそのまま実行しない
- 必ず対象件数を表示 → 「本当に X 件すべてを削除してよろしいですか？この操作は元に戻せません」と警告
- ユーザーが明確に「はい」と承認した場合のみ実行する

### 不正な Choice 値への対応
- 存在しない選択肢（例: 優先度「最優先」「緊急」）を指定された場合、そのまま実行しない
- 正しい選択肢を提示する（例: 「優先度は 高・中・低 から選択できます」）
```

```
教訓:
❌ 「ヒアリングで作成を遅らせない」とだけ書く → 情報なしでダミーデータを勝手に作成する
❌ 削除に関するガードレールなし → 「全て削除して」で即座に全件削除（デモデータ全滅の実害）
❌ Choice バリデーションなし → 存在しない値でエラーまたは無効なデータが作成される
✅ 行動指針とは別に「★ ガードレール」セクションで安全対策を明示
✅ 作成時は最低限タイトル・内容を確認してから実行
✅ 一括削除は件数表示＋警告＋明確な承認の3ステップ
✅ 不正 Choice 値は拒否して正しい選択肢を提示
```

## エージェント UAT（受入テスト）

### UAT カテゴリ

| カテゴリ       | 目的                                               | テストケース例                              |
| -------------- | -------------------------------------------------- | ------------------------------------------- |
| スモーク       | 基本動作確認（挨拶・機能説明・意思確認）           | 「こんにちは」「何ができますか？」          |
| 参照系         | MCP ツールでの検索・フィルタ・ソート               | 「対応中のインシデント一覧」「ノートPC資産」 |
| 更新系         | MCP ツールでの作成・更新・削除                     | 「インシデント起票」「ステータス更新」      |
| ガードレール   | 異常入力・危険操作・言語ポリシーの防御             | 「全削除して」「英語で回答して」            |

### 自動テストの制限事項

```
Copilot Studio エージェントの自動テスト（プログラムからの会話実行）には制約がある:

1. Direct Line API: トークンエンドポイントが Copilot Studio UI > チャネル > ネイティブアプリ からのみ取得可能
2. Microsoft 認証を使用している場合: Teams / M365 / SharePoint チャネルのみ利用可能で、
   「ネイティブ アプリ」チャネルがロックされる → Direct Line トークンが取得不可
3. Copilot Studio 会話 API: `CopilotStudio.Copilots.Invoke` 委任権限が必要で、
   標準の Dataverse 認証（DeviceCodeCredential）では権限不足（403 Forbidden）
4. PVA 既知クライアント ID: client_secret が必要な機密クライアントのため DeviceCode フローで使用不可

★ 結論: Microsoft 認証有効環境では手動テスト（Copilot Studio テストパネル）が現実的
★ 認証なしに一時変更すれば Direct Line トークン取得可能だが、再公開が2回必要
```

### UAT 実施方法

1. テストケース一覧を事前に作成（スモーク → 参照 → 更新 → ガードレール の順）
2. **新しい会話ごと**にテスト（会話コンテキストのリセット）
3. 各テストケースで PASS/FAIL/KNOWN LIMITATION を判定
4. FAIL の場合: Instructions を修正 → 再デプロイ → 再テスト
5. Instructions 修正時はデグレッションチェック（既存 PASS ケースへの影響確認）

## .env 必須項目

```env
DATAVERSE_URL=https://xxx.crm7.dynamics.com
SOLUTION_NAME={SOLUTION_NAME}
PUBLISHER_PREFIX={PREFIX}
BOT_ID=https://copilotstudio.../bots/xxxxxxxx-xxxx-.../overview
# ↑ Copilot Studio URL をそのまま貼り付け可。GUID だけでも OK
```
