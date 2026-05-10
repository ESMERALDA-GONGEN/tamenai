# 『貯めない』MVP

配当・利金を「貯める」より「人生に使う」ことを後押しする Streamlit アプリです。

## できること
- 資産登録（**画面は株式・債券のみ**。配当・利金は入力パラメータから自動計算して予定行を生成）
- 株式: 株数 × 1株あたり年間配当 → 年間合計。入金は年2回（2回目任意）を **各半分** で計上
- 債券: 額面・クーポン年率（%）・購入日・満期日・年2回の入金月日。各回は **182日相当の半年クーポンを日割り**（初回・最終は購入／満期で調整）
- トップ: **左に一覧／右に月カレンダー**（同日複数は縦並び表示）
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
   - `DEFAULT_USER_ID`（初版は `demo-user-001` など）
4. Supabase SQL Editor で SQL を実行  
   - **新規プロジェクト**: `schema.sql` を実行（`usage_plans` と資産の拡張列を含む）  
   - **既に旧 `schema.sql` だけ実行済み**: 続けて `schema_migration_v2.sql` を実行

## 起動
```bash
python -m streamlit run app.py
```
`streamlit` コマンドが見つからない場合は、上記の `python -m` 形式を使ってください（`Scripts` が PATH に無いことがあります）。

## 将来の Google Login 対応
- 現在の `user_id` 取得は `auth.py` の `get_current_user_id()` に集約しています。
- Googleログイン導入時はこの関数の戻り値を OAuth セッション由来に差し替える設計です。
