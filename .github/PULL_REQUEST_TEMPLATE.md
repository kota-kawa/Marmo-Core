<!--
タイトル: `<type>: <English summary> / <日本語要約>`
本文は日本語と英語の両方を含める。該当しない節は「該当なし / N/A」と書いて残す。
-->

## 概要 / Summary

<!-- 何を、なぜ変えたか。利用者に見える変化があれば最初に書く。 -->

## 関連 issue / Related issues

<!-- 無ければ「なし / None」 -->

## 変更内容 / Changes

<!-- 実装・方針・Issue の状態が変わって古くなる記述（README、docs、ADR、ロードマップの #35、研究リポジトリの evaluation_plan.md）は、同じ PR で直す。 -->
<!-- Fix in this PR any statement the change makes stale (README, docs, ADRs, the roadmap #35, evaluation_plan.md in the research repository). -->

-

## テスト / Testing

<!-- 実行したコマンドと結果。全体テスト・ruff・mypy・release_check・check_doc_paths・check_env_documentation・check-manifest。実行できなかったものは理由を書く。 -->

```bash
python -W error::ResourceWarning -m unittest discover -s tests
```

## AI 出力・ルーティング品質の確認 / AI output and routing quality

<!-- プロンプト・ツール定義・プロバイダ形式・検索/選択のスコアに触った場合のみ。比較に使った入力、観点、変更前後の指標（ベンチマーク表、実モデルの実行結果）。触っていなければ「該当なし / N/A」。 -->

## 判断が要るところ / Notes for reviewers

<!-- 既定値・終了コード・スコア・公開 API の変化、互換性への影響、レビューで特に見てほしい点。 -->

## 検査対象と影響 / Verification scope and impact

<!-- 検査した head・base SHA、フック、対象外・未実行・スキップ理由、再レビューした変更。
     不具合は原因・見逃し・類似経路・再発防止。変更した責務と廃止した経路、利用者の最終結果。
     AI は未見例、モデル・条件・費用、失敗理由、既存ケースの退行、確認できなかった点。
     Include verified revisions, scope, skips, regressions, final outcomes and any remaining gaps. -->

## レビュー / Review

<!-- レビュー用サブエージェントの結果と反映内容。ドキュメントだけの変更で省略した場合はその旨。 -->
