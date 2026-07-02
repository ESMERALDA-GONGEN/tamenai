# Streamlit Community Cloud デプロイ手順

このリポジトリを **Streamlit Community Cloud** に載せるときの手順です。

---

## こちらで済んでいること（コード側）

- **`requirements.txt`** … `streamlit` / `pandas` / `pillow` / `python-dotenv` / **`supabase`**
- **`app.py`** … Streamlit Cloud の **Secrets → 環境変数**（`SUPABASE_URL` など）を読む処理
- **`DEPLOY.md`** … 手順全文（このファイル）
- **`.env`** … `.gitignore` 対象のままにしておくこと

**代行できないこと:** GitHub の作成・ログイン、`git push`（あなたの PC の Git／認証）、Streamlit Cloud の画面操作と Secrets 入力。

**手早くコマンドを思い出したいとき:** PowerShell でプロジェクト直下から  
`.\scripts\first_push.ps1`  
（Git 未インストールなら先に [Git for Windows](https://git-scm.com/download/win)）

---

## 前提

- GitHub アカウントがあること
- Supabase プロジェクトがあり、`SUPABASE_URL` と API キー（通常は **anon public**）を把握していること

---

## 1. ローカルでデプロイ可能な状態にする

### 1.1 依存関係

`requirements.txt` にアプリが import するパッケージがすべて含まれていること。

- ローカルで次で確認するとよいです。

```bash
pip install -r requirements.txt
streamlit run app.py
```

### 1.2 シークレットを Git に載せない

- `.env` は **コミットしない**（`.gitignore` に含まれていること）。
- 代わりにリポジトリには **`.env.example`** のような「キー名だけ」のサンプルを置く。

### 1.3 Streamlit Cloud 用の環境変数

クラウドには `.env` が無いため、アプリ起動時に **Streamlit の Secrets** を環境変数へ渡します（`app.py` 先頭で実装済み）。

ローカルでは従来どおり `.env` + `python-dotenv` が使えます。

---

## 2. GitHub にコードを push する

1. このフォルダを Git リポジトリにする（未作成なら `git init`）。
2. リモートに GitHub リポジトリを作成し、`origin` を追加。
3. `main`（または `master`）ブランチに push。

```bash
git add .
git status   # .env が含まれていないか確認
git commit -m "Prepare for Streamlit deploy"
git push -u origin main
```

**プライベートリポジトリ**でも Streamlit Community Cloud と連携できます（アカウント／プランによる制限は公式を確認）。

---

## 3. Streamlit Community Cloud でアプリを登録する

1. ブラウザで **https://share.streamlit.io** を開く。
2. **GitHub でログイン**し、リポジトリへのアクセスを許可する。
3. **New app** を選ぶ。
4. 次を指定する。
   - **Repository**: このプロジェクトの GitHub リポジトリ
   - **Branch**: デプロイしたいブランチ（例: `main`）
   - **Main file path**: アプリのエントリ（このプロジェクトは **`app.py`**）
5. **Deploy** を押す。

初回は `requirements.txt` のインストールとビルドに数分かかることがあります。

---

## 4. Secrets（機密情報）を設定する

デプロイ後、アプリ画面またはダッシュボードから **Settings → Secrets** を開く。

次を **TOML 形式**で設定する（値は自分の環境に合わせる）。

```toml
SUPABASE_URL = "https://xxxxxxxx.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
APP_BASE_URL = "https://your-app.streamlit.app"
```

- `SUPABASE_URL` / `SUPABASE_KEY`: Supabase ダッシュボードの **Project Settings → API** から取得。
- `APP_BASE_URL`: デプロイ後の公開URL。ユーザーに表示する bottle link（`?bottle=UUID`）のベースとして使う。
- `DEFAULT_USER_ID`: 任意。設定した場合のみ固定ユーザーで動く（本番では通常未設定のまま）。

保存後、**アプリを再起動**（または Redeploy）すると反映されます。

---

## 5. 動作確認

- 公開 URL を開き、エラーが出ないか確認する。
- Supabase に届かない場合は **Secrets の typo**、`SUPABASE_KEY` の種類（anon / service_role）、**RLS** でブロックされていないかを確認する。

---

## 6. うまくいかないとき

| 現象 | 確認すること |
|------|----------------|
| `ModuleNotFoundError` | `requirements.txt` に不足パッケージがないか |
| Supabase 接続エラー | Secrets のキー名が `SUPABASE_URL` / `SUPABASE_KEY` と一致しているか、値が正しいか |
| ビルド失敗ログ | Cloud の **Manage app → Logs** で `pip` エラーを確認 |
| 画像が出ない | Unsplash への外向き通信がブロックされていないか（通常は問題にならない） |

公式: [Deploy Streamlit apps to Streamlit Community Cloud](https://docs.streamlit.io/streamlit-community-cloud/deploy-your-app)

---

## チェックリスト（再デプロイ前）

- [ ] `.env` をコミットしていない
- [ ] `requirements.txt` が最新
- [ ] `app.py` がエントリとして指定できる
- [ ] Secrets に `SUPABASE_URL` / `SUPABASE_KEY` / `APP_BASE_URL` を設定済み
