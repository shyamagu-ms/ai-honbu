---
name: department-create
description: 本部長が本部ミッションに沿って部を設置し、部長と初期部員を作る。
---

# 部を作る

1. `python scripts\org.py check` で本部ミッションを確認する。未確定なら `honbu-mission` に戻る。
2. 既存の `honbu\registry.json` を確認し、重複を避けて部名・英字ID・部のミッションを決める。
3. 次を実行する。IDは小文字英数字とハイフンを使う。

   ```powershell
   python scripts\org.py create-department --id research --name "調査部" --mission "本部の判断に必要な情報を調査する"
   ```

4. 生成されたミッション、台帳、部長と4部員、更新された `honbu\organization.md` を確認し、社長に部名と部長のIDを知らせる。部長には新しいセッションから仕事を依頼し、既存部長にも新設部の担当範囲と組織図の更新を必要に応じて知らせる。
