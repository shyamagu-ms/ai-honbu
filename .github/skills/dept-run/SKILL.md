---
name: dept-run
description: 部長が計画に沿って1回のランを進め、部員の成果と進捗を管理する。
---

# 部のランを進める

1. 計画が未作成なら `dept-plan` で作る。`python scripts\org.py check --department <部ID> --require-plan` で計画の形式と状態を確認し、失敗したら進めない。別セッションが同じ部を更新中なら待つ。
2. `honbu\policy.json` の `max_tasks_per_run` を上限にタスクを選ぶ。着手ごとに `python scripts\org.py check --department <部ID> --task <タスクID>` を実行し、通ったものだけを進める。`確認待ち` のマイルストーンと、その判断に直接・間接に依存するマイルストーンは止める。管理は部長、制作は `buin-dispatch` に従って委任する。
3. 部長は完了条件を確認してから計画のチェックボックスを更新し、すべてのタスクが済み、未解決の判断もないマイルストーンを `完了` にする。実績は `templates\record\run.md` に沿って `departments\<部ID>\daily` に日時付きで追記する。同じタスクでも実行回を別に残し、実行者のID・モデルが不明なら `未確認` とする。学びは `buin-retro` で記録し、再利用できる知見は `knowledge-curate` で整理する。
4. 裁量外の判断は `escalate` に従う。依頼完了、実行可能なタスクがなくなったとき、または上限到達でランを区切り、依頼元に結果と次の作業を報告する。上限到達だけなら承認を待たずに次のランへ進む。
