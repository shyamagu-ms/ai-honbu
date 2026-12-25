---
name: department-create
description: 本部長が本部ミッションに沿って部を設置し、部長を作る。
---

# 部を作る

1. `python scripts\org.py check` で本部ミッションを確認する。未確定なら `honbu-mission` に戻る。
2. `honbu\registry.json` を見て、重複しない部名・部IDとミッションを決める。部長のモデルは `honbu\model-guide.md` を目安に選ぶ。
3. 次を実行する。IDは英小文字で始め、英小文字・数字・ハイフンで40字以内。`--model` を省くと `model-map.json` の `defaults.bucho` になる。

   ```powershell
   python scripts\org.py create-department --id research --name "調査部" --mission "本部の判断に必要な情報を調査する" --model mai-code-2
   ```

4. ミッション、台帳、部長、組織図を確認する。部員は作られないため、部長に「計画を作ったら、ミッションから役割を考えて `buin-create` で部員を作る（3名以上が目安）」ことを伝える。設置だけなら部名と部長IDを社長に知らせる。仕事に伴う設置なら `honbu-dispatch` に戻って割り振る。必要なら既存部長にも新設部を知らせる。

## 既存の外部フォルダー・リポジトリを部門として取り込む場合

1. `list_repositories` で対象パスが GitHub Copilot App に登録済みか確認し、未登録なら `add_repository` で登録して `project_id` を取得する。
2. 外部組織部門の創設を社長に最終確認する際、既定の `workspace_type` は `branch`（既存チェックアウトに直接反映）であることと、隔離して作業したい場合は `worktree` も選べる旨を案内する。
3. `--external-path` を付けて作成する（`worktree` を選んだ場合は `--workspace-type worktree`、App の `project_id` が分かれば `--project-id` も指定する）。

   ```powershell
   python scripts\org.py create-department --id rust-apps --name "Rustアプリ開発部" --mission "既存リポジトリの構成を活かしてWindowsアプリを開発する" --external-path "C:\Dev\rust-sample-dev" --workspace-type branch --project-id "<project_id>"
   ```

4. 外部組織部門は外部組織部長テンプレートで生成され、AI本部側に `buin-create` で部員は作らない。外部リポジトリ内の `.github` 構成がある場合はそのまま活かし、未構成のフォルダーでも取り込める（必要なら部長裁量で整備する）。
