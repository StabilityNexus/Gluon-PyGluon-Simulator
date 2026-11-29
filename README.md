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
    GluonReaction,
    GluonWReactorParameters,
    GluonWReactorState,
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

# Initialize reactor state
state = GluonWReactorState(
    reserves=1000.0,
    neutron_circulating_supply=500.0,
    proton_circulating_supply=500.0,
    beta_decay_history=[],
)

# Create reactor instance
reactor = GluonWReactor(params, state)

# Execute a fission reaction (basecoins -> neutrons + protons)
result = reactor.execute(
    GluonReaction.FISSION,
    balance=100.0,
    neutron_target_price=1.0,
    reaction_time=1.0,
)
print(f"Received: {result.reactor_output}")
print(f"New reserves: {result.reactor_state.reserves}")
```

## The Gluon W Reactor

`GluonWReactor` implements the Gluon W protocol:

- the normalized neutron ratio is capped at the critical ratio (`min(q, q*)`), and
- the beta decay fee is based on the signed sum of beta decay volumes within a sliding time window of length `volume_window`.

A Gluon Z variant (damped ratio, exponentially decaying volume) is planned once its specification is finalized.

## Reactions

The Gluon protocol supports four reaction types:

- **FISSION**: Convert basecoins into neutrons and protons
- **FUSION**: Convert neutrons and protons back into basecoins
- **BETA_DECAY_PLUS**: Convert protons into neutrons
- **BETA_DECAY_MINUS**: Convert neutrons into protons

## Reaction Sequences

`execute_sequence` runs a chain of reactions at once against a user's holdings. Each reaction consumes the user's entire holding of its input and credits its output to the user state, which is updated in place and returned:

```python
from stability_nexus.stablecoins.gluon.types import (
    GluonReaction,
    GluonReactionSequence,
    GluonUserState,
)

sequence: GluonReactionSequence = [GluonReaction.FISSION, GluonReaction.FUSION]
user = GluonUserState(basecoins=100.0, neutrons=0.0, protons=0.0)

# the whole chain runs at one target price and reaction time;
# `user` is updated in place and returned
user = reactor.execute_sequence(sequence, user, neutron_target_price=1.0, reaction_time=1.0)
print(user.basecoins)  # back in basecoins, minus the fission and fusion fees
```

## Types

The library uses type aliases for documentation:

- `Basecoin` - Reserve currency amounts (`float`)
- `Neutron` - Neutron token amounts (`float`)
- `Proton` - Proton token amounts (`float`)
- `BasecoinPerNeutron` - Price ratio (`float`)
- `BasecoinPerProton` - Price ratio (`float`)
- `Tokeons` - A dataclass containing neutrons and protons

## Contributing

If you encounter bugs, need help, or have feature requests:

- Please open an issue in this repository providing detailed information.
- Describe the problem clearly and include any relevant logs or screenshots.

We appreciate your feedback and contributions!

© 2025-2026 The Stable Order.
