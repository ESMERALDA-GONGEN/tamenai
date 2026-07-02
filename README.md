# 『貯めない』MVP

配当・利金を「貯める」より「人生に使う」ことを後押しするアプリです。

## Web版（おすすめ）

**サーバー不要・インストール不要**の HTML 版があります。`main` ブランチへの push で GitHub Pages に自動公開されます。

- **公開URL**: https://esmeralda-gongen.github.io/tamenai/
- **ソース**: [`web/index.html`](web/index.html)（単一ファイル）
- **データ**: 端末のブラウザに保存（localStorage）。設定から JSON の書き出し／読み込みが可能
- **ローカル確認**: `web` フォルダで `python -m http.server 8502` → http://localhost:8502

## Streamlit + Supabase 版

従来のクラウド DB 連携版です。Streamlit Community Cloud 向けの手順は [`DEPLOY.md`](DEPLOY.md) を参照してください。

## できること
- 資産登録（**画面は株式・債券のみ**。配当・利金は入力パラメータから自動計算して予定行を生成）
- 株式: 株数 × 1株あたり年間配当 → 年間合計。入金は年2回（2回目任意）を **各半分** で計上
- 債券: 額面・クーポン年率（%）・購入日・満期日・年2回の入金月日。各回は **182日相当の半年クーポンを日割り**（初回・最終は購入／満期で調整）
- トップ: アプリの説明 → 入金予定リスト → 選んだ日の使い道メモ
- 使い道サジェスト（金額帯で変化）→ **決定ボタンで利用予定1件**（タイトル・自由記述・記念PNG保存）
- 「使った/再投資した/貯めた」の記録と年間集計

## セットアップ
1. Python 3.10+ を用意（Windows では **3.12 推奨**。3.14 でも動作確認済み）
2. 依存インストール
   - **推奨（Windows）**: プロジェクトフォルダで PowerShell を開き、次を実行します。
     ```powershell
     powershell -ExecutionPolicy Bypass -File .\install_deps.ps1
     ```
   - **手動で入れる場合**は `install_deps.ps1` の中身と同じ順序で `pip` してください（`postgrest` / `storage3` / `realtime` / `supafunc` / `supabase` は **`--no-deps`** が必要です）。
   - **理由**: Python 3.14 では **`gotrue==2.12.4` + `httpx==0.28.1`** が必要ですが、`postgrest` 等のパッケージはメタデータ上 `httpx<0.26` のため、通常の1本 `requirements.txt` では解決できません。実行時は `httpx 0.28` で問題ないことを確認済みです。
   - `requirements.txt` は **UTF-8（UTF-16 不可）** で保存してください。
   - `supabase` 最新版は Windows + Python 3.14 で `pyiceberg` ビルドが必要になり失敗しやすいので、**2.3.4** を使います。
3. `.env.example` を `.env` にコピーして値を設定
   - `SUPABASE_URL`
   - `SUPABASE_KEY`
   - `APP_BASE_URL`（任意。本番URL。瓶リンクのコピー表示に使う）
   - `DEFAULT_USER_ID`（任意。ローカル開発で固定ユーザーを使うときだけ）
4. Supabase SQL Editor で SQL を実行  
   - **新規プロジェクト**: `schema.sql` を実行（`usage_plans` と資産の拡張列を含む）  
   - **既に旧 `schema.sql` だけ実行済み**: 続けて `schema_migration_v2.sql` を実行

## 起動
```bash
python -m streamlit run app.py
```
`streamlit` コマンドが見つからない場合は、上記の `python -m` 形式を使ってください（`Scripts` が PATH に無いことがあります）。

ポートは **8501**（`.streamlit/config.toml` で固定）。ほかのアプリが 8501 を使っているときだけ、`streamlit run app.py --server.port ポート番号` のように変更してください。

## ユーザー識別（bottle link）
- 初回アクセスで「自分の瓶を作る」と、個人専用URL（`?bottle=UUID`）が発行されます。
- 同じURLをPC・スマホで開けば、同じ `user_id` のデータにアクセスできます。
- URLを知っている人だけがその人のデータを見られます（パスワードなしの簡易分離）。
- ローカル開発で全員同じデータを使いたい場合だけ、`.env` に `DEFAULT_USER_ID=demo-user-001` を設定してください。

## 将来の Google Login 対応
- 現在の `user_id` 取得は `auth.py` の `get_current_user_id()` に集約しています。
- Googleログイン導入時はこの関数の戻り値を OAuth セッション由来に差し替える設計です。
