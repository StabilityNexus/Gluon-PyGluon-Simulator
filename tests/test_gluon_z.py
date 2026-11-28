import pytest

from stability_nexus.gluon.reactors import GluonZReactor
from stability_nexus.gluon.reactors.types import (
    GluonReaction,
    GluonZReactorParameters,
    GluonZReactorState,
    Tokeons,
)

RESERVES = 1_000_000.0
NEUTRON_SUPPLY = 500_000.0
PROTON_SUPPLY = 500_000.0

def make_reactor(**parameter_overrides):
    parameters = GluonZReactorParameters(
        critical_neutron_ratio=0.5,
        fission_fee=0.01,
        fusion_fee=0.01,
        beta_decay_fee_slope=0.1,
        beta_decay_fee_intercept=0.005,
        volume_decay_factor=0.5,
        **parameter_overrides,
    )
    state = GluonZReactorState(
        reserves=RESERVES,
        neutron_circulating_supply=NEUTRON_SUPPLY,
        proton_circulating_supply=PROTON_SUPPLY,
        prev_volume_delta=0.0,
        prev_reaction_time=0.0,
    )
    return GluonZReactor(parameters, state)

def genesis_state(**overrides):
    fields = {
        "reserves": RESERVES,
        "neutron_circulating_supply": NEUTRON_SUPPLY,
        "proton_circulating_supply": PROTON_SUPPLY,
        "prev_volume_delta": 0.0,
        "prev_reaction_time": 0.0,
    }
    fields.update(overrides)
    return GluonZReactorState(**fields)

def test_construction_requires_positive_state():
    parameters = make_reactor().parameters
    with pytest.raises(AssertionError):
        GluonZReactor(parameters, genesis_state(reserves=0.0))
    with pytest.raises(AssertionError):
        GluonZReactor(parameters, genesis_state(neutron_circulating_supply=0.0))
    with pytest.raises(AssertionError):
        GluonZReactor(parameters, genesis_state(proton_circulating_supply=-1.0))

def test_construction_requires_genesis_state():
    parameters = make_reactor().parameters
    with pytest.raises(AssertionError):
        GluonZReactor(parameters, genesis_state(prev_volume_delta=10.0))
    with pytest.raises(AssertionError):
        GluonZReactor(parameters, genesis_state(prev_reaction_time=1.0))

def test_neutron_ratio():
    reactor = make_reactor()
    assert reactor.neutron_ratio(1.0) == pytest.approx(0.5)
    assert reactor.neutron_ratio(0.5) == pytest.approx(0.25)
    assert reactor.neutron_ratio(1.6) == pytest.approx(0.8)

def test_normalized_neutron_ratio():
    reactor = make_reactor()
    # below the critical ratio: the raw ratio passes through
    assert reactor.normalized_neutron_ratio(0.5) == pytest.approx(0.25)
    # at the critical ratio: continuous
    assert reactor.normalized_neutron_ratio(1.0) == pytest.approx(0.5)
    # above the critical ratio: damped, q / (1 + (q - q*))
    assert reactor.normalized_neutron_ratio(1.6) == pytest.approx(0.8 / 1.3)

def test_neutron_price():
    reactor = make_reactor()
    # while q <= q* the neutron price is pegged to the target price
    assert reactor.neutron_price(0.5) == pytest.approx(0.5)
    assert reactor.neutron_price(1.0) == pytest.approx(1.0)
    # above the critical ratio the price falls below the target price
    pn = reactor.neutron_price(1.6)
    assert pn == pytest.approx((0.8 / 1.3) * (RESERVES / NEUTRON_SUPPLY))
    assert pn < 1.6

def test_proton_price():
    reactor = make_reactor()
    assert reactor.proton_price(1.0) == pytest.approx(1.0)
    assert reactor.proton_price(0.5) == pytest.approx(0.75 * (RESERVES / PROTON_SUPPLY))
    assert reactor.proton_price(1.6) == pytest.approx((1 - 0.8 / 1.3) * (RESERVES / PROTON_SUPPLY))

def test_fission():
    reactor = make_reactor()
    tokeons = reactor.fission(100.0)
    assert tokeons.neutrons == pytest.approx(0.99 * 100.0 * (NEUTRON_SUPPLY / RESERVES))
    assert tokeons.protons == pytest.approx(0.99 * 100.0 * (PROTON_SUPPLY / RESERVES))
    # fission is pure: state is untouched and repeatable
    assert reactor.state.reserves == RESERVES
    assert reactor.state.neutron_circulating_supply == NEUTRON_SUPPLY
    assert reactor.state.proton_circulating_supply == PROTON_SUPPLY
    second = reactor.fission(100.0)
    assert second.neutrons == pytest.approx(tokeons.neutrons)
    assert second.protons == pytest.approx(tokeons.protons)

def test_fusion():
    reactor = make_reactor()
    basecoins = reactor.fusion(Tokeons(50.0, 50.0))
    assert basecoins == pytest.approx(0.99 * 50.0 * (RESERVES / NEUTRON_SUPPLY))
    # fusion is pure
    assert reactor.state.reserves == RESERVES

def test_fusion_requires_symmetric_tokeons():
    reactor = make_reactor()
    with pytest.raises(AssertionError):
        reactor.fusion(Tokeons(50.0, 51.0))

def test_volume_delta_at_genesis():
    reactor = make_reactor()
    assert reactor.volume_delta(100.0, 1.0) == pytest.approx(100.0)

