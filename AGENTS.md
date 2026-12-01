# AGENTS.md

Guidance for AI coding agents working in this repository.

## Overview

`stability-nexus` is a Python simulation library for stability-protocol reactors. The Gluon protocol models fission, fusion, and beta decay on a two-token (neutron/proton) system backed by basecoin reserves; the concrete variant is `GluonWReactor`.

## Commands

The environment is managed with [pixi](https://pixi.sh) and a committed `pixi.lock`. Run everything through `pixi run` — the project's `python`/`pytest` only exist inside the pixi environment.

```bash
pixi install                                                # set up the environment
pixi run typecheck                                          # pyright over src/ and tests/
pixi run test                                               # all tests
pixi run pytest tests/test_gluon_w.py -x -v                 # one file
pixi run pytest tests/test_gluon_w.py::test_fission -x -v   # one test
pixi run build                                              # wheel + sdist into dist/
```

Type checking is pyright (`pixi run typecheck`, configured in `pyproject.toml`); it runs in CI on every PR and push. No linter or formatter is configured.

## Commits and releases

- Verify the current branch (`git branch --show-current`) before committing: the working tree is shared, and the checkout may have moved (e.g. after merging a PR) since you last looked. Never assume it is where you left it.
- Commits are GPG-signed; if signing times out (unanswered passphrase dialog), retry with the user at the keyboard rather than bypassing with `--no-gpg-sign`.
- Commit messages are release-significant: merges to `main` run CI, and conventional commits (`feat`, `fix`, `perf`) cut a version, tag, changelog entry, and PyPI publish automatically via python-semantic-release (configured in `pyproject.toml`). `ci`/`docs`/`test`/`refactor`/`chore` do not bump; a `feat!:` subject or `BREAKING CHANGE:` footer bumps the major version.

## Architecture

- `src` layout: the importable package is `src/stability_nexus/`; protocols live under category subpackages (`src/stability_nexus/<category>/<protocol>/`, e.g. `stablecoins/gluon/`).
- Money values (`Basecoin`, `Neutron`, `Proton`, `BasecoinPerNeutron`, `BasecoinPerProton`) are real runtime types — subclasses of `float` — defined in `stablecoins/gluon/types.py`. Amounts must be wrapped (`Basecoin(100.0)`); reactions reject plain floats with `TypeError`. Every public return value is re-wrapped in its semantic type.
- All value objects (parameters, states, results, steps, `Tokeons`) are frozen dataclasses. `GluonResult` carries `output`, `state_before`, `state_after`, and `leftover` (fusion's unfused excess; zero everywhere else).
- `GluonReactor` (`stablecoins/gluon/reactors/gluon_reactor.py`) is the abstract base, `Generic[StateS]`, owning `_state` (validated and stored by the base `__init__`, exposed through the concrete `state` property). It declares the reaction interface — fission, fusion, beta decays, pricing, fees — plus the concrete `neutron_volume`/`proton_volume` helpers and the sequence loop.
- Reactions are the action surface: each takes its typed amount, then keyword-only `neutron_target_price`, `reaction_time`, and `mutate=True`. A reaction computes a new immutable state from the current one and adopts it (`self._state = new_state`) only when `mutate=True`. The `mutate` flag never changes the result's structure, only what the reactor holds afterwards: with `mutate=True`, `reactor.state is result.state_after`; with `mutate=False`, `reactor.state is result.state_before`. These identity rules are pinned by tests (`test_mutate_identity_contract`, `test_execute_sequence_preview_leaves_reactor_untouched`).
- `GluonWReactor` (`stablecoins/gluon/reactors/gluon_w_reactor.py`) caps the normalized neutron ratio at `min(q, q*)` and sums beta decay volumes in a half-open sliding window `(t - volume_window, t]`, storing `(reaction_time, signed volume)` records in the state's `beta_decay_history` tuple; each beta decay builds a pruned new tuple. Fusion fuses the value-symmetric part of asymmetric tokeons and parks the surplus in `GluonResult.leftover`; supplies drop by the paired amounts only.
- Construction accepts any valid state, including non-empty histories (times must be > 0 and strictly increasing, validated in `GluonWReactor.__init__`): reactors are resumable from checkpoints.
- Sequences (`stablecoins/gluon/steps.py`): a `Step` ABC with `run(reactor, price, time)`, one frozen dataclass subclass per reaction carrying its typed amount plus optional per-step `neutron_target_price`/`reaction_time` overrides (`None` = inherit the chain-level values). `GluonReactor.execute_sequence` is the thin loop — it has zero reaction knowledge; `mutate=False` previews the whole chain by restoring the original state reference. Variant-specific reactions are new `Step` subclasses calling the variant's method; on a reactor without that method they raise `AttributeError` when run.
- Validation raises `ValueError` (values) / `TypeError` (amount types) — not asserts; tests expect those.
- New reactor variants: subclass both the parameters and state dataclasses from `GluonReactorParameters`/`GluonReactorState`, bind the generic via `GluonReactor[YourState]`, and implement the four reactions plus `parameters`. Add variant-specific steps as `Step` subclasses.

A `GluonZReactor` variant (damped ratio, exponentially decaying volume) is preserved on the `feat/gluon-z-reactor` branch pending clarification of its paper — look there before reimplementing.

## Adding a new protocol

1. Create `src/stability_nexus/<category>/<protocol>/` with `__init__.py`; shared types go in a `types.py` in that package. Add a `src/stability_nexus/<category>/__init__.py` if the category is new.
2. Follow the Gluon pattern for reactors: abstract base, concrete implementations, parameter/state dataclass hierarchy.
3. Export public symbols through the protocol's `__init__.py`.
4. Add tests under `tests/test_<protocol>.py`.
