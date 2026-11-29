from enum import Enum
from typing import cast

import pytest

from stability_nexus.stablecoins.gluon.reactors import GluonWReactor
from stability_nexus.stablecoins.gluon.types import (
    BasecoinPerNeutron,
    GluonUserState,
    GluonWReaction,
    GluonWReactorParameters,
    GluonWReactorState,
    Tokeons,
)

RESERVES = 1_000_000.0
NEUTRON_SUPPLY = 500_000.0
PROTON_SUPPLY = 500_000.0
VOLUME_WINDOW = 10.0

def make_reactor(**parameter_overrides):
    parameters = GluonWReactorParameters(
        critical_neutron_ratio=0.5,
        fission_fee=0.01,
        fusion_fee=0.01,
        beta_decay_fee_slope=0.1,
        beta_decay_fee_intercept=0.005,
        volume_window=VOLUME_WINDOW,
        **parameter_overrides,
    )
    state = GluonWReactorState(
        reserves=RESERVES,
        neutron_circulating_supply=NEUTRON_SUPPLY,
        proton_circulating_supply=PROTON_SUPPLY,
        beta_decay_history=[],
    )
    return GluonWReactor(parameters, state)

def assert_history(actual, expected):
    assert len(actual) == len(expected)
    for (actual_time, actual_volume), (expected_time, expected_volume) in zip(actual, expected):
        assert actual_time == pytest.approx(expected_time)
        assert actual_volume == pytest.approx(expected_volume)

def test_construction_requires_genesis_state():
    parameters = make_reactor().parameters
    state = GluonWReactorState(
        reserves=RESERVES,
        neutron_circulating_supply=NEUTRON_SUPPLY,
        proton_circulating_supply=PROTON_SUPPLY,
        beta_decay_history=[(1.0, 100.0)],
    )
    with pytest.raises(AssertionError):
        GluonWReactor(parameters, state)

def test_neutron_ratio():
    reactor = make_reactor()
    assert reactor.neutron_ratio(1.0) == pytest.approx(0.5)
    assert reactor.neutron_ratio(0.5) == pytest.approx(0.25)
    assert reactor.neutron_ratio(1.6) == pytest.approx(0.8)

def test_normalized_neutron_ratio():
    reactor = make_reactor()
    # below the critical ratio: the raw ratio passes through
    assert reactor.normalized_neutron_ratio(0.5) == pytest.approx(0.25)
    # at and above the critical ratio: hard cap at q*
    assert reactor.normalized_neutron_ratio(1.0) == pytest.approx(0.5)
    assert reactor.normalized_neutron_ratio(1.6) == pytest.approx(0.5)

def test_neutron_price():
    reactor = make_reactor()
    # while q <= q* the neutron price is pegged to the target price
    assert reactor.neutron_price(0.5) == pytest.approx(0.5)
    assert reactor.neutron_price(1.0) == pytest.approx(1.0)
    # above the target price the neutron price is pinned at the cap
    assert reactor.neutron_price(1.6) == pytest.approx(0.5 * (RESERVES / NEUTRON_SUPPLY))
    assert reactor.neutron_price(1.6) < 1.6

def test_proton_price():
    reactor = make_reactor()
    assert reactor.proton_price(1.0) == pytest.approx(1.0)
    assert reactor.proton_price(0.5) == pytest.approx(0.75 * (RESERVES / PROTON_SUPPLY))
    # while the neutron ratio is capped, the proton price is pinned at (1 - q*) R / Sp
    assert reactor.proton_price(1.6) == pytest.approx(0.5 * (RESERVES / PROTON_SUPPLY))

def test_fission():
    reactor = make_reactor()
    tokeons = reactor.fission(100.0)
    assert tokeons.neutrons == pytest.approx(0.99 * 100.0 * (NEUTRON_SUPPLY / RESERVES))
    assert tokeons.protons == pytest.approx(0.99 * 100.0 * (PROTON_SUPPLY / RESERVES))
    # fission is pure
    assert reactor.state.reserves == RESERVES

def test_fusion():
    reactor = make_reactor()
    basecoins = reactor.fusion(Tokeons(50.0, 50.0))
    assert basecoins == pytest.approx(0.99 * 50.0 * (RESERVES / NEUTRON_SUPPLY))

def test_fusion_requires_symmetric_tokeons():
    reactor = make_reactor()
    with pytest.raises(AssertionError):
        reactor.fusion(Tokeons(50.0, 51.0))

