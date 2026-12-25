# モデル選択ガイド

本部長・部長がモデルを選ぶときの目安。守らなくてもよい。自分で調べて、ここにないモデルを選んでもよい。
モデルの設定の正本は `model-map.json`。変更は `model-sync` で反映する。

## 優先順位

1. 社長が指定したモデルを最優先する。本部長は `set-model` で反映し、`honbu\decisions\model-<エージェントID>.md` に「社長指定」と記録する。社長指定のモデルは、社長の指示なしに変えない。
2. 次に、このガイドを参考に本部長・部長が判断する。

## モデルの費用とファミリー

| 費用 | GPT系 | Claude系 | MAI系 | Gemini系 |
|---|---|---|---|---|
| 安い | `gpt-6-luna` | `claude-haiku-5.5` | `mai-code-2-flash` | — |
| 中くらい | `gpt-6.1-sol` | `claude-sonnet-5.6` | `mai-code-2` | `gemini-4-hydrogen` |
| 高い | — | — | — | `gemini-4-neon` |
| さらに高い | — | `claude-opus-5.6` | — | `gemini-4-carbon` |

- 安いモデルを選ぶときは、まず `mai-code-2-flash` を最初に検討する。
- 中くらいのモデルを選ぶときは、まず `mai-code-2` を最初に検討する。

## 本部長・部長

- 本部長: `claude-opus-5.6`、`gemini-4-neon` のいずれか
- 部長: `gpt-6.1-sol`、`mai-code-2`、`claude-opus-5.6`、`gemini-4-neon` のいずれか。部を作るときに、ミッションの難しさを見て本部長が選ぶ（`create-department --model`）。

## 部員

部長が `add-role --model` で選ぶ。

- 複雑な作業: `gpt-6.1-sol`、`mai-code-2`、`claude-opus-5.6`、`gemini-4-neon` のいずれか
- Office文書（pptx・docx・xlsxなど）の作成: `mai-code-2`、`claude-sonnet-5.6`、`claude-opus-5.6` のいずれか。見た目重視なら上位モデルも検討する。
- 美しい文章: `gemini-4-neon`
- 単純な作業: 安いモデルから選ぶ（まず `mai-code-2-flash` を検討する）。

## 部員の構成

- 部を立ち上げるとき、部長はミッションから必要な役割を考えて部員を作る。3名以上を目安とする（必須ではない）。上限は1部10名で、超えるときは本部長の承認が必要。人数は必要最小限にする。
- アイデア出しや他者レビューでは、違うファミリー（GPT・Claude・MAI・Gemini）を積極的に組み合わせる。レビューは、制作した部員と違うファミリーの部員に任せるのがよい。
- 同じ役割を違うモデルで複数置いてもよい。部員IDにはモデル名を入れず、`design-a`・`design-b` や観点の名前で区別する。
- 選んだモデルと理由は、ラン記録か本部長への事後報告に一言残す。
