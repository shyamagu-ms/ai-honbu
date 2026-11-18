---
name: department-create
description: 本部長が本部ミッションに沿って部を設置し、部長と初期部員を作る。
---

# 部を作る

1. `python scripts\org.py check` で本部ミッションを確認する。未確定なら `honbu-mission` に戻る。
2. `honbu\registry.json` を見て、重複しない部名・部IDとミッションを決める。
3. 次を実行する。IDは英小文字で始め、英小文字・数字・ハイフンで40字以内。

   ```powershell
   python scripts\org.py create-department --id research --name "調査部" --mission "本部の判断に必要な情報を調査する"
   ```

4. ミッション、台帳、部長と4部員、組織図を確認する。設置だけなら部名と部長IDを社長に知らせる。仕事に伴う設置なら `honbu-dispatch` に戻って割り振る。必要なら既存部長にも新設部を知らせる。
