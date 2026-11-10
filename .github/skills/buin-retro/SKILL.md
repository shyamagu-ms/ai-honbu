---
name: buin-retro
description: 部員の仕事の成果と振り返りを部長が記録する。
---

# 部員の振り返りを残す

1. `python scripts\org.py check --department <部ID>` でミッションを確認し、部員から成果、検証結果、参照した知財ID、学び、問題を受け取る。
2. `templates\record\task.md` と `templates\record\retro.md` を参考に、タスクIDごとに `departments\<部ID>\tasks` と `retros` へ記録する。依頼上の担当と実際の実行者（エージェントID・モデル）、部長の管理・判断を区別する。部長による実制作などの逸脱があれば、理由と是正内容を記録する。未確認の実行者は未確認とする。
3. 未検証や失敗はそのまま残す。知財に反映するかは `knowledge-curate` で判断する。
