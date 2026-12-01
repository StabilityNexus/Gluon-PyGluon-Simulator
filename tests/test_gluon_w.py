"""Tests for the Gluon W reactor, steps, and sequences."""

import pytest

from stability_nexus.stablecoins.gluon.reactors import GluonWReactor
from stability_nexus.stablecoins.gluon.steps import (
    BetaDecayMinusStep,
    BetaDecayPlusStep,
    FissionStep,
    FusionStep,
    Step,
)
from stability_nexus.stablecoins.gluon.types import (
    Basecoin,
    BasecoinPerNeutron,
    BasecoinPerProton,
    GluonWReactorParameters,
    GluonWReactorState,
    Neutron,
    Proton,
    Tokeons,
)

RESERVES = 1_000_000.0
NEUTRON_SUPPLY = 500_000.0
PROTON_SUPPLY = 500_000.0
VOLUME_WINDOW = 10.0

PEG = BasecoinPerNeutron(1.0)


def make_reactor(**parameter_overrides) -> GluonWReactor:
    defaults: dict[str, float] = dict(
        critical_neutron_ratio=0.5,
        fission_fee=0.01,
        fusion_fee=0.01,
        beta_decay_fee_slope=0.1,
        beta_decay_fee_intercept=0.005,
        volume_window=VOLUME_WINDOW,
    )
    defaults.update(parameter_overrides)
    parameters = GluonWReactorParameters(**defaults)
    state = GluonWReactorState(
        reserves=Basecoin(RESERVES),
        neutron_circulating_supply=Neutron(NEUTRON_SUPPLY),
        proton_circulating_supply=Proton(PROTON_SUPPLY),
        beta_decay_history=(),
    )
    return GluonWReactor(parameters, state)


def assert_history(actual, expected) -> None:
    assert len(actual) == len(expected)
    for (actual_time, actual_volume), (expected_time, expected_volume) in zip(actual, expected):
        assert actual_time == pytest.approx(expected_time)
        assert actual_volume == pytest.approx(expected_volume)


# Pricing and inspection.


def test_neutron_ratio():
    reactor = make_reactor()
    assert reactor.neutron_ratio(PEG) == pytest.approx(0.5)
    assert reactor.neutron_ratio(BasecoinPerNeutron(0.5)) == pytest.approx(0.25)
    assert reactor.neutron_ratio(BasecoinPerNeutron(1.6)) == pytest.approx(0.8)


def test_normalized_neutron_ratio():
    reactor = make_reactor()
    # below the critical ratio: the raw ratio passes through
    assert reactor.normalized_neutron_ratio(BasecoinPerNeutron(0.5)) == pytest.approx(0.25)
    # at and above the critical ratio: hard cap at q*
    assert reactor.normalized_neutron_ratio(PEG) == pytest.approx(0.5)
    assert reactor.normalized_neutron_ratio(BasecoinPerNeutron(1.6)) == pytest.approx(0.5)


def test_neutron_price():
    reactor = make_reactor()
    # while q <= q* the neutron price is pegged to the target price
    assert reactor.neutron_price(BasecoinPerNeutron(0.5)) == pytest.approx(0.5)
    assert reactor.neutron_price(PEG) == pytest.approx(1.0)
    # above the target price the neutron price is pinned at the cap
    assert reactor.neutron_price(BasecoinPerNeutron(1.6)) == pytest.approx(0.5 * (RESERVES / NEUTRON_SUPPLY))
    assert reactor.neutron_price(BasecoinPerNeutron(1.6)) < 1.6
    # prices are returned wrapped
    assert isinstance(reactor.neutron_price(PEG), BasecoinPerNeutron)


def test_proton_price():
    reactor = make_reactor()
    assert reactor.proton_price(PEG) == pytest.approx(1.0)
    assert reactor.proton_price(BasecoinPerNeutron(0.5)) == pytest.approx(0.75 * (RESERVES / PROTON_SUPPLY))
    # while the neutron ratio is capped, the proton price is pinned at (1 - q*) R / Sp
    assert reactor.proton_price(BasecoinPerNeutron(1.6)) == pytest.approx(0.5 * (RESERVES / PROTON_SUPPLY))
    assert isinstance(reactor.proton_price(PEG), BasecoinPerProton)


