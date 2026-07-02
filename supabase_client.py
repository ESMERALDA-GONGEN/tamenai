import os
from pathlib import Path
from urllib.parse import urlparse

import httpx
from dotenv import load_dotenv
from supabase import Client, create_client

# Streamlit のカレントディレクトリに依存しないよう、必ずこのファイルと同じフォルダの .env を読む
_REPO_ROOT = Path(__file__).resolve().parent
_ENV_FILE = _REPO_ROOT / ".env"


def _api_origin(url: str) -> str:
    p = urlparse(url.strip())
    if not p.scheme or not p.netloc:
        raise RuntimeError(
            "`SUPABASE_URL` は `https://xxxxxxxx.supabase.co` の形式で指定してください。"
        )
    return f"{p.scheme}://{p.netloc}/"


def _supabase_connection_hint(url: str, exc: BaseException) -> str:
    host = urlparse(url).hostname or "(不明)"
    err = str(exc)
    tip = ""
    low = err.lower()
    if "11001" in err or "getaddrinfo" in low:
        tip = (
            "（よくある原因）ホスト名が DNS で引けていません。"
            f"　読んでいる設定ファイル: `{_ENV_FILE}` に "
            "`SUPABASE_URL=https://（英数字が長い）.supabase.co` と **貼り直したか**確認してください。"
            " `x.supabase.co` や例のドメインのままだと失敗します。"
        )
    elif isinstance(exc, httpx.ConnectError):
        tip = (
            "（ヒント）接続確立までに失敗しました。ネットワーク・ファイアウォール・`SUPABASE_URL` を確認してください。"
        )
    elif isinstance(exc, httpx.TimeoutException):
        tip = "（ヒント）接続がタイムアウトしました。電波やプロキシの影響を疑ってください。"
    base = f"{type(exc).__name__}: {err}\n接続しようとしたホスト: {host}"
    return f"{base}\n{tip}" if tip else base


def _ping_supabase_host(url: str) -> None:
    origin = _api_origin(url)
    with httpx.Client(timeout=15.0, follow_redirects=True) as h:
        h.head(origin)


def _reject_placeholder_url(url: str, hostname: str | None) -> None:
    if not hostname:
        raise RuntimeError(
            "SUPABASE_URL が不正です。"
            f"設定ファイル: `{_ENV_FILE}` を UTF-8 で保存し、`https://英数字.supabase.co` 形式にしてください。"
        )
    bad = {
        "your-project.supabase.co",
        "x.supabase.co",
        "example.supabase.co",
    }
    if hostname in bad:
        raise RuntimeError(
            f"`SUPABASE_URL` が例・省略のままです（{hostname}）。"
            f"Supabase の Data API に出ているベース（`https://（長いID）.supabase.co`）を"
            f"`{_ENV_FILE}` の SUPABASE_URL= に貼ってください（`/rest/v1` は付けない）。"
        )
    sub = hostname.removesuffix(".supabase.co")
    if sub in ("x", "xx", "your-project", "example", "test"):
        raise RuntimeError(
            "SUPABASE_URL のプロジェクトID部分が短すぎます（ダミーの可能性があります）。"
            f"ダッシュボードの URL をそのまま `{_ENV_FILE}` に書き直してください。"
        )


def get_supabase_client() -> Client:
    # Windows のユーザー環境変数や Streamlit secrets より .env を優先（override=True）
    load_dotenv(_ENV_FILE, override=True, encoding="utf-8-sig")
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")
    if not url or not key:
        raise RuntimeError(
            f"SUPABASE_URL / SUPABASE_KEY が未設定です。このファイルを確認してください: `{_ENV_FILE}`"
        )

    url = url.strip().strip('"').strip("'")
    hostname = urlparse(url).hostname
    _reject_placeholder_url(url, hostname)

    try:
        _ping_supabase_host(url)
    except Exception as exc:
        raise RuntimeError(
            _supabase_connection_hint(url, exc)
            + f"\n\n使用した設定ファイル: `{_ENV_FILE}`"
        ) from exc

    return create_client(url, key)
