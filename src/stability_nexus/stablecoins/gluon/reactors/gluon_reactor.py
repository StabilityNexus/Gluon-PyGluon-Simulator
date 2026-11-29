from abc import ABC, abstractmethod
from typing import Generic, Sequence

from ..types import *

class GluonReactor(ABC, Generic[StateS, ReactionR]):
    
    def __init__(self, state: StateS):
        assert state.reserves > 0
        assert state.neutron_circulating_supply > 0
        assert state.proton_circulating_supply > 0
    
    @property
    @abstractmethod
    def parameters(self) -> GluonReactorParameters:
        ...
    
    @property
    @abstractmethod
    def state(self) -> StateS:
        ...
    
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
        
    @abstractmethod
    def fission(self, basecoins: Basecoin) -> Tokeons:
        ...
            
    @abstractmethod
    def fusion(self, tokeons: Tokeons) -> Basecoin:
        ...
        
    def neutron_volume(self, neutron_target_price: BasecoinPerNeutron, neutrons: Neutron) -> Basecoin:
        return neutrons * self.neutron_price(neutron_target_price)
    
    def proton_volume(self, neutron_target_price: BasecoinPerNeutron, protons: Proton) -> Basecoin:
        return protons * self.proton_price(neutron_target_price)
    
    @abstractmethod
    def volume_delta(self, volume: Basecoin, reaction_time: float) -> Basecoin:
        ...
    
    @abstractmethod
    def beta_decay_plus_fee(self, reaction_time: float, volume: Basecoin) -> float:
        ...
        
    @abstractmethod
    def beta_decay_minus_fee(self, reaction_time: float, volume: Basecoin) -> float:
        ...
        
    @abstractmethod
    def beta_decay_plus(self, neutron_target_price: BasecoinPerNeutron, reaction_time: float, protons: Proton) -> Neutron:
        ...
         
    @abstractmethod
    def beta_decay_minus(self, neutron_target_price: BasecoinPerNeutron, reaction_time: float, neutrons: Neutron) -> Proton:
        ...
        
    @abstractmethod
    def execute(self, reaction: ReactionR, balance: Basecoin | Tokeons | Proton | Neutron, neutron_target_price: BasecoinPerNeutron, reaction_time: float) -> GluonExecution[StateS]:
        ...
    
    def execute_sequence(self, sequence: Sequence[ReactionR], user_state: GluonUserState, neutron_target_price: BasecoinPerNeutron, reaction_time: float) -> GluonUserState:
        """Execute a chain of reactions at once against a user state.

        Each reaction consumes the user's entire holding of its input (all
        basecoins for fission, all neutrons and protons for fusion, all
        protons for beta decay plus, all neutrons for beta decay minus) and
        credits its output to the user state, which is updated in place and
        returned. The whole chain runs at one target price and reaction time,
        and each step dispatches through this reactor's `execute`, so the
        reactor state advances exactly as it would for individual reactions.
        Fusion is subject to the reactor's symmetry requirement: fusing
        asymmetric holdings raises.

        Each step is dispatched by `_execute_sequence_reaction`, which
        variants override to support additional reactions.
        """
        assert reaction_time > 0

        for reaction in sequence:
            self._execute_sequence_reaction(reaction, user_state, neutron_target_price, reaction_time)

        return user_state
    
    def _execute_sequence_reaction(self, reaction: ReactionR, user_state: GluonUserState, neutron_target_price: BasecoinPerNeutron, reaction_time: float) -> None:
        """Dispatch one sequence step, updating the user state in place.

        The default handles the four shared reactions, matched by member
        NAME so that variant reaction enums redeclaring them (per the
        variant recipe) route here as well. Matching the name rather than
        the member also keeps `reaction` at ReactionR: a match on the enum
        value would narrow it to a literal type, which is not assignable
        back into execute's ReactionR parameter.

        Variants with additional reactions override this method: handle
        the extras, and delegate everything else to super().
        """
        match reaction.name:
            case "FISSION":
                execution = self.execute(reaction, user_state.basecoins, neutron_target_price, reaction_time)
                tokeons = execution.reactor_output
                assert isinstance(tokeons, Tokeons)
                user_state.basecoins = 0.0
                user_state.neutrons += tokeons.neutrons
                user_state.protons += tokeons.protons

            case "FUSION":
                execution = self.execute(reaction, Tokeons(user_state.neutrons, user_state.protons), neutron_target_price, reaction_time)
                basecoins = execution.reactor_output
                assert isinstance(basecoins, Basecoin)
                user_state.neutrons = 0.0
                user_state.protons = 0.0
                user_state.basecoins += basecoins

            case "BETA_DECAY_PLUS":
                execution = self.execute(reaction, user_state.protons, neutron_target_price, reaction_time)
                neutrons = execution.reactor_output
                assert isinstance(neutrons, Neutron)
                user_state.protons = 0.0
                user_state.neutrons += neutrons

            case "BETA_DECAY_MINUS":
                execution = self.execute(reaction, user_state.neutrons, neutron_target_price, reaction_time)
                protons = execution.reactor_output
                assert isinstance(protons, Proton)
                user_state.neutrons = 0.0
                user_state.protons += protons

            case _:
                raise NotImplementedError(f"sequence execution does not support reaction: {reaction!r}; extend _execute_sequence_reaction in the variant for additional reactions")
