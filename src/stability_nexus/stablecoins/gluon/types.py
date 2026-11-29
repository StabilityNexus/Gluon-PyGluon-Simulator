from dataclasses import dataclass
from typing import Sequence, Generic, TypeVar
from enum import Enum, unique

from stability_nexus.types import Basecoin

Neutron = float
Proton = float
BasecoinPerNeutron = float
BasecoinPerProton = float

@dataclass
class Tokeons:
    neutrons: Neutron
    protons: Proton

@dataclass
class GluonReactorParameters:
    critical_neutron_ratio: float
    fission_fee: float
    fusion_fee: float
    beta_decay_fee_slope: float
    beta_decay_fee_intercept: float

@dataclass
class GluonWReactorParameters(GluonReactorParameters):
    # Length of the time window over which beta decay volumes are summed.
    volume_window: float

@dataclass
class GluonReactorState:
    reserves: Basecoin
    neutron_circulating_supply: Neutron
    proton_circulating_supply: Proton

@dataclass
class GluonWReactorState(GluonReactorState):
    # Prior beta decay reactions as (reaction_time, signed volume) records.
    # A positive volume is a beta decay plus (protons in); a negative volume
    # is a beta decay minus (neutrons in).
    beta_decay_history: list[tuple[float, Basecoin]]

@dataclass
class GluonUserState:
    """A user's holdings, convenient to create and update across reactions.

    `execute_sequence` updates it in place as a chain of reactions runs.
    """
    basecoins: Basecoin
    neutrons: Neutron
    protons: Proton

@unique
class GluonReaction(Enum):
    FISSION = 1
    FUSION = 2
    BETA_DECAY_PLUS = 3
    BETA_DECAY_MINUS = 4

# A chain of reactions for `execute_sequence`, which runs the whole chain at
# once against a user state that gets updated. The runtime signature is
# Sequence[ReactionR], so variants with their own reaction enums use their own
# sequence types; this alias names the sequence for the shared GluonReaction
# enum used by GluonWReactor.
GluonReactionSequence = Sequence[GluonReaction]

StateS = TypeVar("StateS", bound=GluonReactorState)
ReactionR = TypeVar("ReactionR", bound=Enum)

@dataclass
class GluonExecution(Generic[StateS]):
    reactor_output: Tokeons | Basecoin | Neutron | Proton
    reactor_state: StateS