def test_volumes_are_wrapped():
    reactor = make_reactor()
    assert isinstance(reactor.neutron_volume(PEG, Neutron(10.0)), Basecoin)
    assert isinstance(reactor.proton_volume(PEG, Proton(10.0)), Basecoin)


# Reactions: v4 numeric parity, the mutate contract, and state immutability.


def test_fission():
    reactor = make_reactor()
    result = reactor.fission(Basecoin(100.0), neutron_target_price=PEG, reaction_time=1.0)
    tokeons = result.output
    assert isinstance(tokeons, Tokeons)
    assert tokeons.neutrons == pytest.approx(0.99 * 100.0 * (NEUTRON_SUPPLY / RESERVES))
    assert tokeons.protons == pytest.approx(0.99 * 100.0 * (PROTON_SUPPLY / RESERVES))
    assert result.leftover == 0.0
    assert reactor.state.reserves == pytest.approx(RESERVES + 100.0)
    assert reactor.state.neutron_circulating_supply == pytest.approx(NEUTRON_SUPPLY + 49.5)
    assert reactor.state.proton_circulating_supply == pytest.approx(PROTON_SUPPLY + 49.5)
    # fission does not touch the beta decay history
    assert reactor.state.beta_decay_history == ()


def test_fusion_symmetric():
    reactor = make_reactor()
    result = reactor.fusion(Tokeons(Neutron(50.0), Proton(50.0)), neutron_target_price=PEG, reaction_time=1.0)
    basecoins = result.output
    assert isinstance(basecoins, Basecoin)
    assert basecoins == pytest.approx(0.99 * 50.0 * (RESERVES / NEUTRON_SUPPLY))
    assert result.leftover == 0.0
    assert reactor.state.reserves == pytest.approx(RESERVES - 99.0)
    assert reactor.state.neutron_circulating_supply == pytest.approx(NEUTRON_SUPPLY - 50.0)
    assert reactor.state.proton_circulating_supply == pytest.approx(PROTON_SUPPLY - 50.0)


def test_fusion_asymmetric_excess_protons():
    reactor = make_reactor()
    result = reactor.fusion(Tokeons(Neutron(50.0), Proton(60.0)), neutron_target_price=PEG, reaction_time=1.0)

    # the smaller side is fused and the excess protons ride home in leftover
    m_n = 50.0 * (RESERVES / NEUTRON_SUPPLY)
    assert result.output == pytest.approx(0.99 * m_n)
    assert result.leftover == pytest.approx(10.0)
    assert isinstance(result.leftover, Proton)

    # supplies drop by the paired amounts only; the leftover stays in circulation
    assert reactor.state.neutron_circulating_supply == pytest.approx(NEUTRON_SUPPLY - 50.0)
    assert reactor.state.proton_circulating_supply == pytest.approx(PROTON_SUPPLY - 50.0)
    # reserves drop by the output; the fusion fee stays in reserves
    assert reactor.state.reserves == pytest.approx(RESERVES - 0.99 * m_n)


def test_fusion_asymmetric_excess_neutrons():
    reactor = make_reactor()
    result = reactor.fusion(Tokeons(Neutron(60.0), Proton(50.0)), neutron_target_price=PEG, reaction_time=1.0)

    m_p = 50.0 * (RESERVES / PROTON_SUPPLY)
    assert result.output == pytest.approx(0.99 * m_p)
    assert result.leftover == pytest.approx(10.0)
    assert isinstance(result.leftover, Neutron)
    assert reactor.state.neutron_circulating_supply == pytest.approx(NEUTRON_SUPPLY - 50.0)
    assert reactor.state.proton_circulating_supply == pytest.approx(PROTON_SUPPLY - 50.0)


