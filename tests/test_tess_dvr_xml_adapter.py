"""Tests for the TESS SPOC DV XML evidence adapter."""

import gzip
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from unseen.tess_dvr_xml_adapter import (
    build_tess_dvr_evidence_card,
    parse_tess_dvr_xml,
)


NAMESPACE = "http://www.nasa.gov/2018/TESS/DV"

VALID_XML = f"""<?xml version="1.0" encoding="UTF-8"?>
<dv:dvTargetResults xmlns:dv="{NAMESPACE}"
    startCadence="101" endCadence="820" planetCandidateCount="2"
    pipelineTaskId="117" ticId="364512468" sectorsObserved="001-002">
  <dv:planetResults planetNumber="1">
    <dv:planetCandidate orbitalPeriodInDays="2.5" epochTjd="1207.5"
      trialTransitPulseDurationInHours="1.5" maxMultipleEventSigma="12.3"
      maxSingleEventSigma="8.2" expectedTransitCount="5" observedTransitCount="4"
      planetNumber="1" suspectedEclipsingBinary="false">
      <dv:weakSecondary maxMes="0.59" mesMad="0.19">
        <dv:depthPpm value="686.6" uncertainty="2135.7"/>
      </dv:weakSecondary>
    </dv:planetCandidate>
    <dv:allTransitsFit type="ALL" fullConvergence="true" modelFitSnr="11.8">
      <dv:modelParameters>
        <dv:modelParameter name="transitDepthPpm" value="2380.42"
          uncertainty="50.0" fitted="true"/>
        <dv:modelParameter name="transitDurationHours" value="1.6"
          uncertainty="0.1" fitted="true"/>
      </dv:modelParameters>
    </dv:allTransitsFit>
    <dv:bootstrapResults significance="0.017" transitCount="4"
      bootstrapThresholdForDesiredPfa="10.1"/>
    <dv:binaryDiscriminationResults>
      <dv:oddEvenTransitDepthComparisonStatistic value="0.02" significance="0.91"/>
    </dv:binaryDiscriminationResults>
    <dv:centroidResults>
      <dv:differenceImageMotionResults>
        <dv:msTicCentroidOffsets>
          <dv:meanSkyOffset value="19.0" uncertainty="3.9"/>
        </dv:msTicCentroidOffsets>
        <dv:summaryQualityMetric fractionOfGoodMetrics="0.8"
          numberOfAttempts="5" numberOfMetrics="5" numberOfGoodMetrics="4"/>
      </dv:differenceImageMotionResults>
    </dv:centroidResults>
    <dv:differenceImageResults sector="1" numberOfTransits="2"
      numberOfCadenceGapsInTransit="0" numberOfCadencesInTransit="12"/>
    <dv:ghostDiagnosticResults>
      <dv:coreApertureCorrelationStatistic statistic="0.91" significance="0.82"/>
      <dv:haloApertureCorrelationStatistic statistic="0.12" significance="0.20"/>
    </dv:ghostDiagnosticResults>
    <dv:secondaryEventResults>
      <dv:planetParameters>
        <dv:geometricAlbedo value="0.2" uncertainty="0.1"/>
      </dv:planetParameters>
    </dv:secondaryEventResults>
  </dv:planetResults>
  <dv:planetResults planetNumber="2">
    <dv:planetCandidate orbitalPeriodInDays="5.0" epochTjd="1209.0"
      trialTransitPulseDurationInHours="2.0" maxMultipleEventSigma="8.4" planetNumber="2"/>
  </dv:planetResults>
</dv:dvTargetResults>
"""


def write_xml(directory, content=VALID_XML, filename="sample_dvr.xml"):
    path = Path(directory) / filename
    path.write_text(content, encoding="utf-8")
    return path


