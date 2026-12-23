# 開発規約

コードを変更する作業の規約の正本。該当する節を着手前に確認する。全体像は `ARCHITECTURE.md`、契約の変更は
`contracts-and-compatibility.md`、過去の失敗は `lessons_from_history.md`。


## 検証の入口

| 作業 | 確認 |
|---|---|
| 開始 | `git fetch origin main`、`git status -sb -uall`、`git worktree list`。主ツリーは編集せず最新の origin/main から担当ツリーを作る |
| 編集・push | 対象を絞って確認し、`python3 scripts/verify.py --static` で文書、設定、凍結物、制限ファイルを点検する |
| PR 前 | 意図した変更をコミットし、基準を取り込んで `python3 scripts/verify.py`。クリーンな状態で成功したときだけ worktree の Git 管理領域に HEAD とベース SHA を記録する |
| PR 作成・マージ直前 | 再取得後に `python3 scripts/verify.py --require <対象の完全なSHA>`。作成前は push 先、マージ前は GitHub の PR head と照合。別のベースは全工程で `--base <ref>` を指定。合格はマージ許可を意味しない |
| レビュー | `git diff origin/main...HEAD` で実際の PR 全体を渡す。修正や競合解消後は検査と変更箇所のレビューをやり直す |

フックは clone ごとに `git config --get core.hooksPath` を確認し、未設定なら `git config core.hooksPath .githooks` で有効化する。
既存設定は上書きしない。push 対象の先端ごとに検査し、主ブランチへの直接 push は止める。
Claude Code のフックは明示的な秘密ファイル操作と未検証の PR 操作を一部検出する補助。別クライアントや間接操作にも効く保証はない。
環境ファイルやリンクは上書きしない。例外、監査ログ、キャッシュ、スナップショット、添付物にも実際の秘密や非公開データを残さない。
凍結一覧は `scripts/frozen.json` の Git blob ID で照合する。除外や基準の変更でエラーを消さない。AGENTS.md は150行以内にし、詳細はこの文書または知見の索引に置く。


開発用 extra を導入した Python 3.11 以上の環境を有効化する。静的検査には依存方向、循環、モデル・実行呼び出し数も含む。
全検査では実入力、Ruff、mypy、配布対象、全 unittest を確認。配布内容の変更時は build と成果物検査も行う。Docker と他の Python 版、wheel 単独の動作は別環境で記録する。
公開 API や信頼境界が変わるなら互換性、変更履歴、権限・副作用、再開時の記録まで確認する。実行時依存には開発ツールを加えない。

### AI 呼び出しと影響範囲

| 入口 | 判断と後続の確認 |
|---|---|
| `marmo_core/llm_routing.py` | HyDE、再順位、カタログ検索から集合選択まで。候補、説明の短縮、未知 ID、棄権・上申、制約違反、余分な資源を見る |
| `marmo_core/decomposition.py`、`marmo_core/planner.py` | 依頼分割と計画。未宣言の必要資源、否定、曖昧さ、誤った権限拡大を確認する |
| `marmo_core/kernel.py`、`marmo_core/providers.py` | モデルに届くツール、応答解釈、実行前後のポリシー、HITL、費用、失敗時の挙動を確認する |

`python scripts/check_prompts.py` は合成入力の実リクエストを照合する。意図した変更だけ `--write` で更新し、差分と下流の評価を確認する。
本番入力や正解を例に追加しない。未見の言い換え、似た語でも目的が違う依頼、日英、権限差を対にして比較する。
失敗時は最初に外れた処理、見逃した理由、同じ判断を使う他経路を確認する。次の手法が増えたときに必要な変更も見積もり、共通の判断は担当モジュールに置く。

## プロジェクト構成

- `marmo_core/`: ライブラリ本体。単一パッケージ、サブパッケージは `sample_resources/` のみ。
- `tests/`: `unittest`（pytest は使っていない）。`tests/test_<module>.py` がモジュールに対応する。
  横断的な表面ごとのテストもある（`test_v1.py`、`test_v03.py`、`test_compatibility.py`、
  `test_security_boundaries.py`、`test_provider_compat.py`、`test_release_readiness.py`、
  `test_repo_checks.py`）。
