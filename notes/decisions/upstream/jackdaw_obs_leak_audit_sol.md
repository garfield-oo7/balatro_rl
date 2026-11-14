# Upstream jackdaw observation-leak audit

## Upstream HEAD

Audited on **14 November 2026, SGT**, using a fresh clone of
<https://github.com/TylerFlar/jackdaw-balatro> at `/tmp/jackdaw_audit_upstream`.

| Item | Observed value |
|---|---|
| Default branch | `dev` (`gh repo view` and `origin/HEAD`) |
| HEAD | [`7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc`](https://github.com/TylerFlar/jackdaw-balatro/commit/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc), “Release 0.2.6” |
| HEAD author and commit time | **12 November 2026, 10:32:12 SGT**; both git timestamps are `2026-11-11T18:32:12-08:00` |
| Remote branches | Only `dev` and `main`; both point to that HEAD. Confirmed with `git ls-remote --heads origin`, not just the checked-out branch. |
| Latest release tag | `v0.2.6`, which peels to the same HEAD |
| Comparison tag | `v0.2.3`, peeled commit `cb8bb1be5c7ba9be60a7c3826f787419bc4202f3` |

**Finding: all four specified mechanisms remain at HEAD. No public report or fix of those exact mechanisms was found.** A related face-down-card report and fix exist, but address direct use of hidden hand cards in hand analysis, rather than the remaining discard, exact-deck, Stone-base or per-copy-count paths.

This is a source-and-history audit, not an executed reproduction. The real-game visibility premises are those in the supplied draft, read with:

```bash
git -C /home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade show HEAD:notes/decisions/rust_port/shop09/upstream_issue_draft.md
```

That checkout's HEAD was `a88d8f2ae154495e5679373b171ee702415f6fa5`. No cargo, Python, pytest, pip, uv or maturin command was run. No existing project file was changed, and nothing was committed, pushed or posted to GitHub.

## Leak-by-leak verdict

Status labels refer to the **specific mechanism in the question**: **(a) reported** but not fixed; **(b) fixed**; **(c) neither** a matching report nor a fix found. “Neither” is a bounded public-search finding, not proof that nobody has discussed it privately or in a deleted branch.

All file links below are pinned to the audited HEAD.

| Leak | Status | Evidence at HEAD and prior-report assessment |
|---|---|---|
| **1. Discard histogram exposes cards discarded face down**, `global[159:211]` | **(c) neither; still present** | [`crates/jackdaw-env/src/observation.rs:760–767`](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/crates/jackdaw-env/src/observation.rs#L760-L767) iterates every card in `areas.discard()` and sets the base suit/rank bin whenever `c.base` exists. There is no visibility-history check or face-down-boss exception. The “histogram” is a binary presence vector, not a multiplicity count. No matching issue/PR was found; the search term `histogram` returned no results. |
| **2. Outs use the exact draw pile after a face-down deal**, `global[230:232]` | **(c) neither for this mechanism; still present** | [`observation.rs:812–833`](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/crates/jackdaw-env/src/observation.rs#L812-L833) takes both numerator and denominator from `areas.deck()`: suit matches at 819–823 and gap-rank matches at 827–831. It does not add unrevealed face-down hand cards to the unknown pool. The aggregate ratios can distinguish hidden allocations when their draw conditions are active; they do not disclose the entire draw pile by themselves. [Issue #25](https://github.com/TylerFlar/jackdaw-balatro/issues/25) and [PR #30](https://github.com/TylerFlar/jackdaw-balatro/pull/30) mention these same output indices, but fix the hand-derived target analysis, not this exact-deck counting path. |
| **3. Stone cards expose hidden base rank/suit in rows, draw proximity and outs** | **(c) neither; all specified paths still present** | [`observation.rs:867–887`](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/crates/jackdaw-env/src/observation.rs#L867-L887) hides a back-facing card but does not special-case a face-up Stone: row columns 0, 1, 2 and 8 read `base.id()`, `base.suit`, rank chips and the base face-card flag. The routine serves both hand and pack rows ([362, 369–372](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/crates/jackdaw-env/src/observation.rs#L354-L372)). `global[227:229]` calls `analyze_draws` at [801–804](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/crates/jackdaw-env/src/observation.rs#L801-L804); [`observation/analysis.rs:285–301`](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/crates/jackdaw-env/src/observation/analysis.rs#L285-L301) explicitly includes Stone bases in suit/rank tallies. The outs filters at [821 and 829](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/crates/jackdaw-env/src/observation.rs#L819-L831) also lack a Stone exclusion. In contrast, best-hand analysis already excludes Stone base ranks at [`analysis.rs:127–129`](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/crates/jackdaw-env/src/observation/analysis.rs#L123-L135). Stone mentions in older PRs concern scoring, pool gates or test coverage, not this disclosure. |
| **4. `times_played` distinguishes otherwise identical-looking copies**, row column 11 | **(c) neither; still present** | [`observation.rs:887`](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/crates/jackdaw-env/src/observation.rs#L887) writes `log.get(base.times_played)` for every face-up playing-card row. Thus copies whose counts differ can be distinguished. The field is also documented as a feature in [`jackdaw/env/observation.py:10–13`](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/jackdaw/env/observation.py#L10-L13). The `times_played` issue/PR search returned no results. |

### History since v0.2.3

This command returned **no commits**:

```bash
git log v0.2.3..HEAD -- crates/jackdaw-env/src/observation.rs crates/jackdaw-env/src/observation/
```

The stronger content check also agrees: the file and the complete analysis directory have identical git object IDs at v0.2.3 and HEAD.

| Object | v0.2.3 and HEAD object ID |
|---|---|
| `crates/jackdaw-env/src/observation.rs` | `63e05ccc3cc61c580ecf3b448a4313453a368e81` |
| `crates/jackdaw-env/src/observation/` tree | `58aef95d53d70542307809a2d1ec75a6a5d324cb` |

`git log --all --` over the same paths found only the earlier port/performance work; the last file change was [`28a25978192ee641f70731b6e9f0a485eabae570`](https://github.com/TylerFlar/jackdaw-balatro/commit/28a25978192ee641f70731b6e9f0a485eabae570). Both current remote branches have the same encoder because their HEADs are identical. The [0.2.4–0.2.6 changelog entries](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/CHANGELOG.md#L8-L75) independently describe observations as unchanged.

### Related issue #25 and merged PR #30: scope matters

[Issue #25](https://github.com/TylerFlar/jackdaw-balatro/issues/25) is closed. [PR #30](https://github.com/TylerFlar/jackdaw-balatro/pull/30) was merged as [`459138e6a286bc023cb8dd3fb572e26df49bcccd`](https://github.com/TylerFlar/jackdaw-balatro/commit/459138e6a286bc023cb8dd3fb572e26df49bcccd) on **23 October 2026, 10:54:45 SGT**, before v0.2.3. Its summary says:

> This PR makes every hand-level feature use only the face-up cards.

The merge diff confirms a face-up filter for best-hand and draw analysis, a face-up numerator for the debuff fraction, and blanked face-down joker rows. It does **not** change discard-history handling, replace the exact draw pile with a player-unknown pool, suppress face-up Stone bases, or remove `times_played`. The draw-outs indices changed because their target suit/ranks began using only visible hand cards; their deck-side counts remained exact.

At current HEAD the earlier fix is visible in [`analysis.rs:123–125`](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/crates/jackdaw-env/src/observation/analysis.rs#L123-L125), [`analysis.rs:292`](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/crates/jackdaw-env/src/observation/analysis.rs#L292), [`observation.rs:835–842`](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/crates/jackdaw-env/src/observation.rs#L835-L842), and [930–934](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/crates/jackdaw-env/src/observation.rs#L930-L934). A future report should acknowledge #25/#30 and explain the residual mechanisms rather than say upstream has never addressed observation leaks.

### Public-search coverage

- Ran `gh issue list -R TylerFlar/jackdaw-balatro --state all --limit 500`: **11 issues**, all closed.
- Ran `gh pr list -R TylerFlar/jackdaw-balatro --state all --limit 500`: **43 PRs**, none open. Searched all issue/PR bodies through the repository REST endpoint as well as the CLI lists.
- Ran individual `gh search issues` queries with `--include-prs --match title,body,comments --limit 500`, without a state restriction, for: `observation`, `leak`, `hidden`, `face-down`, `"face down"`, `flipped`, `stone`, `times_played`, `discard`, `histogram`, `outs`, `information`, `cheat`, `"perfect information"`, and `"player view"`.
- Read #25 and #30, including #30's comment and merge diff. Reviewed matching passages in the other issue/PR bodies. The potentially misleading Stone hits were [#8](https://github.com/TylerFlar/jackdaw-balatro/pull/8) (engine scoring rules), [#11](https://github.com/TylerFlar/jackdaw-balatro/pull/11) (hand-evaluation optimization), [#18](https://github.com/TylerFlar/jackdaw-balatro/pull/18) (Joker pool gates), [#26](https://github.com/TylerFlar/jackdaw-balatro/pull/26) (golden tests), and #30 (hidden enhancements on an already face-down card).
- Retrieved all repository issue/PR conversation comments (**3**) and inline PR review comments (**0**) through paginated REST endpoints; no additional matching report appeared.
- GraphQL reports `hasDiscussionsEnabled: false` and **0 discussions**. There was no enabled discussion forum to search.
- Inspected all advertised remote branch heads (`dev`, `main`) and their encoder history. Deleted branches and private conversations are outside the search.

## Full-information statement

**No explicit observation-wide full-information or player-view contract found** in README, CHANGELOG, CONTRIBUTING or `docs/`. There are narrower statements that need to be preserved in any upstream discussion:

1. [`docs/rl-guide.md:54`](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/docs/rl-guide.md#L52-L63), under “Observations,” says:

   > A fixed-size vector encoding the full game state that isn't tied to a specific card. Includes:

   That phrase is real, but it is not an explicit promise to expose otherwise hidden information. The guide does not define what an agent may know about a back-facing card or a Stone's base.

2. [`jackdaw/env/observation.py:13`](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/jackdaw/env/observation.py#L10-L18) states:

   > A face-down card encodes only ``face down`` and its position.

3. The maintained regression-test contract in [`tests/env/test_observation.py:220–222`](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/tests/env/test_observation.py#L220-L222) says:

   > A face-down card's identity must not reach any part of the observation
   > (issue #25): two states a player cannot tell apart encode identically.

4. [`docs/arena.md:71–75`](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/docs/arena.md#L71-L75) explicitly distinguishes the `smart_agent` house baseline, which reads face-down cards. That is about the baseline's access, not an observation-wide full-information declaration.

**Interpretation:** the face-down tests and accepted #30 fix support player-visible intent in that area. They do not settle the intended treatment of Stone bases or per-card history. Maintainer clarification would still be useful before choosing the compatibility policy for a PR.

## PR-relevant notes

### Contributing rules

- **Branch from and target `dev`.** `main` accepts release merges from `dev` or same-repository `hotfix/*` branches; an enforced `pr-target` workflow rejects other PRs into `main`. Sources: [CONTRIBUTING:7–20](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/CONTRIBUTING.md#L7-L20), [workflow:17–26](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/.github/workflows/pr-target.yml#L17-L26).
- **No issue-first, DCO/sign-off, CLA, or mandatory commit-message style requirement found** in the contribution guide, development guide, PR template or workflows. This is an absence finding, not a maintainer waiver. PRs into `dev` may be squash-merged.
- Engine fixes need regression tests citing the game's Lua lines. Deliberate behavior changes require identifying and explaining changed frozen fixtures. User-visible changes need an “Unreleased” changelog entry. See [CONTRIBUTING:22–44](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/CONTRIBUTING.md#L22-L44) and the [PR checklist](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/.github/pull_request_template.md#L6-L16).
- The explicit version-bump rule is for **action-space** changes (`ACTION_VERSION`); there is no corresponding written observation-version rule. The guide says breaking changes during 0.x take a minor release, while fixes take a patch release ([69–71](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/CONTRIBUTING.md#L69-L71)). An encoder compatibility decision is therefore still needed rather than assuming a flag already exists.

### CI and build commands (read, not executed)

The [CI workflow](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/.github/workflows/ci.yml) runs on pushes and PRs to `main`/`dev`:

| Job | Commands / matrix |
|---|---|
| Python lint/version, Linux, lines 13–27 | `uv sync --dev --no-install-project`; `uv run --no-sync ruff check .`; `uv run --no-sync ruff format --check .`; `uv run --no-sync python scripts/check_version.py` |
| Rust lint/codegen, Linux, Rust 1.98.1, lines 29–43 | `cargo fmt --all --check`; `cargo clippy --workspace --all-targets --locked -- -D warnings`; `cargo xtask codegen --check` |
| Rust tests, Linux and Windows, Rust 1.98.1, lines 45–60 | `cargo test --workspace --exclude jackdaw-py --locked` |
| Python tests, Linux, Python 3.12/3.13/3.14, lines 62–91 | `uv python install <version>`; `uv sync --dev --python <version>` builds the Rust extension through maturin; `uv run pytest --cov=jackdaw --cov-report=term-missing`; an always-run coverage-summary step invokes pytest again with `--cov-report=markdown` and ignores its exit status. |

Pytest's default marker expression excludes `benchmark`, `live` and `lockstep` tests ([pyproject.toml:82–89](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/pyproject.toml#L82-L89)).

The separate [Wheels workflow](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/.github/workflows/wheels.yml) runs on `v*` tags or manual dispatch, not ordinary PRs. It checks versions, uses `PyO3/maturin-action@v1` with `--release --out dist` for Linux x86_64/aarch64, macOS aarch64/x86_64 and Windows x64, and `command: sdist` with `--out dist` for the source distribution. Native Linux x86_64, macOS arm64 and Windows x64 builds also generate/use profiles through `scripts/pgo.sh train`; cross-built targets do not. Tagged runs create a draft GitHub release; the workflow does not publish to PyPI. Python's build backend is maturin ([pyproject.toml:18–28](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/pyproject.toml#L18-L28)).

### Encoder versions and configuration

- There is **one implemented encoder, v1**. [`observation.rs:1–22`](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/crates/jackdaw-env/src/observation.rs#L1-L22) promises bit-for-bit legacy output and mentions a future v2 as the place to fix quirks. It does not implement v2. The [known-limitations section](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/docs/rl-guide.md#L453-L456) repeats the legacy-parity policy.
- **No `encoder_version`, `ObsConfig`/`obs_config`, observation-version selector, or player-view/full-information switch found.** [`Encoder::new()`](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/crates/jackdaw-env/src/observation.rs#L320-L335) accepts no configuration. `encode` and `encode_padded` use the same feature routines; padding is not another visibility mode. [`EnvConfig`](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/crates/jackdaw-env/src/env.rs#L40-L60) controls episode limits, reward, ending on a win and free moves, not observation visibility.
- Python's [`encode_observation(game)`](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/jackdaw/env/observation.py#L145-L153) forwards to [`rust_observation.encode_game`](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/jackdaw/env/rust_observation.py#L70-L72), which calls `game.observation_buffer()`. Snapshot encoding also constructs the same unconfigured Rust encoder ([binding:715–739](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/crates/jackdaw-py/src/lib.rs#L715-L739)).
- The layout is fixed at **235 global floats**, with entity widths **15, 15, 7, 9, 15**. Python checks those widths against `_core._observation_layout()` ([rust_observation.py:32–44](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/jackdaw/env/rust_observation.py#L32-L44)); that is a shape check, not semantic versioning. The Gym layout caps rows at **8, 5, 2, 10, 5** ([env.rs:22–34](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/crates/jackdaw-env/src/env.rs#L22-L34)).
- [`ACTION_VERSION = 2`](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/crates/jackdaw-env/src/lib.rs#L7-L18) versions actions/masks; it is not encoder v2. `jackdaw-env` has no Cargo feature table; `jackdaw-py` has a default `mimalloc` allocator feature, not a visibility feature ([env manifest](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/crates/jackdaw-env/Cargo.toml), [Python-crate manifest:14–25](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/crates/jackdaw-py/Cargo.toml#L14-L25)).

### Encoder tests and fixture implications

| Location at HEAD | What it covers / implication |
|---|---|
| [`tests/env/test_observation.py`](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/tests/env/test_observation.py#L168-L303) | Shape/feature behavior; `TestFaceDownCards` at 168; `TestFaceDownHidesIdentity` at 220. The hidden-hand test at 224–249 changes only the hidden hand card's identity/enhancement. It neither exchanges that card with the deck nor discards it, so it does not exercise leaks 1 or 2. Its Stone variation is face down, not a face-up Stone with a hidden base. |
| [`tests/env/test_rust_observation.py`](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/tests/env/test_rust_observation.py#L1-L7) | Frozen legacy parity: fuzz/scenarios at 113/118, edited snapshots at 194, random states at 368, Python buffer wrapper at 380. Fixtures: `tests/fixtures/env_fuzz.json`, `env_states.json`. Random-card construction explicitly varies `times_played` at [280](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/tests/env/test_rust_observation.py#L268-L280), preserving current behavior rather than asserting it should be hidden. |
| [`crates/jackdaw-env/src/observation.rs:1147+`](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/crates/jackdaw-env/src/observation.rs#L1147) | Rust unit tests for tables/numerics, reused-vs-fresh encoder output at 1304, and analysis parity on rollout states at 1327. |
| [`crates/jackdaw-env/src/observation/analysis.rs:622+`](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/crates/jackdaw-env/src/observation/analysis.rs#L622) | Analysis unit tests: randomized reference comparisons at 751, face-down exclusion at 815, draw runs/gaps at 828 and Ace-low handling at 840. |
| [`tests/env/test_golden_env.py:1–6`](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/tests/env/test_golden_env.py#L1-L6), [`tests/env/test_rust_envs.py:1–8`](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/tests/env/test_rust_envs.py#L1-L8) | Integrated observation/env digest chains, including `tests/fixtures/golden_env.json` and `env_runs.json`. A behavior-changing fix can affect these as well as isolated encoder fixtures. |

The documented process is to review intentional behavior changes, then refreeze the affected records using `scripts/refreeze.py`, identifying what changed and why ([docs/development.md:105–120](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/docs/development.md#L105-L120)). No fixtures were regenerated here.

One implementation detail matters for a future discard fix: snapshots normalize the `deck` and `discard` cards' facing to `front` ([docs/snapshot-schema.md:163](https://github.com/TylerFlar/jackdaw-balatro/blob/7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc/docs/snapshot-schema.md#L159-L163)). A durable player-view fix cannot infer whether a discarded card was previously seen solely from that serialized facing field. Visibility history or an explicitly conservative policy would be needed. This is a source-based design observation, not an implementation recommendation approved by upstream.
