# stability-nexus

Stability Nexus multi-protocol simulation library.

## Installation

```bash
pip install stability-nexus
```

## Quick Start

```python
from stability_nexus.stablecoins.gluon.reactors import GluonWReactor
from stability_nexus.stablecoins.gluon.types import (
    Basecoin,
    BasecoinPerNeutron,
    GluonWReactorParameters,
    GluonWReactorState,
    Neutron,
    Proton,
)

# Configure reactor parameters
params = GluonWReactorParameters(
    critical_neutron_ratio=0.5,
    fission_fee=0.01,
    fusion_fee=0.01,
    beta_decay_fee_slope=0.1,
    beta_decay_fee_intercept=0.005,
    volume_window=10.0,
)

# Initialize the immutable reactor state
state = GluonWReactorState(
    reserves=Basecoin(1000.0),
    neutron_circulating_supply=Neutron(500.0),
    proton_circulating_supply=Proton(500.0),
)

# Create reactor instance
reactor = GluonWReactor(params, state)

# Fission: basecoins -> neutrons + protons
result = reactor.fission(
    Basecoin(100.0),
    neutron_target_price=BasecoinPerNeutron(1.0),
    reaction_time=1.0,
)
print(f"Received: {result.output}")
print(f"Reserves before: {result.state_before.reserves}")
print(f"Reserves after:  {result.state_after.reserves}")
```

Every reaction returns the same uniform result, and the `mutate` flag never
changes that structure — it only changes what the reactor holds afterwards:

- `mutate=True` (default): the reactor adopts the new state,
  `reactor.state is result.state_after`.
- `mutate=False`: the reactor is untouched,
  `reactor.state is result.state_before`; the result describes what *would*
  happen.

```python
# Preview a reaction without committing it
preview = reactor.fission(Basecoin(100.0), neutron_target_price=price, reaction_time=1.0, mutate=False)
assert reactor.state is preview.state_before
```

## The Gluon W Reactor

`GluonWReactor` implements the Gluon W protocol:

- the normalized neutron ratio is capped at the critical ratio (`min(q, q*)`), and
- the beta decay fee is based on the signed sum of beta decay volumes within a sliding time window of length `volume_window`.

States are immutable: reactions compute a new state object and the reactor
swaps its reference. Earlier results stay valid forever, and any state object
is a resumable checkpoint — a reactor can be constructed from any valid
state, including one with a non-empty beta decay history.

A Gluon Z variant (damped ratio, exponentially decaying volume) is planned once its specification is finalized.

## Reactions

The Gluon protocol supports four reactions, one method each, all sharing the
same signature shape — a typed amount, then keyword-only arguments:

- **Fission**: `fission(basecoins: Basecoin)` — convert basecoins into neutrons and protons
- **Fusion**: `fusion(tokeons: Tokeons)` — convert tokeons back into basecoins
- **Beta decay plus**: `beta_decay_plus(protons: Proton)` — convert protons into neutrons
- **Beta decay minus**: `beta_decay_minus(neutrons: Neutron)` — convert neutrons into protons

Amounts must be wrapped in their semantic type; passing a plain `float` raises
a `TypeError`, and a non-positive `reaction_time` raises a `ValueError`.

### Fusion and asymmetric tokeons

Fusion requires a value-symmetric tokeon pair (`m_n == m_p` exactly). If the
pair is asymmetric, the smaller side is fused and the surplus rides home in
the result's `leftover`, never consumed by the reactor — supplies drop by
the paired amounts only:

```python
result = reactor.fusion(Tokeons(Neutron(50.0), Proton(60.0)), neutron_target_price=price, reaction_time=2.0)
assert result.leftover == Proton(10.0)  # the excess protons, still yours
```

## Reaction Sequences

Sequences are lists of typed steps. Each step class pairs a reaction with
its typed amount, plus optional per-step `neutron_target_price` /
`reaction_time` overrides; overrides left as `None` inherit the chain-level
values:

```python
from stability_nexus.stablecoins.gluon.steps import (
    BetaDecayPlusStep,
    FissionStep,
    FusionStep,
)

steps = [
    FissionStep(Basecoin(100.0)),                                  # chain defaults
    BetaDecayPlusStep(Proton(1.0)),                                # chain defaults
    BetaDecayPlusStep(Proton(1.0), neutron_target_price=1.2),      # a price move mid-chain
    FusionStep(Tokeons(Neutron(2.0), Proton(2.0)), reaction_time=2.0),  # later in time
]

# one result per step, in order, each with output + before/after states
results = reactor.execute_sequence(steps, neutron_target_price=1.0, reaction_time=1.0)
print(results[-1].state_after)   # == reactor.state

# preview the whole chain without committing anything
preview = reactor.execute_sequence(steps, neutron_target_price=1.0, reaction_time=1.0, mutate=False)
assert reactor.state is preview[0].state_before
```

Reaction times should advance across successive beta decays: volume records
at the same time never expire from the sliding window.

A variant-specific reaction is a new `Step` subclass whose `run` calls the
variant's reaction method; on a reactor without that method it fails loudly
with an `AttributeError` when run.

## Types

Money values are real runtime types (subclasses of `float`), so the reaction
an amount belongs to is expressed by its type rather than remembered by the
caller. Every public return value is wrapped in its semantic type:

- `Basecoin`, `Neutron`, `Proton` — token amounts
- `BasecoinPerNeutron`, `BasecoinPerProton` — prices
- `Tokeons` — a frozen dataclass containing neutrons and protons
- `GluonResult` — a frozen dataclass with `output`, `state_before`, `state_after`, and `leftover`

## Breaking changes in v5

v5 replaces the v4 reaction surface outright:

- the `GluonWReaction` enum and `execute()` are gone — each reaction is a
  method (`fission`, `fusion`, `beta_decay_plus`, `beta_decay_minus`) taking
  its typed amount directly;
- `GluonExecution` is replaced by `GluonResult`, which carries the state
  before and after every reaction plus fusion's `leftover`;
- `GluonUserState` is gone — sequences take explicit typed amounts via the
  step classes (`FissionStep`, `FusionStep`, `BetaDecayPlusStep`,
  `BetaDecayMinusStep`) and return the per-step results;
- type aliases are now real classes: wrap amounts (`Basecoin(100.0)`,
  `Neutron(50.0)`, ...); plain floats are rejected where amounts are
  expected;
- states are frozen and resumable: `beta_decay_history` is a tuple, reactors
  can be constructed from any valid state, and validation raises
  `ValueError`/`TypeError` instead of `AssertionError`.

## Contributing

If you encounter bugs, need help, or have feature requests:

- Please open an issue in this repository providing detailed information.
- Describe the problem clearly and include any relevant logs or screenshots.

We appreciate your feedback and contributions!

© 2025-2026 The Stable Order.
