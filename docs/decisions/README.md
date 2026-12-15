# Architecture Decision Records

[English](README.en.md)

重要な技術判断の記録。判断を変更・追加するときは、既存 ADR を確認し、理由と影響を
更新または新しい ADR として記録する。ファイル名は `NNNN-<slug>.md`、状態は
Accepted / Superseded / Deprecated。

| ADR | 判断 | 状態 |
|---|---|---|
| `0001-single-runtime-dependency.md` | 実行時依存は `python-dotenv` のみ。モデル系は extra とプロバイダ ABC で隔離 | Superseded（0007） |
| `0002-research-branches-and-frozen-sha.md` | 研究手法は `research/*` ブランチで実装し、評価は commit SHA を固定して別リポジトリから行う | Accepted |
| `0003-absolute-relevance-and-bm25f.md` | 関連度成分を絶対値にし、SKILL.md 本文を割り引いた BM25F で索引する | Accepted |
| `0004-third-party-skill-corpus-not-redistributed.md` | ベンチマーク用のサードパーティ Skill コーパスは git と配布物から除外する | Accepted |
| `0005-constraints-solved-by-selector-not-llm.md` | 集合選択の制約は宣言メタデータをソルバーで解き、LLM や検索時フィルタに委ねない | Accepted |
| `0006-provider-failures-terminate-the-task.md` | プロバイダ失敗はタスクを `failed` で終端させ、監査ログを残す。CLI 終了コードは 1 | Accepted |
| `0007-minimal-runtime-dependencies-with-user-approval.md` | 実行時依存は最小限に保ち、追加はユーザーに必要性と影響を示して確認を取る | Accepted |
| `0008-timeout-outcome-is-uncertain.md` | timeout 後の副作用を結果不明として扱い、自動再実行しない。停止可能な実行方式を追加する | Accepted |
| `0009-task-budget-reservations.md` | タスク予算を固定し、モデルと Resource の実行前に予約する | Accepted |
| `0010-execution-snapshot.md` | 再開時は保存した選択 Resource と compiled context を検証して復元する | Accepted |
| `0011-agent-execution-backends-and-structured-tasks.md` | Agent を backend で実行し、structured task は宣言 dependency の子 Kernel に委譲する | Accepted |
| `0012-multi-intent-retrieval-and-coverage-selection.md` | 複数意図のゴールは分解して検索し、集合はファセット被覆の限界利得で選ぶ（opt-in、既定値は不変） | Accepted |
| `0014-gate-aware-selection.md` | Selector はゲートが必ず拒否する候補を選ばず、escalate の理由にもしない（opt-in、既定値は不変。0013 は `main` に無い。研究ブランチ「research/requirement-coverage」にある RequirementCoverageSelector の ADR で、状態は Proposed。採用基準を満たさず、`main` には入れていない） | Accepted |
| `0015-execution-right-and-call-journal.md` | タスクの実行権を副作用の前に確保し、呼び出し ID ごとのジャーナルで記録済みの結果を再実行しない | Accepted |
| `0016-mcp-gateway-outside-the-kernel.md` | MCP ゲートウェイは Kernel の外で同じゲートを通し、人の承認が要る操作は拒否する | Accepted |

## 書き方

```markdown
# NNNN. タイトル

- 状態: Accepted
- 日付: YYYY-MM-DD
- 根拠: commit / PR / CHANGELOG の参照

## 文脈
## 判断
## 影響
## 代替案
```

ADR を追加したらこの表を更新する。判断の背景となる実測は `benchmarks/README.md` に、
利用者向けの説明は `CHANGELOG.md` に書き、ADR には判断と理由だけを書く。
