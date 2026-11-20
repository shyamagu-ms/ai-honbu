---
name: buin-create
description: 部長が必要な新しい役割の部員を作り、本部長へ事後報告する。
---

# 部員の役割を増やす

1. `python scripts\org.py check --department <部ID> --require-plan` を実行し、既存の部員と知財、`honbu\organization.md` の他部署の担当範囲を調べる。既存の役割で足りるなら増やさない。他部署との協働が適切なら、同じ専門役割を追加する前に本部長へ提案する。部の立ち上げ時は、ミッションと計画から必要な役割を考えて作る（3名以上が目安）。上限は1部10名（`honbu\policy.json`）で、人数は必要最小限にする。上限を超える必要があれば、理由と希望する上限を添えて `escalate` で本部長の承認を得る。
2. 役割ID・名前・短い説明・モデルを決め、次を実行する。IDは英小文字で始め、英小文字・数字・ハイフンで40字以内。モデルは `honbu\model-guide.md` を目安に選ぶ（ガイド外も可）。アイデア出しやレビューでは違うファミリーを組み合わせ、同じ役割を違うモデルで複数置いてもよい。その場合はIDにモデル名を入れず、`design-a`・`design-b` などで区別する。`--model` を省くと `defaults.additional` になる。

   ```powershell
   python scripts\org.py add-role --department research --id analysis --name "分析" --purpose "調査結果を分析し、判断材料を整理する" --model gpt-6-luna
   ```

3. 生成された部員、モデルマップ、台帳、更新された `honbu\organization.md` を確認する。`AGENTS.md` の増員ルールに従い、`honbu\requests` に生成された事後報告を、モデルを選んだ理由とともに本部長に知らせる。立ち上げ時などに複数名を作ったときは、まとめて1回で知らせる。連絡できなければ記録を残すだけでよい。この報告はランの区切りではない。返事を待たずに手順4へ進む。
4. `buin-dispatch` に戻って新しい部員を呼ぶ。このセッションで作った部員は開き直すまでサブエージェントとして呼べないため、最初から `honbu-dispatch` の「子セッションの共通設定」で起動する。