def test_beta_decay_plus():
    reactor = make_reactor()
    result = reactor.beta_decay_plus(Proton(1000.0), neutron_target_price=PEG, reaction_time=1.0)
    assert result.output == pytest.approx(994.9)
    assert reactor.state.neutron_circulating_supply == pytest.approx(NEUTRON_SUPPLY + 994.9)
    assert reactor.state.proton_circulating_supply == pytest.approx(PROTON_SUPPLY - 1000.0)
    assert result.leftover == 0.0
    # the volume is recorded once, at the pre-reaction proton price (Pp = 1.0)
    assert_history(reactor.state.beta_decay_history, [(1.0, 1000.0)])


def test_beta_decay_minus():
    reactor = make_reactor()
    result = reactor.beta_decay_minus(Neutron(1000.0), neutron_target_price=PEG, reaction_time=1.0)
    assert result.output == pytest.approx(995.0)
    assert reactor.state.neutron_circulating_supply == pytest.approx(NEUTRON_SUPPLY - 1000.0)
    assert reactor.state.proton_circulating_supply == pytest.approx(PROTON_SUPPLY + 995.0)
    # the beta decay minus volume enters the window negatively
    assert_history(reactor.state.beta_decay_history, [(1.0, -1000.0)])


@pytest.mark.parametrize(
    "reaction,amount",
    [
        ("fission", Basecoin(100.0)),
        ("fusion", Tokeons(Neutron(50.0), Proton(50.0))),
        ("beta_decay_plus", Proton(1000.0)),
        ("beta_decay_minus", Neutron(1000.0)),
    ],
)
def test_mutate_identity_contract(reaction, amount):
    """The mutate flag never changes the result, only what the reactor holds."""
    reactor = make_reactor()
    before = reactor.state
    preview = getattr(reactor, reaction)(amount, neutron_target_price=PEG, reaction_time=1.0, mutate=False)
    assert reactor.state is before
    assert preview.state_before is before

    committed = getattr(reactor, reaction)(amount, neutron_target_price=PEG, reaction_time=1.0)
    assert reactor.state is committed.state_after
    assert committed.state_before is before
    # a preview and a commit from the same state agree
    assert committed.output == preview.output
    assert committed.state_after == preview.state_after
    assert committed.leftover == preview.leftover


def test_states_never_change_after_creation():
    reactor = make_reactor()
    first = reactor.fission(Basecoin(100.0), neutron_target_price=PEG, reaction_time=1.0)
    second = reactor.fission(Basecoin(100.0), neutron_target_price=PEG, reaction_time=2.0)

    # earlier snapshots are untouched by later reactions
    assert first.state_before.reserves == RESERVES
    assert first.state_after != second.state_after
    assert first.state_after.neutron_circulating_supply == pytest.approx(NEUTRON_SUPPLY + 49.5)
    # state objects are frozen; the assignment is deliberately invalid
    with pytest.raises(Exception):
        first.state_after.reserves = Basecoin(5.0)  # type: ignore[misc]


def test_construction_accepts_resumed_state():
    reactor = make_reactor()
    reactor.beta_decay_plus(Proton(1000.0), neutron_target_price=PEG, reaction_time=1.0)
    checkpoint = reactor.state

    resumed = GluonWReactor(reactor.parameters, checkpoint)
    assert resumed.state is checkpoint

    # the resumed reactor continues from the checkpoint's history
    assert resumed.volume_delta(Basecoin(500.0), 5.0) == pytest.approx(1500.0)


def test_construction_rejects_non_monotonic_history():
    state = GluonWReactorState(
        reserves=Basecoin(RESERVES),
        neutron_circulating_supply=Neutron(NEUTRON_SUPPLY),
        proton_circulating_supply=Proton(PROTON_SUPPLY),
        beta_decay_history=((5.0, Basecoin(100.0)), (5.0, Basecoin(100.0))),
    )
    with pytest.raises(ValueError):
        GluonWReactor(make_reactor().parameters, state)


