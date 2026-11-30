"""Typed steps: notation for chains of Gluon reactions.

Each step class pairs a reaction with its typed amount, plus optional
per-step `neutron_target_price` / `reaction_time` overrides; overrides left
as None inherit the chain-level values passed to `execute_sequence`. Steps
are inert data until run, and every step runs to the same uniform
`GluonResult`.

A variant-specific reaction is a new `Step` subclass whose `run` calls the
variant's reaction method; on a reactor without that method it fails loudly
with an `AttributeError` when run.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING, TypeVar

from .types import (
    Basecoin,
    BasecoinPerNeutron,
    GluonResult,
    Neutron,
    Proton,
    Tokeons,
)

if TYPE_CHECKING:
    from .reactors import GluonReactor

_T = TypeVar("_T")


def _resolve(step_value: _T | None, chain_value: _T) -> _T:
    """A step override of None means: inherit the chain-level value."""
    return chain_value if step_value is None else step_value


class Step(ABC):
    """One reaction in a sequence, runnable against any Gluon reactor."""

    @abstractmethod
    def run(self, reactor: "GluonReactor", neutron_target_price: BasecoinPerNeutron, reaction_time: float) -> GluonResult:
        """Execute this step against `reactor` at the given price and time."""


@dataclass(frozen=True)
class FissionStep(Step):
    """Fission: convert basecoins into neutrons and protons."""

    basecoins: Basecoin
    neutron_target_price: BasecoinPerNeutron | None = None
    reaction_time: float | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.basecoins, Basecoin):
            raise TypeError(f"FissionStep takes Basecoin, got {type(self.basecoins).__name__}")

    def run(self, reactor: "GluonReactor", neutron_target_price: BasecoinPerNeutron, reaction_time: float) -> GluonResult:
        return reactor.fission(
            self.basecoins,
            neutron_target_price=_resolve(self.neutron_target_price, neutron_target_price),
            reaction_time=_resolve(self.reaction_time, reaction_time),
        )


@dataclass(frozen=True)
class FusionStep(Step):
    """Fusion: convert tokeons back into basecoins.

    Value-asymmetric tokeons fuse their smaller side; the surplus rides home
    in the step result's `leftover`.
    """

    tokeons: Tokeons
    neutron_target_price: BasecoinPerNeutron | None = None
    reaction_time: float | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.tokeons, Tokeons):
            raise TypeError(f"FusionStep takes Tokeons, got {type(self.tokeons).__name__}")

    def run(self, reactor: "GluonReactor", neutron_target_price: BasecoinPerNeutron, reaction_time: float) -> GluonResult:
        return reactor.fusion(
            self.tokeons,
            neutron_target_price=_resolve(self.neutron_target_price, neutron_target_price),
            reaction_time=_resolve(self.reaction_time, reaction_time),
        )


@dataclass(frozen=True)
class BetaDecayPlusStep(Step):
    """Beta decay plus: convert protons into neutrons."""

    protons: Proton
    neutron_target_price: BasecoinPerNeutron | None = None
    reaction_time: float | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.protons, Proton):
            raise TypeError(f"BetaDecayPlusStep takes Proton, got {type(self.protons).__name__}")

    def run(self, reactor: "GluonReactor", neutron_target_price: BasecoinPerNeutron, reaction_time: float) -> GluonResult:
        return reactor.beta_decay_plus(
            self.protons,
            neutron_target_price=_resolve(self.neutron_target_price, neutron_target_price),
            reaction_time=_resolve(self.reaction_time, reaction_time),
        )


@dataclass(frozen=True)
class BetaDecayMinusStep(Step):
    """Beta decay minus: convert neutrons into protons."""

    neutrons: Neutron
    neutron_target_price: BasecoinPerNeutron | None = None
    reaction_time: float | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.neutrons, Neutron):
            raise TypeError(f"BetaDecayMinusStep takes Neutron, got {type(self.neutrons).__name__}")

    def run(self, reactor: "GluonReactor", neutron_target_price: BasecoinPerNeutron, reaction_time: float) -> GluonResult:
        return reactor.beta_decay_minus(
            self.neutrons,
            neutron_target_price=_resolve(self.neutron_target_price, neutron_target_price),
            reaction_time=_resolve(self.reaction_time, reaction_time),
        )
