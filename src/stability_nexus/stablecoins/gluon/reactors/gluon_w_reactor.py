"""The Gluon W protocol reactor."""

from ..types import (
    Basecoin,
    BasecoinPerNeutron,
    BasecoinPerProton,
    GluonResult,
    GluonWReactorParameters,
    GluonWReactorState,
    Neutron,
    Proton,
    Tokeons,
)
from .gluon_reactor import GluonReactor


def _require_amount(amount: object, kind: type, reaction: str) -> None:
    if not isinstance(amount, kind):
        raise TypeError(f"{reaction} takes {kind.__name__}, got {type(amount).__name__}")


def _require_positive_time(reaction_time: float) -> None:
    if reaction_time <= 0:
        raise ValueError(f"reaction_time must be > 0, got {reaction_time}")


def _record_decay(history: tuple[tuple[float, Basecoin], ...], volume_window: float, reaction_time: float, volume: Basecoin) -> tuple[tuple[float, Basecoin], ...]:
    """Prune expired records and append the new one; the history is a tuple."""
    window_start = reaction_time - volume_window
    pruned = tuple(record for record in history if record[0] > window_start)
    return pruned + ((reaction_time, volume),)


class GluonWReactor(GluonReactor[GluonWReactorState]):
    """Gluon W protocol reactor.

    Two mechanisms distinguish the Gluon W protocol:
    - the normalized neutron ratio is capped at the critical neutron ratio,
      i.e. q(R, Sn) = min(q*, Sn * Pnt / R), and
    - the beta decay volume delta is the signed sum of beta decay volumes
      within a time window of length `volume_window`.

    Reactions compute a new immutable state from the current one and adopt it
    when `mutate=True`. Every public money value is returned wrapped in its
    semantic type.

    A reactor can be constructed from any valid state, including one with a
    non-empty beta decay history, so simulations can be resumed from a
    checkpoint.
    """

    def __init__(self, parameters: GluonWReactorParameters, state: GluonWReactorState):
        super().__init__(state)
        self._parameters = parameters

        previous_time = 0.0
        for reaction_time, _volume in state.beta_decay_history:
            if reaction_time <= previous_time:
                raise ValueError(f"beta_decay_history times must be > 0 and strictly increasing, got {reaction_time} after {previous_time}")
            previous_time = reaction_time

    @property
    def parameters(self) -> GluonWReactorParameters:
        return self._parameters

    def neutron_ratio(self, neutron_target_price: BasecoinPerNeutron) -> float:
        return (neutron_target_price * self._state.neutron_circulating_supply) / self._state.reserves

    def normalized_neutron_ratio(self, neutron_target_price: BasecoinPerNeutron) -> float:
        return min(self.neutron_ratio(neutron_target_price), self._parameters.critical_neutron_ratio)

    def neutron_price(self, neutron_target_price: BasecoinPerNeutron) -> BasecoinPerNeutron:
        return BasecoinPerNeutron(self.normalized_neutron_ratio(neutron_target_price) * (self._state.reserves / self._state.neutron_circulating_supply))

    def proton_price(self, neutron_target_price: BasecoinPerNeutron) -> BasecoinPerProton:
        return BasecoinPerProton((1 - self.normalized_neutron_ratio(neutron_target_price)) * (self._state.reserves / self._state.proton_circulating_supply))

    def volume_delta(self, volume: Basecoin, reaction_time: float) -> Basecoin:
        _require_positive_time(reaction_time)
        window_start = reaction_time - self._parameters.volume_window
        return Basecoin(volume + sum(v for t, v in self._state.beta_decay_history if t > window_start))

    def beta_decay_plus_fee(self, volume: Basecoin, reaction_time: float) -> float:
        v = self.volume_delta(volume, reaction_time)
        return min(1, self._parameters.beta_decay_fee_intercept + self._parameters.beta_decay_fee_slope * (max(v, 0) / self._state.reserves))

    def beta_decay_minus_fee(self, volume: Basecoin, reaction_time: float) -> float:
        v = self.volume_delta(volume, reaction_time)
        return min(1, self._parameters.beta_decay_fee_intercept + self._parameters.beta_decay_fee_slope * (max(-v, 0) / self._state.reserves))

    def fission(self, basecoins: Basecoin, *, neutron_target_price: BasecoinPerNeutron, reaction_time: float, mutate: bool = True) -> GluonResult[GluonWReactorState]:
        """Convert basecoins into neutrons and protons.

        Fission is independent of the target price and time; they are part of
        the uniform reaction signature.
        """
        _require_amount(basecoins, Basecoin, "fission")
        _require_positive_time(reaction_time)

        state = self._state
        fee = self._parameters.fission_fee
        neutrons = Neutron((1 - fee) * basecoins * (state.neutron_circulating_supply / state.reserves))
        protons = Proton((1 - fee) * basecoins * (state.proton_circulating_supply / state.reserves))

        new_state = GluonWReactorState(
            reserves=Basecoin(state.reserves + basecoins),
            neutron_circulating_supply=Neutron(state.neutron_circulating_supply + neutrons),
            proton_circulating_supply=Proton(state.proton_circulating_supply + protons),
            beta_decay_history=state.beta_decay_history,
        )
        if mutate:
            self._state = new_state
        return GluonResult(Tokeons(neutrons, protons), state, new_state)

    def fusion(self, tokeons: Tokeons, *, neutron_target_price: BasecoinPerNeutron, reaction_time: float, mutate: bool = True) -> GluonResult[GluonWReactorState]:
        """Convert tokeons back into basecoins.

        The tokeon pair must be value-symmetric (m_n == m_p exactly). If it
        is not, the smaller side is fused and the surplus rides home in the
        result's `leftover`, never consumed by the reactor: supplies drop by
        the paired amounts only.
        """
        _require_amount(tokeons, Tokeons, "fusion")
        _require_positive_time(reaction_time)

        state = self._state
        fee = self._parameters.fusion_fee
        sn = state.neutron_circulating_supply
        sp = state.proton_circulating_supply
        r = state.reserves

        m_n = tokeons.neutrons * (r / sn)
        m_p = tokeons.protons * (r / sp)

        if m_n == m_p:
            paired_neutrons, paired_protons = tokeons.neutrons, tokeons.protons
            fused = m_n
            leftover: Neutron | Proton = Neutron(0.0)
        elif m_n < m_p:
            # All neutrons pair; the excess protons ride home in leftover.
            paired_neutrons = tokeons.neutrons
            paired_protons = Proton(m_n * (sp / r))
            fused = m_n
            leftover = Proton(tokeons.protons - paired_protons)
        else:
            # All protons pair; the excess neutrons ride home in leftover.
            paired_protons = tokeons.protons
            paired_neutrons = Neutron(m_p * (sn / r))
            fused = m_p
            leftover = Neutron(tokeons.neutrons - paired_neutrons)

        basecoins = Basecoin((1 - fee) * fused)

        new_state = GluonWReactorState(
            reserves=Basecoin(r - basecoins),
            neutron_circulating_supply=Neutron(sn - paired_neutrons),
            proton_circulating_supply=Proton(sp - paired_protons),
            beta_decay_history=state.beta_decay_history,
        )
        if mutate:
            self._state = new_state
        return GluonResult(basecoins, state, new_state, leftover)

    def beta_decay_plus(self, protons: Proton, *, neutron_target_price: BasecoinPerNeutron, reaction_time: float, mutate: bool = True) -> GluonResult[GluonWReactorState]:
        """Convert protons into neutrons.

        The proton volume is recorded at the pre-reaction prices, in the
        pruned history, as a positive record.
        """
        _require_amount(protons, Proton, "beta decay plus")
        _require_positive_time(reaction_time)

        state = self._state
        volume = self.proton_volume(neutron_target_price, protons)
        fee = self.beta_decay_plus_fee(volume, reaction_time)
        pn = self.neutron_price(neutron_target_price)
        pp = self.proton_price(neutron_target_price)

        neutrons = Neutron((1 - fee) * protons * (pp / pn))

        new_state = GluonWReactorState(
            reserves=state.reserves,
            neutron_circulating_supply=Neutron(state.neutron_circulating_supply + neutrons),
            proton_circulating_supply=Proton(state.proton_circulating_supply - protons),
            beta_decay_history=_record_decay(state.beta_decay_history, self._parameters.volume_window, reaction_time, volume),
        )
        if mutate:
            self._state = new_state
        return GluonResult(neutrons, state, new_state)

    def beta_decay_minus(self, neutrons: Neutron, *, neutron_target_price: BasecoinPerNeutron, reaction_time: float, mutate: bool = True) -> GluonResult[GluonWReactorState]:
        """Convert neutrons into protons.

        The neutron volume is recorded at the pre-reaction prices, in the
        pruned history, as a negative record.
        """
        _require_amount(neutrons, Neutron, "beta decay minus")
        _require_positive_time(reaction_time)

        state = self._state
        volume = self.neutron_volume(neutron_target_price, neutrons)
        fee = self.beta_decay_minus_fee(volume, reaction_time)
        pn = self.neutron_price(neutron_target_price)
        pp = self.proton_price(neutron_target_price)

        protons = Proton((1 - fee) * neutrons * (pn / pp))

        new_state = GluonWReactorState(
            reserves=state.reserves,
            neutron_circulating_supply=Neutron(state.neutron_circulating_supply - neutrons),
            proton_circulating_supply=Proton(state.proton_circulating_supply + protons),
            beta_decay_history=_record_decay(state.beta_decay_history, self._parameters.volume_window, reaction_time, Basecoin(-volume)),
        )
        if mutate:
            self._state = new_state
        return GluonResult(protons, state, new_state)