@pytest.mark.parametrize(
    "overrides",
    [
        {"critical_neutron_ratio": 0.0},
        {"critical_neutron_ratio": 1.0},
        {"fission_fee": 1.0},
        {"fusion_fee": -0.1},
        {"beta_decay_fee_slope": -1.0},
        {"beta_decay_fee_intercept": 1.0},
        {"volume_window": 0.0},
    ],
)
def test_parameter_validation(overrides):
    with pytest.raises(ValueError):
        make_reactor(**overrides)


def test_state_validation():
    parameters = make_reactor().parameters
    for reserves, neutrons, protons in [
        (0.0, 500_000.0, 500_000.0),
        (1_000_000.0, 0.0, 500_000.0),
        (1_000_000.0, 500_000.0, -1.0),
    ]:
        state = GluonWReactorState(
            reserves=Basecoin(reserves),
            neutron_circulating_supply=Neutron(neutrons),
            proton_circulating_supply=Proton(protons),
        )
        with pytest.raises(ValueError):
            GluonWReactor(parameters, state)


@pytest.mark.parametrize(
    "reaction,amount",
    [
        ("fission", 100.0),
        ("fusion", Neutron(50.0)),
        ("beta_decay_plus", Neutron(1000.0)),
        ("beta_decay_minus", Proton(1000.0)),
    ],
)
def test_reactions_require_typed_amounts(reaction, amount):
    reactor = make_reactor()
    with pytest.raises(TypeError):
        getattr(reactor, reaction)(amount, neutron_target_price=PEG, reaction_time=1.0)


@pytest.mark.parametrize(
    "reaction,amount",
    [
        ("fission", Basecoin(100.0)),
        ("fusion", Tokeons(Neutron(50.0), Proton(50.0))),
        ("beta_decay_plus", Proton(1000.0)),
        ("beta_decay_minus", Neutron(1000.0)),
    ],
)
def test_reactions_require_positive_reaction_time(reaction, amount):
    reactor = make_reactor()
    with pytest.raises(ValueError):
        getattr(reactor, reaction)(amount, neutron_target_price=PEG, reaction_time=0.0)


# Volume window mechanics.


def test_volume_delta_at_genesis():
    reactor = make_reactor()
    assert reactor.volume_delta(Basecoin(100.0), 1.0) == pytest.approx(100.0)


def test_volume_delta_sums_the_window():
    reactor = make_reactor()
    reactor.beta_decay_plus(Proton(1000.0), neutron_target_price=PEG, reaction_time=1.0)

    # the volume is recorded at the pre-reaction proton price (Pp = 1.0)
    assert_history(reactor.state.beta_decay_history, [(1.0, 1000.0)])

    # a reaction within the window sees both volumes
    assert reactor.volume_delta(Basecoin(500.0), 5.0) == pytest.approx(1500.0)


def test_volume_delta_expires_old_reactions():
    reactor = make_reactor()
    reactor.beta_decay_plus(Proton(1000.0), neutron_target_price=PEG, reaction_time=1.0)

    # the window is half-open, (t - T, t]: a record at exactly t - T is excluded
    assert reactor.volume_delta(Basecoin(500.0), 11.0) == pytest.approx(500.0)
    # a record just inside the window still counts
    assert reactor.volume_delta(Basecoin(500.0), 10.5) == pytest.approx(1500.0)
    # beyond the window the prior volume no longer counts
    assert reactor.volume_delta(Basecoin(500.0), 11.5) == pytest.approx(500.0)


def test_beta_decay_fees_at_genesis():
    reactor = make_reactor()
    assert reactor.beta_decay_plus_fee(Basecoin(100_000.0), 1.0) == pytest.approx(0.005 + 0.1 * 0.1)
    assert reactor.beta_decay_plus_fee(Basecoin(20_000_000.0), 1.0) == pytest.approx(1.0)
    assert reactor.beta_decay_minus_fee(Basecoin(100_000.0), 1.0) == pytest.approx(0.005)