def test_volume_delta_at_genesis():
    reactor = make_reactor()
    assert reactor.volume_delta(100.0, 1.0) == pytest.approx(100.0)

def test_volume_delta_sums_the_window():
    reactor = make_reactor()
    reactor.execute(GluonWReaction.BETA_DECAY_PLUS, 1000.0, 1.0, 1.0)

    # the volume is recorded at the pre-reaction proton price (Pp = 1.0)
    assert_history(reactor.state.beta_decay_history, [(1.0, 1000.0)])

    # a reaction within the window sees both volumes
    assert reactor.volume_delta(500.0, 5.0) == pytest.approx(1500.0)

def test_volume_delta_expires_old_reactions():
    reactor = make_reactor()
    reactor.execute(GluonWReaction.BETA_DECAY_PLUS, 1000.0, 1.0, 1.0)

    # the window is half-open, (t - T, t]: a record at exactly t - T is excluded
    assert reactor.volume_delta(500.0, 11.0) == pytest.approx(500.0)
    # a record just inside the window still counts
    assert reactor.volume_delta(500.0, 10.5) == pytest.approx(1500.0)
    # beyond the window the prior volume no longer counts
    assert reactor.volume_delta(500.0, 11.5) == pytest.approx(500.0)

def test_beta_decay_plus_fee_at_genesis():
    reactor = make_reactor()
    assert reactor.beta_decay_plus_fee(1.0, 100_000.0) == pytest.approx(0.005 + 0.1 * 0.1)

def test_beta_decay_plus_fee_is_capped_at_one():
    reactor = make_reactor()
    assert reactor.beta_decay_plus_fee(1.0, 20_000_000.0) == pytest.approx(1.0)

def test_beta_decay_minus_fee_at_genesis_is_intercept_only():
    reactor = make_reactor()
    assert reactor.beta_decay_minus_fee(1.0, 100_000.0) == pytest.approx(0.005)

def test_beta_decay_plus_at_genesis():
    reactor = make_reactor()
    # Pn = Pp = 1.0 at the critical ratio, so the fee is the only cost
    neutrons = reactor.beta_decay_plus(1.0, 1.0, 1000.0)
    assert neutrons == pytest.approx((1 - 0.0051) * 1000.0)

def test_beta_decay_minus_at_genesis():
    reactor = make_reactor()
    protons = reactor.beta_decay_minus(1.0, 1.0, 1000.0)
    assert protons == pytest.approx(0.995 * 1000.0)

def test_beta_decay_minus_fee_grows_with_prior_minus_volume():
    reactor = make_reactor()
    reactor.execute(GluonWReaction.BETA_DECAY_MINUS, 1000.0, 1.0, 1.0)

    # the prior minus volume is in the window; a smaller minus now flips the
    # balance negative, so this reaction pays more than the intercept
    protons = reactor.beta_decay_minus(1.0, 5.0, 500.0)

    # pre-reaction state: Sn = 499_000 (Pn = 1.0), Sp = 500_995
    pn = 0.499 * RESERVES / (NEUTRON_SUPPLY - 1000.0)
    pp = (1 - 0.499) * RESERVES / (PROTON_SUPPLY + 995.0)
    fee = 0.005 + 0.1 * (500.0 / RESERVES)
    assert protons == pytest.approx((1 - fee) * 500.0 * (pn / pp))

def test_execute_fission():
    reactor = make_reactor()
    execution = reactor.execute(GluonWReaction.FISSION, 100.0, 1.0, 1.0)
    tokeons = execution.reactor_output
    assert isinstance(tokeons, Tokeons)
    assert tokeons.neutrons == pytest.approx(49.5)
    assert tokeons.protons == pytest.approx(49.5)
    assert reactor.state.reserves == pytest.approx(RESERVES + 100.0)
    assert reactor.state.neutron_circulating_supply == pytest.approx(NEUTRON_SUPPLY + 49.5)
    assert reactor.state.proton_circulating_supply == pytest.approx(PROTON_SUPPLY + 49.5)
    assert execution.reactor_state is reactor.state
    # fission does not touch the beta decay history
    assert reactor.state.beta_decay_history == []

