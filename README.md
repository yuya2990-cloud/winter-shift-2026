# 2026 冬期講習 シフト最適化

## ファイル構成
- `create_form.gs` — Google Form 生成スクリプト（Apps Script にコピペ）
- `config.py` — 日程・必要人数・時刻などの設定
- `parser.py` — 名簿CSV / Form回答CSV のパース
- `optimizer.py` — OR-Tools CP-SAT による最適化
- `app.py` — Streamlit UI
- `入力データ/` — 名簿CSV

## ローカル実行

```bash
pip install -r requirements.txt
streamlit run app.py
```

初期パスワード: `winter2026`（`app.py` の `_check_password` 内 fallback）
本番用は `.streamlit/secrets.toml` を作成して設定する（`.example` 参照）。

## 使い方
1. ブラウザで Streamlit を開く（起動時に自動でブラウザが開く）
2. パスワード入力
3. サイドバーから3つのCSVをアップロード:
   - 柏名簿 CSV（`入力データ/柏名簿.csv`）
   - 津田沼名簿 CSV（`入力データ/津田沼名簿.csv`）
   - 希望表 CSV（Form 回答スプシから「ファイル→ダウンロード→CSV」）
4. 「最適化実行」ボタン
5. 結果を確認、CSV ダウンロード

## Streamlit Community Cloud デプロイ

1. このフォルダを GitHub にプッシュ（プライベートリポ可）
2. https://share.streamlit.io/ でアプリ作成、リポジトリと `app.py` を指定
3. Secrets に以下を貼り付け:
   ```
   [auth]
   password = "実際のパスワード"
   ```

## 制約の追加（開発者向け）
`optimizer.py` の `solve_campus()` に制約を追記する。追加予定:
- 連勤上限
- 1人あたり総コマ数の上下限
- 1日に前半+後半両方入れるか
- 文理バランス
- 新人（経験値500）の割合制限