def test_beta_decay_minus_fee_grows_with_prior_minus_volume():
    reactor = make_reactor()
    reactor.beta_decay_minus(Neutron(1000.0), neutron_target_price=PEG, reaction_time=1.0)

    # the prior minus volume is in the window; a smaller minus now flips the
    # balance negative, so this reaction pays more than the intercept
    preview = reactor.beta_decay_minus(Neutron(500.0), neutron_target_price=PEG, reaction_time=5.0, mutate=False)

    # pre-reaction state: Sn = 499_000 (Pn = 1.0), Sp = 500_995
    pn = 0.499 * RESERVES / (NEUTRON_SUPPLY - 1000.0)
    pp = (1 - 0.499) * RESERVES / (PROTON_SUPPLY + 995.0)
    fee = 0.005 + 0.1 * (500.0 / RESERVES)
    assert preview.output == pytest.approx((1 - fee) * 500.0 * (pn / pp))


def test_beta_decay_prunes_expired_history():
    reactor = make_reactor()
    reactor.beta_decay_plus(Proton(1000.0), neutron_target_price=PEG, reaction_time=1.0)

    # a beta plus beyond the window: the expired record is pruned and the
    # fee only sees the current volume
    result = reactor.beta_decay_plus(Proton(1000.0), neutron_target_price=PEG, reaction_time=12.0)

    # pre-reaction state at t = 12: Sn = 500_994.9 (capped at q*), Sp = 499_000
    sn = NEUTRON_SUPPLY + 994.9
    sp = PROTON_SUPPLY - 1000.0
    q = min(1.0 * sn / RESERVES, 0.5)
    pn = q * RESERVES / sn
    pp = (1 - q) * RESERVES / sp
    pv = 1000.0 * pp
    fee = 0.005 + 0.1 * (pv / RESERVES)

    assert result.output == pytest.approx((1 - fee) * 1000.0 * (pp / pn))
    assert_history(reactor.state.beta_decay_history, [(12.0, pv)])


# Steps and sequences.


def test_execute_sequence_round_trip():
    reactor = make_reactor()
    steps = [FissionStep(Basecoin(100.0)), FusionStep(Tokeons(Neutron(49.5), Proton(49.5)))]

    results = reactor.execute_sequence(steps, PEG, 1.0)

    # fission mints symmetric tokeons; fusion returns them minus both fees
    m_n = 49.5 * (1_000_100.0 / 500_049.5)
    tokeons = results[0].output
    assert isinstance(tokeons, Tokeons)
    assert tokeons.neutrons == pytest.approx(49.5)
    assert tokeons.protons == pytest.approx(49.5)
    assert results[1].output == pytest.approx(0.99 * m_n)
    # the reactor state advanced exactly as individual reactions would
    assert reactor.state.reserves == pytest.approx(1_000_100.0 - 0.99 * m_n)
    assert reactor.state.neutron_circulating_supply == pytest.approx(NEUTRON_SUPPLY)
    assert reactor.state.proton_circulating_supply == pytest.approx(PROTON_SUPPLY)


def test_execute_sequence_beta_decay_plus():
    reactor = make_reactor()
    results = reactor.execute_sequence([BetaDecayPlusStep(Proton(1000.0))], PEG, 1.0)

    # the same conversion as a single beta decay plus, fee included
    assert results[0].output == pytest.approx(994.9)
    assert reactor.state.neutron_circulating_supply == pytest.approx(NEUTRON_SUPPLY + 994.9)
    assert reactor.state.proton_circulating_supply == pytest.approx(PROTON_SUPPLY - 1000.0)


def test_execute_sequence_empty_is_noop():
    reactor = make_reactor()
    before = reactor.state

    assert reactor.execute_sequence([], PEG, 1.0) == []
    assert reactor.state is before
    assert reactor.execute_sequence([], PEG, 1.0, mutate=False) == []
    assert reactor.state is before


def test_execute_sequence_state_threads_step_to_step():
    reactor = make_reactor()
    steps = [
        FissionStep(Basecoin(100.0)),
        BetaDecayPlusStep(Proton(10.0), reaction_time=2.0),
        FusionStep(Tokeons(Neutron(49.5), Proton(39.5)), reaction_time=3.0),
    ]
    results = reactor.execute_sequence(steps, PEG, 1.0)

    assert len(results) == 3
    # each step runs from the state the previous step produced
    assert results[0].state_after is results[1].state_before
    assert results[1].state_after is results[2].state_before
    # chain identity: mutate adopts the final state
    assert reactor.state is results[-1].state_after


