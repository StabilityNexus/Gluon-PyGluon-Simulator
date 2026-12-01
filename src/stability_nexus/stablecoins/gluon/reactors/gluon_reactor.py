"""The abstract Gluon reactor: reaction interface and sequence execution.

A reactor owns an immutable state object; every reaction computes a new state
from the current one and, when `mutate=True`, adopts it by swapping the
reference. States never change after creation, so earlier results stay valid
forever and any state object is a resumable checkpoint.
"""

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Generic, Sequence

from ..types import (
    Basecoin,
    BasecoinPerNeutron,
    BasecoinPerProton,
    GluonReactorParameters,
    GluonReactorState,
    GluonResult,
    Neutron,
    Proton,
    StateS,
    Tokeons,
)

if TYPE_CHECKING:
    from ..steps import Step


class GluonReactor(ABC, Generic[StateS]):
    """Base class for Gluon reactor variants."""

    _state: StateS

    def __init__(self, state: StateS):
        if state.reserves <= 0:
            raise ValueError(f"reserves must be > 0, got {state.reserves}")
        if state.neutron_circulating_supply <= 0:
            raise ValueError(f"neutron_circulating_supply must be > 0, got {state.neutron_circulating_supply}")
        if state.proton_circulating_supply <= 0:
            raise ValueError(f"proton_circulating_supply must be > 0, got {state.proton_circulating_supply}")
        self._state = state

    @property
    def state(self) -> StateS:
        return self._state

    @property
    @abstractmethod
    def parameters(self) -> GluonReactorParameters:
        ...

    # Pricing and inspection helpers.

    @abstractmethod
    def neutron_ratio(self, neutron_target_price: BasecoinPerNeutron) -> float:
        ...

    @abstractmethod
    def normalized_neutron_ratio(self, neutron_target_price: BasecoinPerNeutron) -> float:
        ...

    @abstractmethod
    def neutron_price(self, neutron_target_price: BasecoinPerNeutron) -> BasecoinPerNeutron:
        ...

    @abstractmethod
    def proton_price(self, neutron_target_price: BasecoinPerNeutron) -> BasecoinPerProton:
        ...

    def neutron_volume(self, neutron_target_price: BasecoinPerNeutron, neutrons: Neutron) -> Basecoin:
        return Basecoin(neutrons * self.neutron_price(neutron_target_price))

    def proton_volume(self, neutron_target_price: BasecoinPerNeutron, protons: Proton) -> Basecoin:
        return Basecoin(protons * self.proton_price(neutron_target_price))

    @abstractmethod
    def volume_delta(self, volume: Basecoin, reaction_time: float) -> Basecoin:
        ...

    @abstractmethod
    def beta_decay_plus_fee(self, volume: Basecoin, reaction_time: float) -> float:
        ...

    @abstractmethod
    def beta_decay_minus_fee(self, volume: Basecoin, reaction_time: float) -> float:
        ...

    # Reactions: the action surface. Each takes its typed amount, then the
    # keyword-only neutron_target_price, reaction_time, and mutate flag; each
    # returns the same uniform GluonResult regardless of the mutate value.

    @abstractmethod
    def fission(self, basecoins: Basecoin, *, neutron_target_price: BasecoinPerNeutron, reaction_time: float, mutate: bool = True) -> GluonResult[StateS]:
        ...

    @abstractmethod
    def fusion(self, tokeons: Tokeons, *, neutron_target_price: BasecoinPerNeutron, reaction_time: float, mutate: bool = True) -> GluonResult[StateS]:
        ...

    @abstractmethod
    def beta_decay_plus(self, protons: Proton, *, neutron_target_price: BasecoinPerNeutron, reaction_time: float, mutate: bool = True) -> GluonResult[StateS]:
        ...

    @abstractmethod
    def beta_decay_minus(self, neutrons: Neutron, *, neutron_target_price: BasecoinPerNeutron, reaction_time: float, mutate: bool = True) -> GluonResult[StateS]:
        ...

    def execute_sequence(self, steps: Sequence["Step"], neutron_target_price: BasecoinPerNeutron, reaction_time: float, mutate: bool = True) -> Sequence[GluonResult[StateS]]:
        """Run a chain of typed steps against this reactor.

        Each step delegates to the corresponding single-reaction method, so
        the reactor state advances exactly as it would for individual
        reactions. Steps may carry their own neutron_target_price and
        reaction_time overrides; steps left as None inherit the chain-level
        values passed here.

        With `mutate=True` the chain's final state is adopted (reactor.state
        is results[-1].state_after); with `mutate=False` the reactor keeps its
        original state (reactor.state is results[0].state_before) and the
        per-step results describe the hypothetical chain.

        Reaction times should advance across successive beta decays: volume
        records at the same time never expire from the sliding window.
        """
        if reaction_time <= 0:
            raise ValueError(f"reaction_time must be > 0, got {reaction_time}")

        state_before = self._state
        results: list[GluonResult[StateS]] = [step.run(self, neutron_target_price, reaction_time) for step in steps]
        if not mutate:
            self._state = state_before
        return results