class TessDvrXmlAdapterTests(unittest.TestCase):
    def test_extracts_tce_fields_and_preserves_unknown_observation_metrics(self):
        with tempfile.TemporaryDirectory() as directory:
            path = write_xml(directory)
            case, diagnostics = parse_tess_dvr_xml(
                path, planet_number=1, source_url="https://archive.stsci.edu/example.xml"
            )

        self.assertEqual(case.mission, "TESS")
        self.assertEqual(case.instrument, "SPOC")
        self.assertEqual(case.target_id, "TIC 364512468")
        self.assertEqual(case.signal.candidate_present, True)
        self.assertEqual(case.signal.period_days, 2.5)
        self.assertEqual(case.signal.duration_hours, 1.5)
        self.assertEqual(case.signal.detection_statistic, 12.3)
        self.assertEqual(case.signal.detection_statistic_name, "maxMultipleEventSigma")
        self.assertAlmostEqual(case.signal.depth_fraction, 0.00238042)
        self.assertIsNone(case.observation.observed_fraction)
        self.assertIsNone(case.observation.relative_sensitivity)
        self.assertIsNone(case.observation.noise_level)
        self.assertIsNone(case.observation.event_coverage)
        self.assertEqual(diagnostics["bootstrap"]["false_alarm_probability"], 0.017)
        self.assertEqual(diagnostics["bootstrap"]["transit_count"], 4)
        self.assertEqual(diagnostics["centroid"]["mean_sky_offsets"][0]["value_arcsec"], 19.0)
        self.assertEqual(diagnostics["difference_images"][0]["sector"], "1")
        self.assertEqual(
            diagnostics["ghost_diagnostic"]["coreApertureCorrelationStatistic"][0]["attributes"]["statistic"],
            "0.91",
        )
        self.assertEqual(
            diagnostics["secondary_event"]["planetParameters"][0]["geometricAlbedo"][0]["attributes"]["value"],
            "0.2",
        )
        self.assertEqual(diagnostics["diagnostic_inventory"]["bootstrapResults"], "present")
        self.assertEqual(diagnostics["diagnostic_inventory"]["weakSecondary"], "present")
        self.assertEqual(
            case.provenance["selected_tce"]["candidate_element"]["weakSecondary"][0]["attributes"]["maxMes"],
            "0.59",
        )
        self.assertEqual(diagnostics["diagnostic_inventory"]["secondaryEventResults"], "present")
        self.assertEqual(
            case.provenance["source_url"],
            "https://archive.stsci.edu/example.xml",
        )

    def test_multiple_tces_require_explicit_planet_number(self):
        with tempfile.TemporaryDirectory() as directory:
            path = write_xml(directory)
            with self.assertRaisesRegex(ValueError, "multiple TCEs"):
                parse_tess_dvr_xml(path)
            case, _ = parse_tess_dvr_xml(path, planet_number=2)

        self.assertEqual(case.signal.period_days, 5.0)
        self.assertIsNone(case.signal.depth_fraction)

    def test_absent_diagnostics_are_marked_missing_not_failed(self):
        xml = VALID_XML.replace(
            '<dv:bootstrapResults significance="0.017" transitCount="4"\n      bootstrapThresholdForDesiredPfa="10.1"/>',
            "",
        )
        with tempfile.TemporaryDirectory() as directory:
            path = write_xml(directory, xml)
            _, diagnostics = parse_tess_dvr_xml(path, planet_number=1)
        self.assertEqual(
            diagnostics["diagnostic_inventory"]["bootstrapResults"],
            "missing_from_product",
        )
        self.assertIsNone(diagnostics["bootstrap"]["false_alarm_probability"])

    def test_missing_or_unconverged_model_fit_does_not_invent_depth(self):
        xml = VALID_XML.replace(
            'fullConvergence="true"', 'fullConvergence="false"'
        )
        with tempfile.TemporaryDirectory() as directory:
            path = write_xml(directory, xml)
            case, _ = parse_tess_dvr_xml(path, planet_number=1)
        self.assertIsNone(case.signal.depth_fraction)

    def test_documented_minus_one_bootstrap_sentinel_is_not_a_probability(self):
        xml = VALID_XML.replace('significance="0.017"', 'significance="-1"')
        with tempfile.TemporaryDirectory() as directory:
            path = write_xml(directory, xml)
            _, diagnostics = parse_tess_dvr_xml(path, planet_number=1)
        self.assertIsNone(diagnostics["bootstrap"]["false_alarm_probability"])
        self.assertEqual(diagnostics["bootstrap"]["raw_attributes"]["significance"], "-1")

    def test_missing_depth_uncertainty_keeps_depth_unknown(self):
        xml = VALID_XML.replace('uncertainty="50.0"', 'uncertainty=""')
        with tempfile.TemporaryDirectory() as directory:
            path = write_xml(directory, xml)
            case, _ = parse_tess_dvr_xml(path, planet_number=1)
        self.assertIsNone(case.signal.depth_fraction)

    def test_gzip_xml_is_supported_and_sha256_uses_decompressed_product_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample_dvr.xml.gz"
            payload = VALID_XML.encode("utf-8")
            with gzip.open(path, "wb") as handle:
                handle.write(payload)
            case, _ = parse_tess_dvr_xml(path, planet_number=1)
        self.assertEqual(case.provenance["product_sha256"], hashlib.sha256(payload).hexdigest())

    def test_evidence_card_is_pipeline_candidate_not_independent_confirmation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = write_xml(directory)
            card = build_tess_dvr_evidence_card(path, planet_number=1)
        self.assertEqual(card["assessment"]["signal_status"], "signal_detected")
        self.assertEqual(card["assessment"]["confidence"], "candidate_reported_upstream")
        self.assertFalse(card["evidence_case"]["signal"]["independent_validation"])
        self.assertIsNone(card["evidence_case"]["signal"]["independent_reference_candidate_present"])
        encoded = json.dumps(card["evidence_case"]).lower()
        for forbidden in ("ground_truth", "scenario_family", "benchmark_label", "hidden_truth"):
            self.assertNotIn(forbidden, encoded)

    def test_unqualified_tce_selection_is_rejected(self):
        xml = VALID_XML.replace('planetNumber="2"', 'planetNumber="1"')
        with tempfile.TemporaryDirectory() as directory:
            path = write_xml(directory, xml)
            with self.assertRaisesRegex(ValueError, "Expected exactly one"):
                parse_tess_dvr_xml(path, planet_number=1)

    def test_root_sector_attribute_variant_is_preserved(self):
        xml = VALID_XML.replace("sectorsObserved=", "sectorObserved=")
        with tempfile.TemporaryDirectory() as directory:
            path = write_xml(directory, xml)
            case, _ = parse_tess_dvr_xml(path, planet_number=1)
        self.assertEqual(case.provenance["root_metadata"]["sectors_observed"], "001-002")

    def test_parent_and_candidate_planet_numbers_must_agree(self):
        xml = VALID_XML.replace('planetNumber="1" suspectedEclipsingBinary', 'planetNumber="2" suspectedEclipsingBinary')
        with tempfile.TemporaryDirectory() as directory:
            path = write_xml(directory, xml)
            with self.assertRaisesRegex(ValueError, "planetNumber attributes disagree"):
                parse_tess_dvr_xml(path, planet_number=1)

    def test_declared_planet_candidate_count_must_match_planet_results(self):
        xml = VALID_XML.replace(
            '  <dv:planetResults planetNumber="2">', '  <!-- second TCE removed -->'
        ).replace(
            '    <dv:planetCandidate orbitalPeriodInDays="5.0" epochTjd="1209.0"\n      trialTransitPulseDurationInHours="2.0" maxMultipleEventSigma="8.4" planetNumber="2"/>\n  </dv:planetResults>',
            "",
        )
        with tempfile.TemporaryDirectory() as directory:
            path = write_xml(directory, xml)
            with self.assertRaisesRegex(ValueError, "planetCandidateCount"):
                parse_tess_dvr_xml(path, planet_number=1)

    def test_unsupported_namespace_is_rejected(self):
        xml = VALID_XML.replace(NAMESPACE, "https://example.invalid/tess")
        with tempfile.TemporaryDirectory() as directory:
            path = write_xml(directory, xml)
            with self.assertRaisesRegex(ValueError, "Unsupported TESS DV XML namespace"):
                parse_tess_dvr_xml(path, planet_number=1)

    def test_doctype_and_entity_declarations_are_rejected(self):
        xml = VALID_XML.replace(
            f'<dv:dvTargetResults xmlns:dv="{NAMESPACE}"',
            f'<!DOCTYPE dvTargetResults [<!ENTITY x "bad">]><dv:dvTargetResults xmlns:dv="{NAMESPACE}"',
        )
        with tempfile.TemporaryDirectory() as directory:
            path = write_xml(directory, xml)
            with self.assertRaisesRegex(ValueError, "DOCTYPE and ENTITY"):
                parse_tess_dvr_xml(path, planet_number=1)


if __name__ == "__main__":
    unittest.main()
