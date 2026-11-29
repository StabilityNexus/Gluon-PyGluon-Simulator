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
- Type aliases (`Basecoin`, `Neutron`, `Proton`, `BasecoinPerNeutron`, `BasecoinPerProton`) are plain `float` — documentation only, no type safety. `Tokeons` is a dataclass bundling neutrons + protons. All defined in `stablecoins/gluon/types.py`.
- `GluonUserState` backs `execute_sequence`, which runs a chain of reactions at once against a user's holdings: each reaction consumes the user's entire input holding and credits its output to the user state (updated in place and returned), at one target price and reaction time. The chain is typed `Sequence[ReactionR]`; each step dispatches through the overridable `_execute_sequence_reaction` hook, whose default handles the four shared reactions by member NAME (so variant enums redeclaring them route correctly). Variants with additional reactions override the hook — handle the extras, delegate the rest to super().
- `GluonReactor` (`stablecoins/gluon/reactors/gluon_reactor.py`) is the abstract base parameterized by its state and reaction types (`Generic[StateS, ReactionR]` with `state -> StateS` and `execute -> GluonExecution[StateS]`), declaring the full reaction interface: fission, fusion, beta decays, pricing, fees, and `execute`.
- `GluonWReactor` (`stablecoins/gluon/reactors/gluon_w_reactor.py`) caps the normalized neutron ratio at `min(q, q*)` and sums beta decay volumes in a half-open sliding window `(t - volume_window, t]`, storing `(reaction_time, signed volume)` records in state (`beta_decay_history`); `execute` prunes expired records.
- New reactor variants: subclass both the parameters and state dataclasses from `GluonReactorParameters`/`GluonReactorState`, bind the generic parameters via `GluonReactor[YourState, YourReaction]` (reuse `GluonWReaction`, or declare your own enum for variants with additional reactions — Python enums cannot be subclassed, so a variant enum redeclares the shared reactions it supports), and annotate the `state` property with your state type — the variant's state and reactions are then concretely typed at every boundary, including execution results.
- An `execute` match must cover every member of the variant's reaction enum; a non-exhaustive match (e.g. after adding an enum member) fails typecheck, which CI enforces.
- Construction is genesis-only (W asserts an empty `beta_decay_history`): reactors cannot be resumed from a mid-stream state snapshot.
- The reaction methods are pure; only `execute()` mutates state — in place, and the returned `GluonExecution.reactor_state` is the live state object, not a copy.
- Validation is bare `assert` (stripped under `python -O`); tests expect `AssertionError`.

A `GluonZReactor` variant (damped ratio, exponentially decaying volume) is preserved on the `feat/gluon-z-reactor` branch pending clarification of its paper — look there before reimplementing.

## Adding a new protocol

1. Create `src/stability_nexus/<category>/<protocol>/` with `__init__.py`; shared types go in a `types.py` in that package. Add a `src/stability_nexus/<category>/__init__.py` if the category is new.
2. Follow the Gluon pattern for reactors: abstract base, concrete implementations, parameter/state dataclass hierarchy.
3. Export public symbols through the protocol's `__init__.py`.
4. Add tests under `tests/test_<protocol>.py`.