- `benchmarks/`: 実測スイート。`Object-Routing-Research` から実行するのが本筋で、
  ここにはライブラリの主張を検証する最小構成と、コミットされた結果 JSON を置く。
- `scripts/`: CI が呼ぶ検査。`tools/`: 開発者専用ユーティリティ。
- 配布物: sdist と wheel は `MANIFEST.in` と `check-manifest` で内容を管理する。
  Docker イメージは `Dockerfile` が `marmo_core`、`examples`、`resources`、`scripts`、`tests`
  だけをコピーし、コンテナ内でテストを回す。

## コマンド

```bash
python -m pip install -e '.[dev]'                 # 開発環境
python -W error::ResourceWarning -m unittest discover -s tests   # 全テスト（約 10 秒）
python -W error::ResourceWarning -m unittest tests.test_kernel   # モジュール単位
python3.11 -m venv /tmp/marmo-py311 && /tmp/marmo-py311/bin/pip install -e . \
  && /tmp/marmo-py311/bin/python -W error::ResourceWarning -m unittest discover -s tests   # 最低対応バージョン
ruff check marmo_core tests scripts tools
mypy marmo_core
python scripts/release_check.py                   # バージョン整合と CHANGELOG
python scripts/check_doc_paths.py                 # 文書内のパス参照
python scripts/check_env_documentation.py         # .env.example と環境変数の読み取り
check-manifest                                    # 追跡ファイルと sdist の一致
python -m build && python -m twine check dist/* && check-wheel-contents dist/*.whl
docker build --tag marmo-core:ci . && docker run --rm marmo-core:ci python -m unittest discover -s tests
marmo validate resources/memory resources/tools resources/agents   # サンプルリソース
```

手元の既定の Python が `requires-python` の下限（現在 3.11）より新しい場合は、PR 前に下限の
インタープリタでも全テストを回す。標準ライブラリの挙動（argparse の引数の解釈など）は版で変わり、
新しい版でだけ通るテストは CI の下限のジョブで初めて落ちる。下限のインタープリタが無い環境では、
その旨を PR 本文に書き、CI の該当ジョブの結果を確認してからレビューを依頼する。

CI（`.github/workflows/ci.yml`）は Python 3.11〜3.14 でテストを回し、3.14 で静的検査と
リリース検査、Docker ジョブを実行する。PR を作る前にこれらを全部ローカルで通す。

## 実装規約

- **実行時依存は最小限に保ち、増やす前にユーザーの確認を取る。** 現在の依存は `python-dotenv` のみ
  （`docs/decisions/0007-minimal-runtime-dependencies-with-user-approval.md`）。HTTP は `urllib`、YAML 風の
  フロントマターは自前パーサ、永続化は JSONL と `sqlite3`。外部モデル（fastembed など）は
  `benchmark` extra に隔離し、コアは `EmbeddingProvider` / `CrossEncoderProvider` の
  ABC だけを持つ。
- **`from __future__ import annotations`** を全実装モジュールで使う（`__init__.py` と `_version.py` を除く）。型ヒントは `mypy marmo_core`
  が通る範囲で付ける。`py.typed` を同梱しているので、公開 API の型は利用者に見える。
- **例外は `errors.py` の階層に載せる。** プロバイダ由来は `ProviderError` /
  `ProviderHTTPError`、入力由来は `ToolInputError`。Kernel の実行ループから例外を外に
  出さない（タスクを `failed` で終端し、監査ログを書く）。
- **秘密の扱いは `secrets.py` に集約する。** 伏せ字パターンを他の場所に複製しない。
  エラーメッセージ、ログ、監査レコード、resume ヒントに値を出す経路は
  `redact_credentials` を通す。
- **決定性。** テストとベンチマークは実ネットワークに出ない。プロバイダは `transport`
  を注入でき、ベンチマークの LLM 応答はファイルキャッシュで再現する。
  `HashingEmbeddingProvider` はオフラインの代替であって意味検索ではない。
- **ゲートはバイパス経路を作らない。** activation / execution / output の 3 ゲートと
  `SafetyInspector`、HITL エスカレーションが制御点。候補プールを広げる・スコアを変える
  変更をしても、ゲートを迂回する道を作らない（`docs/threat-model.md`）。