def test_volume_delta_decays_prior_volume():
    reactor = make_reactor()
    reactor.execute(GluonReaction.BETA_DECAY_PLUS, 1000.0, 1.0, 1.0)

    # the recorded volume is computed at the post-reaction proton price
    sn = reactor.state.neutron_circulating_supply
    sp = reactor.state.proton_circulating_supply
    q = 1.0 * sn / RESERVES
    q_norm = min(q, q / (1 + (q - 0.5)))
    pp = (1 - q_norm) * RESERVES / sp
    assert reactor.state.prev_volume_delta == pytest.approx(1000.0 * pp)
    assert reactor.state.prev_reaction_time == pytest.approx(1.0)

    # the prior balance decays by the decay factor per unit of time
    prior = reactor.state.prev_volume_delta
    assert reactor.volume_delta(500.0, 2.0) == pytest.approx(prior * 0.5 + 500.0)
    assert reactor.volume_delta(500.0, 3.0) == pytest.approx(prior * 0.25 + 500.0)

def test_beta_decay_plus_fee_at_genesis():
    reactor = make_reactor()
    # only the current volume counts at genesis
    assert reactor.beta_decay_plus_fee(1.0, 100_000.0) == pytest.approx(0.005 + 0.1 * 0.1)

def test_beta_decay_plus_fee_is_capped_at_one():
    reactor = make_reactor()
    assert reactor.beta_decay_plus_fee(1.0, 20_000_000.0) == pytest.approx(1.0)

def test_beta_decay_minus_fee_at_genesis_is_intercept_only():
    reactor = make_reactor()
    # a lone beta decay minus at genesis pays only the intercept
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

def test_execute_fission():
    reactor = make_reactor()
    execution = reactor.execute(GluonReaction.FISSION, 100.0, 1.0, 1.0)
    tokeons = execution.reactor_output
    assert tokeons.neutrons == pytest.approx(49.5)
    assert tokeons.protons == pytest.approx(49.5)
    assert reactor.state.reserves == pytest.approx(RESERVES + 100.0)
    assert reactor.state.neutron_circulating_supply == pytest.approx(NEUTRON_SUPPLY + 49.5)
    assert reactor.state.proton_circulating_supply == pytest.approx(PROTON_SUPPLY + 49.5)
    assert execution.reactor_state is reactor.state

def test_execute_fusion():
    reactor = make_reactor()
    execution = reactor.execute(GluonReaction.FUSION, Tokeons(50.0, 50.0), 1.0, 1.0)
    assert execution.reactor_output == pytest.approx(99.0)
    assert reactor.state.reserves == pytest.approx(RESERVES - 99.0)
    assert reactor.state.neutron_circulating_supply == pytest.approx(NEUTRON_SUPPLY - 50.0)
    assert reactor.state.proton_circulating_supply == pytest.approx(PROTON_SUPPLY - 50.0)
    assert execution.reactor_state is reactor.state

def test_execute_beta_decay_plus():
    reactor = make_reactor()
    execution = reactor.execute(GluonReaction.BETA_DECAY_PLUS, 1000.0, 1.0, 1.0)
    assert execution.reactor_output == pytest.approx(994.9)
    assert reactor.state.neutron_circulating_supply == pytest.approx(NEUTRON_SUPPLY + 994.9)
    assert reactor.state.proton_circulating_supply == pytest.approx(PROTON_SUPPLY - 1000.0)
    assert reactor.state.prev_reaction_time == pytest.approx(1.0)

    # the recorded balance is computed at the post-reaction proton price
    sn = reactor.state.neutron_circulating_supply
    sp = reactor.state.proton_circulating_supply
    q = 1.0 * sn / RESERVES
    q_norm = min(q, q / (1 + (q - 0.5)))
    pp = (1 - q_norm) * RESERVES / sp
    assert reactor.state.prev_volume_delta == pytest.approx(1000.0 * pp)

def test_execute_beta_decay_minus():
    reactor = make_reactor()
    execution = reactor.execute(GluonReaction.BETA_DECAY_MINUS, 1000.0, 1.0, 1.0)
    assert execution.reactor_output == pytest.approx(995.0)
    assert reactor.state.neutron_circulating_supply == pytest.approx(NEUTRON_SUPPLY - 1000.0)
    assert reactor.state.proton_circulating_supply == pytest.approx(PROTON_SUPPLY + 995.0)
    assert reactor.state.prev_reaction_time == pytest.approx(1.0)

    # the recorded balance is negative and computed at the post-reaction neutron price
    sn = reactor.state.neutron_circulating_supply
    q = 1.0 * sn / RESERVES
    q_norm = min(q, q / (1 + (q - 0.5)))
    pn = q_norm * RESERVES / sn
    assert reactor.state.prev_volume_delta == pytest.approx(-1000.0 * pn)

@pytest.mark.parametrize("reaction,balance", [
    (GluonReaction.FISSION, 100.0),
    (GluonReaction.FUSION, Tokeons(50.0, 50.0)),
    (GluonReaction.BETA_DECAY_PLUS, 100.0),
    (GluonReaction.BETA_DECAY_MINUS, 100.0),
])
def test_execute_requires_positive_reaction_time(reaction, balance):
    reactor = make_reactor()
    with pytest.raises(AssertionError):
        reactor.execute(reaction, balance, 1.0, 0.0)
