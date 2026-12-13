"""Tests for the TESS SPOC DV XML evidence adapter."""

import gzip
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from unseen.tess_dvr_xml_adapter import (
    build_tess_dvr_evidence_card,
    parse_tess_dvr_xml,
)
from unseen.download_tess_dvr_product import (
    _validate_distinct_output_paths,
    download_tess_dvr_evidence_card,
)
from unseen.validate_tess_dvr_xml_schema import validate_tess_dvr_xml_schema


NAMESPACE = "http://www.nasa.gov/2018/TESS/DV"

VALID_XML = f"""<?xml version="1.0" encoding="UTF-8"?>
<dv:dvTargetResults xmlns:dv="{NAMESPACE}"
    startCadence="101" endCadence="820" planetCandidateCount="2"
    pipelineTaskId="117" ticId="364512468" sectorObserved="001">
  <dv:decDegrees provenance="TIC6" value="-50.9879" uncertainty="0.0"/>
  <dv:effectiveTemp provenance="TIC6" value="6179.0" uncertainty="194.0"/>
  <dv:limbDarkeningModel modelName="claret_tess_nonlinear_limb_darkening_model"
    coefficient1="0.47" coefficient2="0.31" coefficient3="-0.15" coefficient4="-0.0006"/>
  <dv:log10Metallicity provenance="Solar" value="0.0" uncertainty="0.0"/>
  <dv:log10SurfaceGravity provenance="TIC6" value="4.27" uncertainty="2.0"/>
  <dv:planetResults detrendFilterLength="76" planetNumber="1">
    <dv:allTransitsFit type="ALL" fullConvergence="true" modelFitSnr="11.8">
      <dv:modelParameters>
        <dv:modelParameter name="transitDepthPpm" value="2380.42"
          uncertainty="50.0" fitted="true"/>
        <dv:modelParameter name="transitDurationHours" value="1.6"
          uncertainty="0.1" fitted="true"/>
      </dv:modelParameters>
    </dv:allTransitsFit>
    <dv:binaryDiscriminationResults>
      <dv:longerPeriodComparisonStatistic value="0.0" significance="-1.0"/>
      <dv:oddEvenTransitDepthComparisonStatistic value="0.02" significance="0.91"/>
      <dv:shorterPeriodComparisonStatistic value="19.58" significance="0.999"/>
    </dv:binaryDiscriminationResults>
    <dv:bootstrapResults significance="0.017" transitCount="2.0"
      bootstrapThresholdForDesiredPfa="1.09">
      <dv:histogram>
        <dv:statistics>-2.0 -1.0 0.0 1.0 2.0</dv:statistics>
        <dv:probabilities>0.01 0.1 0.7 0.15 0.04</dv:probabilities>
      </dv:histogram>
    </dv:bootstrapResults>
    <dv:centroidResults>
      <dv:differenceImageMotionResults>
        <dv:msTicCentroidOffsets>
          <dv:meanRaOffset value="6.16" uncertainty="2.89"/>
          <dv:meanDecOffset value="-18.06" uncertainty="4.08"/>
          <dv:meanSkyOffset value="19.0" uncertainty="3.9"/>
        </dv:msTicCentroidOffsets>
        <dv:msControlCentroidOffsets>
          <dv:meanSkyOffset value="32.0" uncertainty="4.0"/>
        </dv:msControlCentroidOffsets>
        <dv:summaryQualityMetric fractionOfGoodMetrics="0.8"
          numberOfAttempts="5" numberOfMetrics="5" numberOfGoodMetrics="4"/>
        <dv:summaryOverlapMetric imageCount="1" imageCountNoOverlap="1"
          imageCountFractionNoOverlap="1.0"/>
      </dv:differenceImageMotionResults>
    </dv:centroidResults>
    <dv:differenceImageResults sector="1" numberOfTransits="1"
      numberOfCadenceGapsInTransit="0" numberOfCadencesInTransit="12">
      <dv:qualityMetric attempted="true" valid="true" value="0.21"/>
    </dv:differenceImageResults>
    <dv:evenTransitsFit type="EVEN" fullConvergence="true">
      <dv:modelParameters/>
    </dv:evenTransitsFit>
    <dv:ghostDiagnosticResults>
      <dv:coreApertureCorrelationStatistic value="3.67" significance="0.99"/>
      <dv:haloApertureCorrelationStatistic value="1.06" significance="0.85"/>
    </dv:ghostDiagnosticResults>
    <dv:oddTransitsFit type="ODD" fullConvergence="true">
      <dv:modelParameters/>
    </dv:oddTransitsFit>
    <dv:planetCandidate expectedTransitCount="2" observedTransitCount="2"
      planetNumber="1" suspectedEclipsingBinary="false" epochTjd="1207.579"
      maxMultipleEventSigma="1.5624295" maxSingleEventSigma="3.88"
      maxSesInMes="1.38" robustStatistic="1.11" thresholdForDesiredPfa="-1.0"
      orbitalPeriodInDays="0.4263889" trialTransitPulseDurationInHours="0.5">
      <dv:weakSecondary maxMes="0.59" mesMad="0.19">
        <dv:depthPpm value="686.6" uncertainty="2135.7"/>
      </dv:weakSecondary>
    </dv:planetCandidate>
    <dv:reducedParameterFits/>
    <dv:secondaryEventResults>
      <dv:comparisonTests>
        <dv:albedoComparisonStatistic value="0.005" significance="0.49"/>
      </dv:comparisonTests>
      <dv:planetParameters>
        <dv:geometricAlbedo value="0.2" uncertainty="0.1"/>
      </dv:planetParameters>
    </dv:secondaryEventResults>
    <dv:trapezoidalFit type="TRAPEZOIDAL" fullConvergence="true">
      <dv:modelParameters/>
    </dv:trapezoidalFit>
  </dv:planetResults>
  <dv:planetResults detrendFilterLength="76" planetNumber="2">
    <dv:planetCandidate orbitalPeriodInDays="5.0" epochTjd="1209.0"
      trialTransitPulseDurationInHours="2.0" maxMultipleEventSigma="8.4"
      planetNumber="2"/>
  </dv:planetResults>
  <dv:pmDec provenance="TIC6" value="-4.2" uncertainty="0.1"/>
  <dv:pmRa provenance="TIC6" value="11.3" uncertainty="0.1"/>
  <dv:raDegrees provenance="TIC6" value="161.3" uncertainty="0.0"/>
  <dv:radius provenance="TIC6" value="1.3" uncertainty="0.1"/>
  <dv:stellarDensity provenance="TIC6" value="22.9" uncertainty="6.7"/>
  <dv:tessMag provenance="TIC6" value="10.2" uncertainty="0.01"/>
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
        self.assertEqual(
            case.provenance["root_context"]["effectiveTemp"][0]["attributes"]["value"],
            "6179.0",
        )
        self.assertEqual(
            case.provenance["root_context"]["tessMag"][0]["attributes"]["value"],
            "10.2",
        )
        self.assertEqual(case.signal.candidate_present, True)
        self.assertEqual(case.signal.period_days, 0.4263889)
        self.assertEqual(case.signal.duration_hours, 0.5)
        self.assertEqual(case.signal.detection_statistic, 1.5624295)
        self.assertEqual(case.signal.detection_statistic_name, "maxMultipleEventSigma")
        self.assertAlmostEqual(case.signal.depth_fraction, 0.00238042)
        self.assertIsNone(case.observation.observed_fraction)
        self.assertIsNone(case.observation.relative_sensitivity)
        self.assertIsNone(case.observation.noise_level)
        self.assertIsNone(case.observation.event_coverage)
        self.assertEqual(diagnostics["bootstrap"]["false_alarm_probability"], 0.017)
        self.assertEqual(diagnostics["bootstrap"]["transit_count"], 2)
        self.assertEqual(
            diagnostics["bootstrap"]["raw_element"]["histogram"][0]["statistics"][0]["text"],
            "-2.0 -1.0 0.0 1.0 2.0",
        )
        self.assertEqual(diagnostics["centroid"]["mean_sky_offsets"][0]["value_arcsec"], 19.0)
        self.assertEqual(diagnostics["difference_images"][0]["attributes"]["sector"], "1")
        self.assertEqual(
            diagnostics["ghost_diagnostic"]["coreApertureCorrelationStatistic"][0]["attributes"]["value"],
            "3.67",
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
        candidate_metrics = case.provenance["selected_tce"]["candidate_metrics"]
        self.assertEqual(candidate_metrics["expected_transit_count"], 2)
        self.assertEqual(candidate_metrics["observed_transit_count"], 2)
        self.assertFalse(candidate_metrics["suspected_eclipsing_binary"])
        self.assertIsNone(candidate_metrics["threshold_for_desired_pfa"])
        self.assertEqual(candidate_metrics["max_single_event_sigma"], 3.88)
        self.assertEqual(
            case.provenance["selected_tce"]["tce_ephemeris"]["epoch_tjd"],
            1207.579,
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
            '<dv:bootstrapResults significance="0.017" transitCount="2.0"\n      bootstrapThresholdForDesiredPfa="1.09">\n      <dv:histogram>\n        <dv:statistics>-2.0 -1.0 0.0 1.0 2.0</dv:statistics>\n        <dv:probabilities>0.01 0.1 0.7 0.15 0.04</dv:probabilities>\n      </dv:histogram>\n    </dv:bootstrapResults>',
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
            compressed_payload = path.read_bytes()
            case, _ = parse_tess_dvr_xml(path, planet_number=1)
        self.assertEqual(case.provenance["product_sha256"], hashlib.sha256(payload).hexdigest())
        self.assertEqual(
            case.provenance["product_file_sha256"],
            hashlib.sha256(compressed_payload).hexdigest(),
        )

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
        xml = VALID_XML.replace("sectorObserved=", "sectorsObserved=")
        with tempfile.TemporaryDirectory() as directory:
            path = write_xml(directory, xml)
            case, _ = parse_tess_dvr_xml(path, planet_number=1)
        self.assertEqual(case.provenance["root_metadata"]["sectors_observed"], "001")

    def test_parent_and_candidate_planet_numbers_must_agree(self):
        xml = VALID_XML.replace('planetNumber="1" suspectedEclipsingBinary', 'planetNumber="2" suspectedEclipsingBinary')
        with tempfile.TemporaryDirectory() as directory:
            path = write_xml(directory, xml)
            with self.assertRaisesRegex(ValueError, "planetNumber attributes disagree"):
                parse_tess_dvr_xml(path, planet_number=1)

    def test_declared_planet_candidate_count_must_match_planet_results(self):
        xml = VALID_XML.replace('planetCandidateCount="2"', 'planetCandidateCount="3"')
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

    def test_mixed_namespace_child_elements_are_rejected(self):
        xml = VALID_XML.replace(
            '<dv:effectiveTemp ',
            '<x:effectiveTemp xmlns:x="https://example.invalid/foreign" ',
        ).replace('</dv:effectiveTemp>', '</x:effectiveTemp>')
        with tempfile.TemporaryDirectory() as directory:
            path = write_xml(directory, xml)
            with self.assertRaisesRegex(ValueError, "same TESS DV namespace"):
                parse_tess_dvr_xml(path, planet_number=1)

    def test_excessive_xml_nesting_is_rejected_before_recursive_extraction(self):
        nested = "<dv:unexpected>" * 130 + "x" + "</dv:unexpected>" * 130
        xml = VALID_XML.replace("</dv:dvTargetResults>", nested + "</dv:dvTargetResults>")
        with tempfile.TemporaryDirectory() as directory:
            path = write_xml(directory, xml)
            with self.assertRaisesRegex(ValueError, "nesting depth exceeds"):
                parse_tess_dvr_xml(path, planet_number=1)

    def test_exact_mast_product_download_builds_card_and_provenance_manifest(self):
        uri = "mast:TESS/product/tess2019141104532-s0012-s0012-0000000307210830-00219_dvr.xml"
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "downloaded_dvr.xml"

            def fake_download(data_uri, *, local_path, cache, verbose):
                self.assertEqual(data_uri, uri)
                self.assertFalse(cache)
                Path(local_path).write_text(VALID_XML, encoding="utf-8")
                return "COMPLETE", None, None

            with patch("astroquery.mast.Observations.download_file", side_effect=fake_download):
                card, manifest = download_tess_dvr_evidence_card(
                    uri, output, planet_number=1
                )

            self.assertTrue(output.is_file())
            self.assertEqual(card["evidence_case"]["target_id"], "TIC 364512468")
            self.assertEqual(manifest["mast_data_uri"], uri)
            self.assertEqual(manifest["file_sha256"], hashlib.sha256(output.read_bytes()).hexdigest())
            self.assertIn("not first public availability", manifest["availability_interpretation"])
            self.assertIn("mast.stsci.edu/api/v0.1/Download/file", manifest["mast_download_request_url"])

    def test_mast_downloader_rejects_non_dvr_and_non_tess_uris(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "product.xml"
            with self.assertRaisesRegex(ValueError, "exact mast:TESS/product"):
                download_tess_dvr_evidence_card(
                    "mast:KEPLER/product/example_dvr.xml", output
                )
            with self.assertRaisesRegex(ValueError, "_dvr.xml"):
                download_tess_dvr_evidence_card(
                    "mast:TESS/product/example_lc.fits", output
                )

    def test_downloader_output_paths_must_be_distinct(self):
        with tempfile.TemporaryDirectory() as directory:
            xml = Path(directory) / "product.xml"
            card = Path(directory) / "card.json"
            manifest = Path(directory) / "manifest.json"
            _validate_distinct_output_paths(xml, card, manifest)
            with self.assertRaisesRegex(ValueError, "must be distinct"):
                _validate_distinct_output_paths(xml, xml, manifest)
            with self.assertRaisesRegex(ValueError, "must be distinct"):
                _validate_distinct_output_paths(xml, card, card)

    def test_mast_downloader_rejects_path_traversal_and_encoded_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "product.xml"
            for uri in (
                "mast:TESS/product/../secret_dvr.xml",
                "mast:TESS/product/%2e%2e%2fsecret_dvr.xml",
                "mast:TESS/product/subdir/example_dvr.xml",
            ):
                with self.subTest(uri=uri):
                    with self.assertRaisesRegex(ValueError, "safe TESS SPOC"):
                        download_tess_dvr_evidence_card(uri, output)

    def test_mast_downloader_does_not_overwrite_without_explicit_permission(self):
        uri = "mast:TESS/product/example_dvr.xml"
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "existing.xml"
            output.write_text("keep", encoding="utf-8")
            with patch("astroquery.mast.Observations.download_file") as download:
                with self.assertRaises(FileExistsError):
                    download_tess_dvr_evidence_card(uri, output)
                download.assert_not_called()
            self.assertEqual(output.read_text(encoding="utf-8"), "keep")

    def test_failed_mast_download_leaves_no_partial_or_replacement_file(self):
        uri = "mast:TESS/product/example_dvr.xml"
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "existing.xml"
            output.write_text("old valid file", encoding="utf-8")

            def fake_download(data_uri, *, local_path, cache, verbose):
                Path(local_path).write_text("partial", encoding="utf-8")
                return "ERROR", "not found", "https://mast.example.invalid"

            with patch("astroquery.mast.Observations.download_file", side_effect=fake_download):
                with self.assertRaisesRegex(RuntimeError, "MAST download failed"):
                    download_tess_dvr_evidence_card(uri, output, overwrite=True)

            self.assertEqual(output.read_text(encoding="utf-8"), "old valid file")
            self.assertEqual(list(Path(directory).glob(".tess-dvr-*")), [])

    def test_schema_validator_checks_namespace_and_validates_xml(self):
        try:
            import xmlschema  # noqa: F401
        except ImportError:
            self.skipTest("xmlschema is an optional schema-validation dependency")
        xsd = """<?xml version="1.0"?>
        <xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
          targetNamespace="http://www.nasa.gov/2018/TESS/DV"
          xmlns:dv="http://www.nasa.gov/2018/TESS/DV"
          elementFormDefault="qualified">
          <xs:element name="dvTargetResults">
            <xs:complexType><xs:sequence>
              <xs:element name="planetResults" minOccurs="1" maxOccurs="unbounded"/>
            </xs:sequence></xs:complexType>
          </xs:element>
        </xs:schema>
        """
        xml = f'<dv:dvTargetResults xmlns:dv="{NAMESPACE}"><dv:planetResults/></dv:dvTargetResults>'
        with tempfile.TemporaryDirectory() as directory:
            xml_path = write_xml(directory, xml)
            xsd_path = Path(directory) / "tess2019141104532_dvr.xsd"
            xsd_path.write_text(xsd, encoding="utf-8")
            report = validate_tess_dvr_xml_schema(xml_path, xsd_path)
        self.assertEqual(report["validation_status"], "valid")
        self.assertEqual(report["xsd_target_namespace"], NAMESPACE)
        self.assertEqual(len(report["xml_sha256"]), 64)
        self.assertEqual(len(report["xsd_sha256"]), 64)

    def test_schema_validator_rejects_wrong_namespace_schema(self):
        try:
            import xmlschema  # noqa: F401
        except ImportError:
            self.skipTest("xmlschema is an optional schema-validation dependency")
        xsd = """<?xml version="1.0"?>
        <xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
          targetNamespace="https://example.invalid/foreign"/>
        """
        with tempfile.TemporaryDirectory() as directory:
            xml_path = write_xml(directory, VALID_XML)
            xsd_path = Path(directory) / "foreign.xsd"
            xsd_path.write_text(xsd, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "does not match"):
                validate_tess_dvr_xml_schema(xml_path, xsd_path)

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
