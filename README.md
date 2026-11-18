# AI本部

GitHub Copilotで、仕事をしながら育つAI組織をつくる試みです。

社長（人間）が目的を伝えると、本部長が既存の部に任せ、足りなければ部をつくります。部長は必要に応じて部員を増やし、仕事を分担します。振り返りで得た知見は「知財」として残し、次の依頼に活かします。

[![AI本部の役割分担と、振り返りを次の仕事に活かす流れ](docs/images/ai-honbu-overview.png)](docs/images/ai-honbu-overview.svg)

## 試し方

1. Copilotアプリで、このリポジトリのローカルチェックアウトを開きます。分離した作業ツリーは使いません。`python` が実行できる環境が必要です。
2. まだ製品のないIT会社の立ち上げを想定します。エージェントに `honbucho` を選び、「小さな町工場の事務作業を減らすソフトウェア会社を立ち上げたい」と話しかけ、ミッションを決めます。
3. 「まず、町工場が電話やメールで受けた注文を見落とさないようにしたい。最初の製品を提案して」と頼みます。次に「納期の変更も現場に伝わるようにしたい」と伝え、前回の知見が活かされるか見てみます。

## モデルの指定

[model-map.json](model-map.json) の `defaults` は新しく作る部長・部員の初期値、`agents` は作成済みのエージェントの設定です。初期値はすべて `auto` で、セッションのモデル選択を引き継ぎます。

作成済みのエージェントのモデルは、エージェントIDとモデルIDを指定して変更します。例：

```powershell
python scripts\org.py set-model honbucho gpt-6.1-sol
```

`model-map.json` を直接編集した場合は、`python scripts\org.py sync-models` でエージェント定義に反映します。変更後は対象のセッションを開き直し、アプリでモデルを直接選ぶ場合は指定に合わせてください。

運用の詳細は[共通ルール](AGENTS.md)を参照してください。

作者: [@shyamagu-ms](https://github.com/shyamagu-ms) · [MIT License](LICENSE)