def test_execute_sequence_step_overrides():
    reactor = make_reactor()
    steps = [
        BetaDecayPlusStep(Proton(1000.0)),
        BetaDecayPlusStep(Proton(1000.0), neutron_target_price=BasecoinPerNeutron(1.6)),
        BetaDecayPlusStep(Proton(1000.0), reaction_time=50.0),
    ]
    results = reactor.execute_sequence(steps, PEG, 1.0)

    assert len(results) == 3
    # the price override does not change the time: step 2 inherits the chain
    # time, so its record lands at t = 1.0 alongside step 1's (the documented
    # same-time pile-up when times do not advance)
    assert [record[0] for record in results[1].state_after.beta_decay_history] == [1.0, 1.0]
    # the time override prunes the expired records from the window
    assert [record[0] for record in results[2].state_after.beta_decay_history] == [50.0]


def test_execute_sequence_asymmetric_fusion_step():
    reactor = make_reactor()
    steps = [
        FissionStep(Basecoin(100.0)),
        FusionStep(Tokeons(Neutron(49.5), Proton(59.5))),
    ]
    results = reactor.execute_sequence(steps, PEG, 1.0)

    # fission mints 49.5 + 49.5; fusing 49.5 + 59.5 leaves the excess in leftover
    assert results[1].leftover == pytest.approx(10.0)
    assert isinstance(results[1].leftover, Proton)
    # supplies drop by the paired amounts only
    assert reactor.state.neutron_circulating_supply == pytest.approx(NEUTRON_SUPPLY)
    assert reactor.state.proton_circulating_supply == pytest.approx(PROTON_SUPPLY)


def test_execute_sequence_preview_leaves_reactor_untouched():
    reactor = make_reactor()
    genesis = reactor.state
    steps = [
        FissionStep(Basecoin(100.0)),
        BetaDecayPlusStep(Proton(1000.0), reaction_time=2.0),
        FusionStep(Tokeons(Neutron(49.5), Proton(49.5)), reaction_time=3.0),
    ]

    preview = reactor.execute_sequence(steps, PEG, 1.0, mutate=False)
    assert reactor.state is genesis
    assert preview[0].state_before is genesis

    # a committed run from the same state agrees with the preview
    committed = reactor.execute_sequence(steps, PEG, 1.0)
    assert reactor.state is committed[-1].state_after
    assert [r.output for r in committed] == [r.output for r in preview]
    assert [r.state_after for r in committed] == [r.state_after for r in preview]
    assert [r.leftover for r in committed] == [r.leftover for r in preview]


def test_execute_sequence_requires_positive_time():
    reactor = make_reactor()
    with pytest.raises(ValueError):
        reactor.execute_sequence([FissionStep(Basecoin(100.0))], PEG, 0.0)


@pytest.mark.parametrize(
    "make_step",
    [
        lambda: FissionStep(100.0),  # type: ignore[call-arg] # deliberately wrong type
        lambda: FusionStep(Neutron(50.0)),  # type: ignore[call-arg]
        lambda: BetaDecayPlusStep(Basecoin(1000.0)),  # type: ignore[call-arg]
        lambda: BetaDecayMinusStep(Proton(1000.0)),  # type: ignore[call-arg]
    ],
)
def test_step_construction_requires_typed_amounts(make_step):
    with pytest.raises(TypeError):
        make_step()


def test_variant_step_missing_reaction_raises():
    class ZMintStep(Step):
        def run(self, reactor, neutron_target_price, reaction_time):
            # a variant reaction the reactor does not implement: dynamic
            # dispatch fails loudly with an AttributeError when run
            return getattr(reactor, "z_mint")(neutron_target_price, reaction_time)

    reactor = make_reactor()
    with pytest.raises(AttributeError):
        reactor.execute_sequence([ZMintStep()], PEG, 1.0)
