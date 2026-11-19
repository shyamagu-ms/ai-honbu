---
name: knowledge-curate
description: 部長が振り返りから部のマニュアル・ノウハウを重複なく整理する。
---

# 知財を整理する

1. `python scripts\org.py check --department <部ID>` でミッションを確認し、振り返りと `departments\<部ID>\knowledge\index.md` から同じ用途の知財を探す。
2. 再利用できる学びだけを残す。既存の知財があれば追記・修正し、新規作成は必要な場合だけにする。振り返りで不足・古い・誤りと評価された知財は、根拠の振り返りを示して修正する。不要になった知財は索引から外し、ファイルに「廃止」と理由を記す。IDは再利用しない。
3. 新しい知財は `templates\record\knowledge.md` を参考に、部内で一意なIDを付け、`knowledge\manuals` または `knowledge\knowhow` に保存する。索引にはID・使う場面・ファイルを記す。
4. 統合するときは内容と参照先を保ち、他の記録から参照されているIDを失わない。複数部に共通する手順は本部長に提案する。
