---
name: model-sync
description: モデルマップの変更をエージェント定義に反映し、設定の食い違いを解消する。
---

# モデルを同期する

1. モデルの指定を変更する場合は `python scripts\org.py set-model <エージェントID> <モデルID>` を実行する。
2. `model-map.json` が直接編集された場合は `python scripts\org.py sync-models` を実行する。
3. `python scripts\org.py check-models` で確認し、対象のセッションを開き直すよう知らせる。直接選んだセッションのモデル選択も一覧と合わせる。

存在しないエージェント、利用できないモデル、同期エラーはそのまま報告し、別モデルでの成功として扱わない。
