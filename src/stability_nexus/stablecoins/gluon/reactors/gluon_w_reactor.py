from .gluon_reactor import GluonReactor
from ..types import (
    Basecoin,
    BasecoinPerNeutron,
    BasecoinPerProton,
    GluonExecution,
    GluonWReaction,
    GluonWReactorParameters,
    GluonWReactorState,
    Neutron,
    Proton,
    Tokeons,
)

class GluonWReactor(GluonReactor[GluonWReactorState, GluonWReaction]):
    """Gluon W protocol reactor.

    Two mechanisms distinguish the Gluon W protocol:
    - the normalized neutron ratio is capped at the critical neutron ratio,
      i.e. q(R, Sn) = min(q*, Sn * Pnt / R), and
    - the beta decay volume delta is the signed sum of beta decay volumes
      within a time window of length `volume_window`.
    """

    def __init__(self, parameters: GluonWReactorParameters, state: GluonWReactorState):
        super().__init__(state)
        self._parameters = parameters
        self._state = state
        assert state.beta_decay_history == []

    @property
    def parameters(self) -> GluonWReactorParameters:
        return self._parameters

    @property
    def state(self) -> GluonWReactorState:
        return self._state

    def neutron_ratio(self, neutron_target_price: float) -> float:
        return (neutron_target_price * self._state.neutron_circulating_supply) / self._state.reserves

    def normalized_neutron_ratio(self, neutron_target_price: BasecoinPerNeutron) -> float:
        q = self.neutron_ratio(neutron_target_price)
        q_star = self._parameters.critical_neutron_ratio

        return min(q, q_star)

    def neutron_price(self, neutron_target_price: BasecoinPerNeutron) -> BasecoinPerNeutron:
        return self.normalized_neutron_ratio(neutron_target_price) * (self._state.reserves / self._state.neutron_circulating_supply)

    def proton_price(self, neutron_target_price: BasecoinPerNeutron) -> BasecoinPerProton:
        return (1 - self.normalized_neutron_ratio(neutron_target_price)) * (self._state.reserves / self._state.proton_circulating_supply)

    def fission(self, basecoins: Basecoin) -> Tokeons:
        fee = self._parameters.fission_fee
        sn = self._state.neutron_circulating_supply
        sp = self._state.proton_circulating_supply
        r = self._state.reserves

        neutrons = (1 - fee) * basecoins * (sn / r)
        protons = (1 - fee) * basecoins * (sp / r)

        return Tokeons(neutrons, protons)

    def fusion(self, tokeons: Tokeons) -> Basecoin:
        fee = self._parameters.fusion_fee
        sn = self._state.neutron_circulating_supply
        sp = self._state.proton_circulating_supply
        r = self._state.reserves

        m_n = tokeons.neutrons * (r / sn)
        m_p = tokeons.protons * (r / sp)
        assert(m_n == m_p)

        return (1 - fee) * m_n

    def volume_delta(self, volume: Basecoin, reaction_time: float) -> Basecoin:
        assert reaction_time > 0
        window_start = reaction_time - self._parameters.volume_window

        return volume + sum(v for t, v in self._state.beta_decay_history if t > window_start)

    def beta_decay_plus_fee(self, reaction_time: float, volume: Basecoin) -> float:
        assert reaction_time > 0
        v = self.volume_delta(volume, reaction_time)
        return min(1, self._parameters.beta_decay_fee_intercept + self._parameters.beta_decay_fee_slope*(max(v, 0) / self._state.reserves))

    def beta_decay_minus_fee(self, reaction_time: float, volume: Basecoin) -> float:
        assert reaction_time > 0
        v = self.volume_delta(volume, reaction_time)
        return min(1, self._parameters.beta_decay_fee_intercept + self._parameters.beta_decay_fee_slope*(max(-1*v, 0) / self._state.reserves))

    def beta_decay_plus(self, neutron_target_price: BasecoinPerNeutron, reaction_time: float, protons: Proton) -> Neutron:
        assert reaction_time > 0
        v = self.proton_volume(neutron_target_price, protons)
        fee = self.beta_decay_plus_fee(reaction_time, v)
        pn = self.neutron_price(neutron_target_price)
        pp = self.proton_price(neutron_target_price)

        return (1 - fee) * protons * (pp / pn)

    def beta_decay_minus(self, neutron_target_price: BasecoinPerNeutron, reaction_time: float, neutrons: Neutron) -> Proton:
        assert reaction_time > 0
        v = self.neutron_volume(neutron_target_price, neutrons)
        fee = self.beta_decay_minus_fee(reaction_time, v)
        pn = self.neutron_price(neutron_target_price)
        pp = self.proton_price(neutron_target_price)

        return (1 - fee) * neutrons * (pn / pp)

    def _prune_volume_history(self, reaction_time: float) -> None:
        window_start = reaction_time - self._parameters.volume_window
        self._state.beta_decay_history[:] = [record for record in self._state.beta_decay_history if record[0] > window_start]

    def execute(self, reaction: GluonWReaction, balance: Basecoin | Tokeons | Proton | Neutron, neutron_target_price: BasecoinPerNeutron, reaction_time: float) -> GluonExecution[GluonWReactorState]:
        assert reaction_time > 0

        match reaction:

            case GluonWReaction.FISSION:
                assert isinstance(balance, Basecoin)
                tokeons = self.fission(balance)
                self._state.reserves += balance
                self._state.neutron_circulating_supply += tokeons.neutrons
                self._state.proton_circulating_supply += tokeons.protons
                return GluonExecution(tokeons, self.state)

            case GluonWReaction.FUSION:
                assert isinstance(balance, Tokeons)
                basecoins = self.fusion(balance)
                self._state.reserves -= basecoins
                self._state.neutron_circulating_supply -= balance.neutrons
                self._state.proton_circulating_supply -= balance.protons
                return GluonExecution(basecoins, self.state)

            case GluonWReaction.BETA_DECAY_PLUS:
                assert isinstance(balance, Proton)
                pv = self.proton_volume(neutron_target_price, balance)
                neutrons = self.beta_decay_plus(neutron_target_price, reaction_time, balance)
                self._state.neutron_circulating_supply += neutrons
                self._state.proton_circulating_supply -= balance
                self._prune_volume_history(reaction_time)
                self._state.beta_decay_history.append((reaction_time, pv))
                return GluonExecution(neutrons, self.state)

            case GluonWReaction.BETA_DECAY_MINUS:
                assert isinstance(balance, Neutron)
                nv = -1 * self.neutron_volume(neutron_target_price, balance)
                protons = self.beta_decay_minus(neutron_target_price, reaction_time, balance)
                self._state.neutron_circulating_supply -= balance
                self._state.proton_circulating_supply += protons
                self._prune_volume_history(reaction_time)
                self._state.beta_decay_history.append((reaction_time, nv))
                return GluonExecution(protons, self.state)

            case _:
                raise ValueError(f"unsupported reaction: {reaction!r}")