- **無言の成功を作らない。** 一致なし、Tool がモデルに届かない、壊れた JSON、モデル
  呼び出しの失敗は、`detail`、警告、`--strict` の失敗のいずれかで表に出す。
- **設定は `.env` と引数の二段。** 環境変数はコンストラクタで明示引数が無いときだけ
  `environment.py` のヘルパーで読む。新しい変数は `.env.example` に同じ変更で書く。
- **サンプルリソース**は `python:` 参照で標準ライブラリ実装に解決し、実際に必要な権限と
  副作用だけを宣言し、ファイルアクセスはカレントディレクトリ内に閉じる。

## 命名

- モジュールは責務の名詞（`retriever.py`、`selector.py`、`policy.py`）。研究案の記号
  （案A〜案I）はコードに持ち込まず、`benchmarks/README.md` と ADR で対応付ける。
- リソース id は `<kind>.<namespace>.<name>`（`tool.marmo.samples.read-text`）。ドットを
  含むため wire 上では `ToolNameCodec` でエンコードされる。
- 環境変数は `OPENAI_*` / `ANTHROPIC_*` / `BENCHMARK_*` / `MARMO_*` の接頭辞。
- CLI フラグは `--kebab-case`、繰り返し指定する許可リストは単数形（`--allow-side-effect none
  --allow-side-effect read`）。
- テストメソッド名は挙動を文で書く（`test_strict_fails_when_no_callable_reached_the_model`）。
- 文書に書く `marmo` コマンドは、オプションを先、位置引数を最後にまとめる
  （`marmo inspect --format json <id> <path>`）。CLI はオプションの後ろのパスも受け付けるが、書き方を揃える。

## 責務分割

- 検索（`Retriever`）は候補の **順序と関連度** を決める。選択（`SetSelector`）は
  **制約充足と集合** を決める。実行可否は **ゲート** が決める。層をまたいで判断を持ち込まない
  （例: Retriever に権限フィルタをハードコードすると escalate 能力が壊れる。
  `benchmarks/README.md` の Policy アブレーション）。
- Kernel は束ね役であり、アルゴリズムを持たない。新しい手法は拡張ポイント
  （`ARCHITECTURE.md` 5 章）に差し込む。
- `ExecutionEvaluator` と `CaseBasedRouter` は Kernel の外で合成する。組み込むなら ADR。

## テスト方針

- 修正には回帰テストを付け、修正を戻すとそのテストが落ちることを確認する。
- モックだけで完結する変更でも、プロバイダとの wire 形式に触るなら固定した HTTP 応答
  （`transport` 差し替え）でリクエスト本文とエラー処理を検証する。
- 契約（公開 API、リソース定義、状態ファイル）は `tests/fixtures/compat/` の凍結物で守る。
  凍結物は書き換えず、新バージョンのディレクトリを足す。
- 同梱サンプル、examples、CLI は実際に実行するテストで守る（`test_resource_samples.py`、
  `test_v2_examples.py`、`test_cli_release.py`）。
- 全テストは 10 秒強なので、PR 前は必ず全体を回す。個別実行は開発中の反復用。

## サブエージェントの指定

- **モデルと effort**: Claude Code では、その時点で利用可能な最新の Sonnet を `model` に指定し、
  `effort: "high"` を使う。Codex では、その時点で利用可能な最新の Luna を `model` に指定し、
  `reasoning_effort: "max"` を使う。Claude Code に、この指定を済ませたエージェント定義
  （`sonnet-high`）がある環境では、それを使えばよい。
- **レビュー用サブエージェント**: `Agent` ツールの `general-purpose`（読み取り専用にしたい
  場合は `Explore`）。渡すものは、スコープ（何を変えるべき変更か）、差分（`git diff main...HEAD`
  または PR 番号）、チェックリスト（要件を満たす／スコープ外の変更が無い／不要なコードが無い／
  テストが通る／禁止事項に触れない）。実装担当の意図や経緯は渡さない。
- **調査用サブエージェント**: `Explore`。ファイルの場所と事実の収集に使い、判断はさせない。
- **LLM 代替サブエージェント（AI 出力の品質確認）**: `general-purpose`。変更前後の
  プロンプトやツール定義に同じ入力を与え、出力の差を比較させる。本番モデルの挙動を再現する
  ものではないので、結論ではなく差分の観察として PR に書く。
