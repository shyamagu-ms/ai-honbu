---
name: honbu-dispatch
description: 本部長が部長に仕事を依頼し、部門間の調整と結果の取りまとめを行う。
---

# 部長に依頼する

1. `honbu\registry.json` から部と部長のIDを確認し、`python scripts\org.py check --department <部ID>` を実行する。
2. 部長のセッションを探す。同じ部・プロジェクト・エージェント・モデルと確認でき、安全に再利用できる場合だけ依頼を送る。
3. それ以外は `model-map.json` の部長のモデルを読み、`create_session` の `name` に部名と部長を40字以内で、`kickoff` に `agent`・`model`・`mode: interactive`・`prompt` を指定する。`coordinate_with_creator: true`、`notify_on_idle: once` で子セッションを作る。
4. 依頼に目的・完了条件・制約と、本部長への結果報告を含める。部長が計画から始められるようにし、返信を受けて人間にまとめる。判断待ちや質問は勝手に代理回答せず、人間に取り次ぐ。

実行環境に必要なセッション操作がない、または指定モデルを使えない場合は、別の役割やモデルで代用せずに知らせる。
