---
name: buin-create
description: 部長が必要な新しい役割の部員を作り、本部長へ事後報告する。
---

# 部員の役割を増やす

1. `python scripts\org.py check --department <部ID> --require-plan` を実行し、既存の部員と知財、`honbu\organization.md` の他部署の担当範囲を調べる。既存の役割で足りるなら増やさない。他部署との協働が適切なら、同じ専門役割を追加する前に本部長へ提案する。
2. 役割ID・名前・短い説明を決め、次を実行する。IDは英小文字で始め、英小文字・数字・ハイフンで40字以内。

   ```powershell
   python scripts\org.py add-role --department research --id analysis --name "分析" --purpose "調査結果を分析し、判断材料を整理する"
   ```

3. 生成された部員、モデルマップ、台帳、更新された `honbu\organization.md` を確認する。`AGENTS.md` の増員ルールに従い、`honbu\requests` に生成された事後報告を本部長に知らせる。連絡できなければ記録を残すだけでよい。
4. `buin-dispatch` に戻って新しい部員を呼ぶ。現在のセッションで見えなければ、同じチェックアウトの子セッションを使う。