- 役割ごとに担当を分け、同じファイルを同時に編集させない。最終判定はユーザー。分けるかどうかの
  判断基準と、担当間の受け渡しの決め方は `parallel_work.md` の「分けるかどうか」。

## AI 出力の品質確認

対象: プロンプト文言（`kernel.py` のシステムプロンプト、`llm_routing.py` の HyDE / 再ランク /
集合選択プロンプト、`planner.py`）、ツール定義の組み立て（`compiler.py`、`providers.py`）、
会話フレームの構築、プロバイダのリクエスト形、検索・選択・ルーティングのスコアと既定値
（`retriever.py`、`semantic.py`、`selector.py`、`graph_routing.py`、`hierarchy.py`、`rerank.py`、
`adaptive.py`）。

手順:

1. **固定応答テスト**: `tests/test_provider_compat.py` の方式で transport を差し替え、
   送信本文（ツール名のエンコード、`max_tokens` の選択、メッセージ順序）と、400 / 401 /
   タイムアウト時の挙動を検証する。これが CI の合否条件。
2. **ベンチマーク前後比較**（検索・選択・ルーティングに触る場合）: `benchmarks/` の該当
   スイートを `main` と作業ブランチで同じ環境・同じ引数で実行し、hit@k / MRR / recall@k /
   Set F1 / abstain・escalate 精度 / レイテンシを表にして PR 本文に書く。結果 JSON を更新
   するなら `benchmarks/README.md` の数値も揃える。第1層の関連度成分を変えた場合は、第2層
   （集合選択）の Coverage と abstain/escalate 精度まで見る
   （`docs/decisions/0003-absolute-relevance-and-bm25f.md`）。スコアの尺度を変えたら、
   ベンチマークスクリプトの既定しきい値も同じ PR で更新する。
3. **実モデル確認**（プロンプトやリクエスト形に触る場合）: OpenAI 互換または Anthropic の
   実モデルで、README に載っているコマンドと `examples/*.py` を変更前後で実行し、
   完走の有無、選ばれたリソース、終了コード、監査ログの kind 列を PR 本文に書く。
   応答は再現しないので CI には入れない。
4. **LLM 代替サブエージェントによる比較**（実モデルが使えない場合の補助）: 同じ入力で
   変更前後のプロンプトを評価させ、差分の観察を PR 本文に書く。

限界: いずれもモデルの確率的な挙動を保証しない。「テストが通った」ではなく「何をどの入力で
確認し、何を確認できていないか」を書く。

## 資料一覧

各行は「パス／内容の区分／いつ参照するか、または何に使わないか」の型で書く。

