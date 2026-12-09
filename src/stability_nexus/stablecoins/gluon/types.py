"""Gluon protocol types: money wrappers, parameters, reactor states, and results.

Money values are real runtime types (`Basecoin`, `Neutron`, `Proton`, and the
price types), so the reaction an amount belongs to is expressed by its type
rather than remembered by the caller. Every public return value is wrapped in
its semantic type; the library re-tags at every boundary.
"""

from dataclasses import dataclass
from typing import Generic, TypeVar


class Basecoin(float):
    """Reserve currency amounts."""


class Neutron(float):
    """Neutron token amounts."""


class Proton(float):
    """Proton token amounts."""


class BasecoinPerNeutron(float):
    """Neutron prices: basecoins per neutron."""


class BasecoinPerProton(float):
    """Proton prices: basecoins per proton."""


@dataclass(frozen=True)
class Tokeons:
    """A neutron/proton pair."""

    neutrons: Neutron
    protons: Proton


@dataclass(frozen=True)
class GluonReactorParameters:
    """Parameters shared by every Gluon reactor variant."""

    critical_neutron_ratio: float
    fission_fee: float
    fusion_fee: float
    beta_decay_fee_slope: float
    beta_decay_fee_intercept: float

    def __post_init__(self) -> None:
        if not 0 < self.critical_neutron_ratio < 1:
            raise ValueError(f"critical_neutron_ratio must be in (0, 1), got {self.critical_neutron_ratio}")
        if not 0 <= self.fission_fee < 1:
            raise ValueError(f"fission_fee must be in [0, 1), got {self.fission_fee}")
        if not 0 <= self.fusion_fee < 1:
            raise ValueError(f"fusion_fee must be in [0, 1), got {self.fusion_fee}")
        if self.beta_decay_fee_slope < 0:
            raise ValueError(f"beta_decay_fee_slope must be >= 0, got {self.beta_decay_fee_slope}")
        if not 0 <= self.beta_decay_fee_intercept < 1:
            raise ValueError(f"beta_decay_fee_intercept must be in [0, 1), got {self.beta_decay_fee_intercept}")


@dataclass(frozen=True)
class GluonWReactorParameters(GluonReactorParameters):
    """Parameters of the Gluon W reactor."""

    # Length of the time window over which beta decay volumes are summed.
    volume_window: float

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.volume_window <= 0:
            raise ValueError(f"volume_window must be > 0, got {self.volume_window}")


@dataclass(frozen=True)
class GluonReactorState:
    """The immutable state of a Gluon reactor.

    States never change after creation: reactions compute a new state object
    and the reactor swaps its reference. Any state object is therefore a
    resumable checkpoint, and before/after snapshots are just two objects.
    """

    reserves: Basecoin
    neutron_circulating_supply: Neutron
    proton_circulating_supply: Proton


@dataclass(frozen=True)
class GluonWReactorState(GluonReactorState):
    """The immutable state of a Gluon W reactor."""

    # Prior beta decay reactions as (reaction_time, signed volume) records.
    # A positive volume is a beta decay plus (protons in); a negative volume
    # is a beta decay minus (neutrons in). Times must be strictly increasing.
    beta_decay_history: tuple[tuple[float, Basecoin], ...] = ()


StateS = TypeVar("StateS", bound=GluonReactorState)


@dataclass(frozen=True)
class GluonResult(Generic[StateS]):
    """The outcome of one reaction.

    `state_before` and `state_after` are immutable state objects, so a result
    is a permanent before/after record. The `mutate` flag of the reaction
    never changes this structure, only what the reactor holds afterwards:
    with `mutate=True` the reactor adopts `state_after` (reactor.state is
    result.state_after); with `mutate=False` it keeps `state_before`.

    `leftover` carries the unfused excess when fusion receives
    value-asymmetric tokeons: the smaller side is fused and the surplus rides
    home here, never consumed by the reactor. It is zero for every other
    reaction.
    """

    output: Tokeons | Basecoin | Neutron | Proton
    state_before: StateS
    state_after: StateS
    leftover: Neutron | Proton = Neutron(0.0)
