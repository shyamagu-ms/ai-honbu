---
name: buin-dispatch
description: 部長が部の計画に沿って、適切なカスタム部員へ仕事を委任する。
---

# 部員に依頼する

1. `python scripts\org.py check --department <部ID> --require-plan` を実行する。台帳から部員ID、`model-map.json` からそのモデルを確認する。
2. `departments\<部ID>\knowledge\index.md` を調べ、関連知財のIDと必要な内容を依頼に含める。タスクID、目的、範囲、完了条件、成果物、振り返りも指定する。
3. 指定したカスタム部員とモデルを渡せるなら、サブエージェントとして呼ぶ。モデルを指定できない場合は、設定が実際に適用されると確認できたときだけ定義やセッションからの継承を使う。
4. それができない場合は、`create_session` の `name` に部名と役割を40字以内で、`kickoff` に `agent`・`model`・`mode: interactive`・`prompt` を指定し、`coordinate_with_creator: true`、`notify_on_idle: once` の子セッションを使う。理由を記録し、結果を部長に返すよう依頼する。どちらも使えない場合は止めて報告する。
5. 成果、検証、知財ID、学び、問題を受け取り、タスク記録と振り返りに反映する。利用できない役割やモデルを別のものに黙って置き換えない。