def test_execute_fusion():
    reactor = make_reactor()
    execution = reactor.execute(GluonWReaction.FUSION, Tokeons(50.0, 50.0), 1.0, 1.0)
    assert execution.reactor_output == pytest.approx(99.0)
    assert reactor.state.reserves == pytest.approx(RESERVES - 99.0)
    assert reactor.state.neutron_circulating_supply == pytest.approx(NEUTRON_SUPPLY - 50.0)
    assert reactor.state.proton_circulating_supply == pytest.approx(PROTON_SUPPLY - 50.0)
    assert execution.reactor_state is reactor.state

def test_execute_beta_decay_plus():
    reactor = make_reactor()
    execution = reactor.execute(GluonWReaction.BETA_DECAY_PLUS, 1000.0, 1.0, 1.0)
    assert execution.reactor_output == pytest.approx(994.9)
    assert reactor.state.neutron_circulating_supply == pytest.approx(NEUTRON_SUPPLY + 994.9)
    assert reactor.state.proton_circulating_supply == pytest.approx(PROTON_SUPPLY - 1000.0)
    # the volume is recorded once, at the pre-reaction proton price
    assert_history(reactor.state.beta_decay_history, [(1.0, 1000.0)])

def test_execute_beta_decay_minus():
    reactor = make_reactor()
    execution = reactor.execute(GluonWReaction.BETA_DECAY_MINUS, 1000.0, 1.0, 1.0)
    assert execution.reactor_output == pytest.approx(995.0)
    assert reactor.state.neutron_circulating_supply == pytest.approx(NEUTRON_SUPPLY - 1000.0)
    assert reactor.state.proton_circulating_supply == pytest.approx(PROTON_SUPPLY + 995.0)
    # the beta decay minus volume enters the window negatively
    assert_history(reactor.state.beta_decay_history, [(1.0, -1000.0)])

def test_execute_prunes_expired_history():
    reactor = make_reactor()
    reactor.execute(GluonWReaction.BETA_DECAY_PLUS, 1000.0, 1.0, 1.0)

    # a beta plus beyond the window: the expired record is pruned and the
    # fee only sees the current volume
    execution = reactor.execute(GluonWReaction.BETA_DECAY_PLUS, 1000.0, 1.0, 12.0)

    # pre-reaction state at t = 12: Sn = 500_994.9 (capped at q*), Sp = 499_000
    sn = NEUTRON_SUPPLY + 994.9
    sp = PROTON_SUPPLY - 1000.0
    q = min(1.0 * sn / RESERVES, 0.5)
    pn = q * RESERVES / sn
    pp = (1 - q) * RESERVES / sp
    pv = 1000.0 * pp
    fee = 0.005 + 0.1 * (pv / RESERVES)

    assert execution.reactor_output == pytest.approx((1 - fee) * 1000.0 * (pp / pn))
    assert_history(reactor.state.beta_decay_history, [(12.0, pv)])

@pytest.mark.parametrize("reaction,balance", [
    (GluonWReaction.FISSION, 100.0),
    (GluonWReaction.FUSION, Tokeons(50.0, 50.0)),
    (GluonWReaction.BETA_DECAY_PLUS, 100.0),
    (GluonWReaction.BETA_DECAY_MINUS, 100.0),
])
def test_execute_requires_positive_reaction_time(reaction, balance):
    reactor = make_reactor()
    with pytest.raises(AssertionError):
        reactor.execute(reaction, balance, 1.0, 0.0)

def test_execute_fission_requires_a_numeric_balance():
    reactor = make_reactor()
    with pytest.raises(AssertionError):
        reactor.execute(GluonWReaction.FISSION, Tokeons(50.0, 50.0), 1.0, 1.0)

def test_execute_fusion_requires_tokeons():
    reactor = make_reactor()
    with pytest.raises(AssertionError):
        reactor.execute(GluonWReaction.FUSION, 100.0, 1.0, 1.0)

class _ForeignReaction(Enum):
    NOT_A_GLUON_REACTION = 99

def test_execute_rejects_unhandled_reactions():
    # Defense in depth: a reaction value outside the reactor's dispatch
    # raises instead of silently returning None. The cast bypasses the
    # static signature, which only admits GluonWReaction members.
    reactor = make_reactor()
    foreign = cast(GluonWReaction, _ForeignReaction.NOT_A_GLUON_REACTION)
    with pytest.raises(ValueError):
        reactor.execute(foreign, 100.0, 1.0, 1.0)

