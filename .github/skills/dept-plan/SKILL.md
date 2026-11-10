---
name: dept-plan
description: 部のミッションに沿う作業計画がないとき、部長が計画を作成または見直す。
---

# 部の計画を作る

1. `python scripts\org.py check --department <部ID>` で本部と部のミッションを確認する。
2. ミッションと依頼を読み、`templates\record\plan.md` を参考に `departments\<部ID>\plan.md` を作る。
3. 各マイルストーンの見出しに `| 状態: 未着手`、`進行中`、`確認待ち`、`承認済み` のいずれかを記し、担当役割・成果・完了条件・依存関係が分かるチェックボックス付きタスクを置く。
4. 計画を書き終えてから `状態: 作成済み` にし、`python scripts\org.py check --department <部ID> --require-plan` で確認する。

不明点が大きく計画できないときは、必要な判断を本部長または直接の依頼者に確認する。各マイルストーンを終えたら、次へ進む前に人間の確認を待つ。
