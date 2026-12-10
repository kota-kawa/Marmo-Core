# 並行作業（git worktree）の運用

サブエージェントと git worktree は別の判断軸である。「作業を独立分割できるか」でサブエージェントを、
「作業ツリーを共有すると壊れるか」で worktree を判断する。

## 分けるかどうか

- **サブエージェントを使う**: 読み取りのみの調査・レビュー、または担当ファイルを重複なく分割できる
  編集。調査・実装・レビューを分けるときは役割ごとに別の担当にし、各担当にはその役割に必要な情報
  だけを渡し、同じファイルを同時に編集させない。複数の担当に分けるときは、着手前に「誰の成果物を
  誰にどの形式で渡すか」「何が揃ったら次を始めてよいか」「最終判定は誰か」を決めて依頼文に書く。
  最終判定はユーザーで、エージェント間の判断の不一致はユーザーに上げる。
- **worktree を使う**（いずれか該当時）: 並列作業が同じ生成物（`CHANGELOG.md` の Unreleased、
  `marmo_core/__init__.py` の `__all__`、`benchmarks/results/*.json`、`tests/fixtures/compat/`）に
  触る／別 PR に分けるべき変更を同時に進める／破棄する可能性のある大規模リファクタ／作業ツリーに
  ユーザーの未コミット変更がある。
- **worktree を使わない**: 数ファイル規模の変更。
- 並行数の上限は「担当ファイルが重複しないこと」で決める。

## 作る

```bash
git -C /path/to/Marmo-Core fetch origin
git -C /path/to/Marmo-Core worktree add /path/to/workspace/.worktrees/core-<topic> -b <type>/<topic> origin/main
cd /path/to/workspace/.worktrees/core-<topic>
python -m pip install -e '.[dev]'        # editable install は worktree ごとに必要
```

- worktree はワークスペース直下の `.worktrees` ディレクトリにまとめ、絶対パスで作る。`-C` を付けた
  `worktree add` に相対パスを渡すと、リポジトリの中に作られる。
- 作る前に `git worktree list` を見て、マージ済みの worktree が残っていたら先に片付ける。
- `.env` は git 管理外なので新しい worktree には無い。モック LLM のテストとベンチマークの
  非 LLM 構成は `.env` 無しで動く。実モデルの確認が要る作業だけ、`.env.example` を見て
  必要な変数を **環境変数として** 渡す（`.env` をコピーして中身を読まない）。
- `resources/skills`（ベンチマークコーパス）も git 管理外。必要なら
  `run_benchmark.py --resources <path>` で元の checkout のディレクトリを指す。

## 分ける単位

- 1 worktree = 1 ブランチ = 1 PR。着手前に決め、途中で思いつきで分割しない。
- 同時に走る作業が同じファイルを編集する予定なら、worktree を増やしても解決しない。
  片方を待たせる。衝突しやすいファイル: `CHANGELOG.md` の `## [Unreleased]`、
  `marmo_core/__init__.py` の `__all__`、`marmo_core/kernel.py`、`benchmarks/README.md`、
  `benchmarks/results/*.json`、`AGENTS.md` の文書一覧。
- 並列作業中は担当 worktree の外を触らない。他の作業への依存が判明したら止めてユーザーに
  報告する。

## 共有される状態

- **ベンチマーク結果**: 2 つの worktree が同じ `benchmarks/results/<name>.json` を書くと
  後勝ちになる。結果を更新する作業は同時に 1 つ。`--output` で別名に書き、比較してから
  正本を更新する。
- **`benchmarks/cache/`**: LLM 応答キャッシュ。場所はスクリプト内の定数で、worktree ごとに
  別ディレクトリになる。キャッシュ命中による決定的な再現が要るなら、元の checkout から
  ディレクトリをコピーする。
- **状態ディレクトリ**: `marmo run --state-dir` の既定はカレントディレクトリ配下。
  worktree ごとに分かれるので衝突しない。
- **ポート・DB**: 本ライブラリは常駐サーバーを持たない。`SQLiteStateStore` はファイル単位。

## 終わったら

```bash
git -C /path/to/workspace/.worktrees/core-<topic> status --porcelain   # 未コミットのファイルが無いことを確かめる
git -C /path/to/Marmo-Core worktree remove /path/to/workspace/.worktrees/core-<topic>
git -C /path/to/Marmo-Core branch -D <type>/<topic>        # PR がマージ済みであることを gh pr view で確かめてから
git -C /path/to/Marmo-Core pull --ff-only                  # 主作業ツリーを origin/main に合わせる
```

- PR がマージされたら、その作業のうちに片付ける。後回しにすると worktree が増え、どれが生きている
  作業か分からなくなる（2026-12-10 の時点で 24 個あり、大半がマージ済みだった）。
- squash マージではブランチが `main` の祖先にならないので、`branch -d` では消せない。
- 未コミットのファイルが残っている場合は、コミットするか、捨ててよいかをユーザーに確認する。
- `research/*` ブランチを消す前に、`Object-Routing-Research` が固定している commit に `exp/` タグが
  付いていることを確かめる（`AGENTS.md` の「文書と作業場所を散らかさない」）。

`main` への連続マージは、直前のマージの CI 完了を待ってから行う（`AGENTS.md`）。