- `README.md`／公開向けの概要・インストール・Quickstart・CLI と `.env` の使い方／利用者視点の説明を確認・修正するとき。内部設計の正本としては扱わず、実装との差分が見つかった場合は公開向け説明として修正する。
- `ARCHITECTURE.md`／レイヤー構成、`Kernel.run_goal` と CLI のリクエスト経路、契約と境界、拡張ポイントをまとめた内部設計の正本／複数モジュールにまたがる変更で、必要な章を読む。
- `docs/knowledge/development_conventions.md`／プロジェクト構成、ビルド・テストコマンド、実装規約、命名、責務分割、テスト方針、サブエージェントの指定、AI 出力の品質確認／コードを変更する作業の規約の正本。該当する節を着手前に確認する。
- `docs/knowledge/README.md`／再利用可能な知見の索引／調べ物の出発点。作業ログや一時的な状態は追加しない。
- `docs/knowledge/debugging.md`／実モデル・検索・CLI・パッケージングの不具合の切り分け手順／動作がおかしいときの最初の手がかり。
- `docs/knowledge/contracts-and-compatibility.md`／公開 API、リソース定義、状態ファイル、監査ログ、CLI 終了コードの互換性契約と変更手順／これらの表面に触る変更の前に読む。
- `docs/knowledge/parallel_work.md`／サブエージェントと git worktree で作業を分ける判断基準と、分けた後の運用手順／並行作業をするときに読む。
- `docs/knowledge/experiment_runbook.md`／実験の段取り、評価設計の約束、クラウドセッション（Claude Code、Codex）とローカル PC での LLM・計算資源・長時間ジョブの扱いの違い、クラウドで詰まったこととうまくいった進め方の記録／ベンチマークや評価実験を始める・再開する前に読む。
- `docs/knowledge/lessons_from_history.md`／git 履歴と PR から抽出した過去の失敗と教訓／同じ轍を踏まないために、該当領域を触る前に読む。
- `docs/task-sufficient-routing.md`／研究用の要求充足・集合選択・最終文脈検査の契約と制限／GoalAwareSetSelector と依存保持 compiler を利用・変更するとき。
- `docs/threat-model.md`／信頼境界・想定脅威・リリース前レビューの記録／権限、副作用、ポリシー、シークレット、HITL に触る変更で読む。
- `docs/connectors.md`、`docs/local-resource-packages.md`／利用者向けマニュアル／実装の責務や内部挙動を確認する資料としては使わない。
- `benchmarks/README.md`／ベンチマークの実行方法、シナリオ設計、測定結果と読み方／検索・選択・ルーティングの挙動を変えるときに、比較の基準として読む。数値は隣の `benchmarks/results/*.json` の同一実行から取る。
- `CONTRIBUTING.md`／公開向けの開発環境構築、CI の再現、リリース手順／外部コントリビューターに見せる手順を確認・修正するとき。
- `SECURITY.md`／脆弱性報告の窓口とスコープ／セキュリティ報告の扱いを確認するとき。
- `CHANGELOG.md`／リリースごとの変更履歴（Keep a Changelog 形式）／利用者に見える変更の記録先。過去のパスを含むので、現在のリポジトリ構成の根拠には使わない。
- `.github/BRANCH_PROTECTION.md`／`main` の保護設定と必須 CI チェックの記録／マージ条件や CI ゲートを確認・変更するときに参照する。
- `.github/PULL_REQUEST_TEMPLATE.md`／PR 本文の型／PR を作るときに埋める。

設計判断（ADR）は `docs/decisions/README.md` が索引である。判断を変更・追加するときは既存 ADR を確認し、理由と影響を更新・記録する。次の対象を変更するときは、先に該当する ADR を読む。

- `docs/decisions/0008-timeout-outcome-is-uncertain.md`／timeout 後の不明な副作用と実行方式の判断／期限切れ処理・回復動作を変更するとき。
- `docs/decisions/0009-task-budget-reservations.md`／タスク予算の単位・予約・精算と再開時の不変条件／予算処理を変更するとき。
- `docs/decisions/0010-execution-snapshot.md`／選択済み Resource と再開時の fingerprint 検証／task resume の実行契約を変更するとき。
- `docs/decisions/0011-agent-execution-backends-and-structured-tasks.md`／Agent backend と dependency-scoped child Kernel の判断／Agent 実行契約を変更するとき。
- `docs/decisions/0012-multi-intent-retrieval-and-coverage-selection.md`／クエリ分解検索とファセット被覆による集合選択の判断と ToolRet での根拠／`DecomposedRetriever`・`CoverageSetSelector` や集合サイズの決め方を変更するとき。
- `docs/decisions/0014-gate-aware-selection.md`／ゲートが必ず拒否する候補を Selector が選ばず escalate の理由にもしない判断（opt-in）と、既定化を見送った根拠／`SelectionContext.policy`、`static_denials`、`Kernel(gate_aware_selection)` を変更するとき。
- `docs/decisions/0015-execution-right-and-call-journal.md`／タスクの実行権（排他）、呼び出しジャーナル、キャンセル後の終端状態、予算予約の原子性の判断／`StateStore.execution`、`call` event、`closed_calls`、`Kernel._transition` を変更するとき。
- `docs/decisions/0016-mcp-gateway-outside-the-kernel.md`／MCP ゲートウェイ（`MCPGatewayServer`、`marmo mcp-serve`）が Kernel の外で通すゲートと、承認が要る操作を拒否する判断／`mcp_server.py`、または Kernel の候補プール・制約適用・Tool 実行の手順を変更するとき。
