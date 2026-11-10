---
name: buin-retro
description: 部員の仕事の成果と振り返りを部長が記録する。
---

# 部員の振り返りを残す

1. `python scripts\org.py check --department <部ID>` でミッションを確認し、部員から成果、検証結果、参照した知財ID、学び、問題を受け取る。
2. `templates\record\task.md` と `templates\record\retro.md` を参考に、タスクIDごとに `departments\<部ID>\tasks` と `retros` へ記録する。
3. 未検証や失敗はそのまま残す。知財に反映するかは `knowledge-curate` で判断する。