def test_execute_sequence_round_trip():
    reactor = make_reactor()
    user_state = GluonUserState(basecoins=100.0, neutrons=0.0, protons=0.0)
    sequence: list[GluonWReaction] = [GluonWReaction.FISSION, GluonWReaction.FUSION]

    result = reactor.execute_sequence(sequence, user_state, 1.0, 1.0)

    # fission mints symmetric tokeons; fusion returns them minus both fees
    m_n = 49.5 * (1_000_100.0 / 500_049.5)
    assert result is user_state
    assert result.basecoins == pytest.approx(0.99 * m_n)
    assert result.neutrons == pytest.approx(0.0)
    assert result.protons == pytest.approx(0.0)
    # the reactor state advanced exactly as individual reactions would
    assert reactor.state.reserves == pytest.approx(1_000_100.0 - 0.99 * m_n)
    assert reactor.state.neutron_circulating_supply == pytest.approx(NEUTRON_SUPPLY)
    assert reactor.state.proton_circulating_supply == pytest.approx(PROTON_SUPPLY)

def test_execute_sequence_beta_decay_plus():
    reactor = make_reactor()
    user_state = GluonUserState(basecoins=0.0, neutrons=0.0, protons=1000.0)

    result = reactor.execute_sequence([GluonWReaction.BETA_DECAY_PLUS], user_state, 1.0, 1.0)

    # the same conversion as a single beta decay plus, fee included
    assert result.protons == pytest.approx(0.0)
    assert result.neutrons == pytest.approx(994.9)
    assert reactor.state.neutron_circulating_supply == pytest.approx(NEUTRON_SUPPLY + 994.9)
    assert reactor.state.proton_circulating_supply == pytest.approx(PROTON_SUPPLY - 1000.0)

def test_execute_sequence_empty_is_noop():
    reactor = make_reactor()
    user_state = GluonUserState(basecoins=100.0, neutrons=5.0, protons=7.0)
    sequence: list[GluonWReaction] = []

    result = reactor.execute_sequence(sequence, user_state, 1.0, 1.0)

    assert result is user_state
    assert result.basecoins == pytest.approx(100.0)
    assert result.neutrons == pytest.approx(5.0)
    assert result.protons == pytest.approx(7.0)
    assert reactor.state.reserves == RESERVES

def test_execute_sequence_fusion_of_asymmetric_holdings_raises():
    reactor = make_reactor()
    user_state = GluonUserState(basecoins=0.0, neutrons=50.0, protons=60.0)

    # the reactor's symmetry requirement propagates through the sequence
    with pytest.raises(AssertionError):
        reactor.execute_sequence([GluonWReaction.FUSION], user_state, 1.0, 1.0)

def test_execute_sequence_rejects_unsupported_reactions():
    reactor = make_reactor()
    user_state = GluonUserState(basecoins=100.0, neutrons=0.0, protons=0.0)
    foreign = cast(GluonWReaction, _ForeignReaction.NOT_A_GLUON_REACTION)

    with pytest.raises(NotImplementedError):
        reactor.execute_sequence([foreign], user_state, 1.0, 1.0)

def test_execute_sequence_extension_hook():
    # The variant extension contract: override the per-reaction hook,
    # handle the additional reaction, delegate the rest to super().
    class ExtendedWReactor(GluonWReactor):

        def _execute_sequence_reaction(self, reaction: GluonWReaction, user_state: GluonUserState, neutron_target_price: BasecoinPerNeutron, reaction_time: float) -> None:
            if reaction == cast(GluonWReaction, _ForeignReaction.NOT_A_GLUON_REACTION):
                user_state.neutrons += 1.0
            else:
                super()._execute_sequence_reaction(reaction, user_state, neutron_target_price, reaction_time)

    base = make_reactor()
    reactor = ExtendedWReactor(base.parameters, base.state)
    foreign = cast(GluonWReaction, _ForeignReaction.NOT_A_GLUON_REACTION)

    # the additional reaction routes to the override
    user_state = GluonUserState(basecoins=0.0, neutrons=0.0, protons=0.0)
    result = reactor.execute_sequence([foreign], user_state, 1.0, 1.0)
    assert result.neutrons == pytest.approx(1.0)

    # shared reactions still route through the default via super()
    user_state = GluonUserState(basecoins=100.0, neutrons=0.0, protons=0.0)
    sequence: list[GluonWReaction] = [GluonWReaction.FISSION, foreign]
    result = reactor.execute_sequence(sequence, user_state, 1.0, 1.0)
    assert result.basecoins == pytest.approx(0.0)
    assert result.neutrons == pytest.approx(49.5 + 1.0)
    assert result.protons == pytest.approx(49.5)
