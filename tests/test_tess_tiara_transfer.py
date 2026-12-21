import json

import numpy as np
import pandas as pd
import pytest

from unseen.evaluate_tess_tiara_transfer import (
    detect_monofind_events,
    effective_transit_weights,
    match_event_centres,
    periodic_trapezoid_model,
    tiara_coefficients,
    tiara_gamma_probability,
    tiara_snr,
)


def test_tiara_coefficients_preserve_extrapolation_provenance():
    assert tiara_coefficients(1)["source"] == "TIaRA linear extrapolation"
    assert tiara_coefficients(2)["source"] == "TIaRA linear extrapolation"
    assert tiara_coefficients(3)["source"] == "Hsu et al. 2019"
    assert tiara_coefficients(40)["c"] == pytest.approx(0.945075)


def test_tiara_gamma_probability_is_bounded_and_monotonic():
    probabilities = [
        tiara_gamma_probability(snr, 1)
        for snr in (0, 1, 2, 5, 10, 20, 50)
    ]
    assert probabilities[0] == 0.0
    assert probabilities == sorted(probabilities)
    assert all(0.0 <= value <= 0.560547 for value in probabilities)
    assert probabilities[-1] == pytest.approx(0.560547, rel=1e-5)


def test_tiara_snr_uses_cdpp_crowdsap_and_cadence_units():
    value = tiara_snr(
        depth_fraction=0.001,
        effective_in_transit_points=4,
        cadence_hours=0.5,
        cdpp_2h_ppm=100,
        crowdsap_fraction=0.8,
    )
    assert value == pytest.approx(0.001 * 0.8 * np.sqrt(2) / 0.0001)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"depth_fraction": -0.1},
        {"effective_in_transit_points": -1},
        {"cadence_hours": 0},
        {"cdpp_2h_ppm": 0},
        {"crowdsap_fraction": 0},
    ],
)
def test_tiara_snr_rejects_invalid_inputs(kwargs):
    values = {
        "depth_fraction": 0.001,
        "effective_in_transit_points": 4,
        "cadence_hours": 0.5,
        "cdpp_2h_ppm": 100,
        "crowdsap_fraction": 0.9,
    }
    values.update(kwargs)
    with pytest.raises(ValueError):
        tiara_snr(**values)


def test_effective_transit_weights_count_full_and_ingress_points():
    times = np.asarray([-0.04, -0.02, 0.0, 0.02, 0.04, 0.06])
    weights = effective_transit_weights(
        times,
        np.asarray([0.0]),
        duration_hours=2.0,
        ingress_fraction=0.25,
    )
    assert weights.shape == (1, 6)
    assert weights[0].tolist() == pytest.approx([0.5, 1.0, 1.0, 1.0, 0.5, 0.0])
    assert float(np.sum(weights)) == pytest.approx(4.0)


def test_periodic_trapezoid_model_returns_expected_centres_and_flux():
    times = np.asarray([0.0, 1.0, 2.0, 3.0, 4.0])
    model, centres = periodic_trapezoid_model(
        times,
        period_days=2.0,
        epoch_btjd=0.0,
        depth_fraction=0.01,
        duration_hours=2.0,
    )
    assert np.any(np.isclose(model, 0.99))
    assert np.any(np.isclose(centres, 0.0))
    assert np.any(np.isclose(centres, 2.0))


def test_monofind_style_detector_recovers_a_strong_injected_single_event():
    rng = np.random.default_rng(2026)
    cadence_days = 0.5 / 24.0
    times = np.arange(0.0, 12.0, cadence_days)
    flux = 1.0 + rng.normal(0.0, 0.0001, size=len(times))
    centre = 6.0
    duration_days = 4.0 / 24.0
    ingress_days = duration_days * 0.1
    delta = np.abs(times - centre)
    half = duration_days / 2.0
    full_half = half - ingress_days
    shape = np.zeros(len(times))
    shape[delta <= full_half] = 1.0
    shoulder = (delta > full_half) & (delta <= half)
    shape[shoulder] = (half - delta[shoulder]) / ingress_days
    injected = flux * (1.0 - 0.003 * shape)

    events = detect_monofind_events(times, injected)
    assert events
    assert min(abs(event["centre_btjd"] - centre) for event in events) <= 1.0 / 24.0


def test_event_matching_is_one_to_one_and_time_bounded():
    injected = np.asarray([10.0, 20.0])
    detected = [
        {"centre_btjd": 10.01},
        {"centre_btjd": 10.02},
        {"centre_btjd": 20.01},
    ]
    matches = match_event_centres(injected, detected, duration_hours=2.0)
    assert len(matches) == 2
    assert {item["injected_centre_btjd"] for item in matches} == {10.0, 20.0}


def test_event_matching_does_not_match_outside_transit_window():
    matches = match_event_centres(
        np.asarray([10.0]),
        [{"centre_btjd": 10.2}],
        duration_hours=2.0,
    )
    assert matches == []
