"""Tests for conservative TESS same-search candidate product linkage."""

import unittest

from unseen.tess_tce_candidate_linkage import audit_tess_tce_candidate_linkage


def _inputs():
    tic = "24265684"
    search = "tess2018206190142"
    obs_id = f"{search}-s0001-s0001-0000000024265684-00366"
    product_filename = f"{obs_id}_dvr.xml"
    data_uri = f"mast:TESS/product/{product_filename}"
    csv_card = {
        "evidence_case": {
            "investigation_id": "TESS-TCECSV-00024265684-01",
            "target_id": f"TIC {tic}",
            "mission": "TESS",
            "instrument": "TESS SPOC",
            "signal": {"candidate_present": True, "independent_validation": False},
            "provenance": {
                "source_file_sha256": "a" * 64,
                "archive_product_preamble": {
                    "search": search,
                    "sectors": "s0001-s0001",
                },
                "source_fields": {"tceid": "00024265684-01", "tce_plnt_num": "1"},
                "selected_fit_values": {
                    "period_days": 9.02618,
                    "epoch_btjd": 1325.96,
                    "duration_hours": 0.967348,
                    "depth_ppm": 504.129,
                    "fit_snr": 9.952743,
                    "maximum_mes": 8.64574,
                    "maximum_ses": 14.10509,
                    "observed_transit_count": 4,
                },
            },
        }
    }
    xml_card = {
        "evidence_case": {
            "investigation_id": "TESS-DVR-24265684-PN1-TASK26313",
            "target_id": f"TIC {tic}",
            "mission": "TESS",
            "instrument": "TESS SPOC",
            "signal": {"candidate_present": True, "independent_validation": False},
            "method_version": "tess-dvr-xml-adapter-0.1.0",
            "provenance": {
                "product_file_sha256": "b" * 64,
                "product_filename": "local_dvr.xml",
                "source_url": f"https://mast.stsci.edu/api/v0.1/Download/file?uri={data_uri}",
                "root_metadata": {
                    "tic_id": tic,
                    "sectors_observed": "01",
                    "pipeline_task_id": "26313",
                },
                "selected_tce": {
                    "planet_number": 1,
                    "all_transits_fit_full_convergence": True,
                    "tce_ephemeris": {"period_days": 9.022219},
                    "candidate_metrics": {
                        "max_multiple_event_sigma": 8.645739,
                        "max_single_event_sigma": 14.105093,
                        "max_ses_in_mes": 6.853539,
                        "observed_transit_count": 4,
                    },
                },
                "diagnostics": {
                    "all_transits_fit": {
                        "attributes": {"fullConvergence": "true", "modelFitSnr": "9.952743"},
                        "model_parameters": {
                            "orbitalPeriodDays": {"value": "9.026181933947178"},
                            "transitEpochBtjd": {"value": "1325.9621892467528"},
                            "transitDurationHours": {"value": "0.9673482428091725"},
                            "transitDepthPpm": {"value": "504.12855540404865"},
                        },
                    }
                },
            },
        }
    }
    exomast = {
        "archive_query_status": "listed_metadata_retrieved",
        "archive_target_identity_verified": True,
        "request": {
            "tic_id": tic,
            "tce_number": 1,
            "sector_range": "s0001-s0001",
            "expected_listing_entry": "s0001-s0001:TCE_1",
        },
        "listing_query": {"matching_entry": "s0001-s0001:TCE_1"},
        "tce_metadata": {
            "DV Data Header": {
                "TICID": 24265684,
                "SECTORS": "s0001-s0001",
                "TESSDatetime": search,
                "TPERIOD": 9.026181933947178,
                "TEPOCH": 1325.9622121518455,
                "TDUR": 0.9673482428091725,
                "TDEPTH": 504.12855540404865,
                "TSNR": 9.952742576599121,
                "MAXMES": 8.64573860168457,
                "MAXSES": 6.853538990020752,
                "NTRANS": 4,
            },
            "DV Primary Header": {
                "TICID": 24265684,
                "RESFILE": "different_timestamp_dvr.xml.gz",
                "dvFileName": f"/archive/{obs_id}_dvt.fits",
            },
        },
    }
    resolution = {
        "status": "product_resolved_by_obs_id",
        "obs_id": obs_id,
        "product": {"productFilename": product_filename, "dataURI": data_uri},
    }
    manifest = {"mast_data_uri": data_uri, "file_sha256": "b" * 64}
    return csv_card, xml_card, exomast, resolution, manifest


class TessTceCandidateLinkageTests(unittest.TestCase):
    def test_supports_same_search_candidate_link_with_resfile_name_mismatch(self):
        result = audit_tess_tce_candidate_linkage(*_inputs())
        self.assertEqual(result["status"], "supported_same_search_candidate_link")
        self.assertTrue(all(result["identity_checks"].values()))
        self.assertTrue(all(x["matches"] for x in result["fit_measurement_comparisons_csv_vs_xml_all_transits_fit"].values()))
        self.assertTrue(all(x["matches"] for x in result["candidate_metric_comparisons_csv_vs_xml_tps_candidate"].values()))
        self.assertTrue(all(x["matches"] for x in result["measurement_comparisons_csv_vs_exomast_dv_header"].values()))
        self.assertFalse(result["product_identity"]["exomast_resfile_exactly_matches_manifest"])
        semantics = result["statistic_semantics"]
        self.assertTrue(semantics["exomast_MAXSES_matches_xml_max_ses_in_mes"]["matches"])
        self.assertNotEqual(
            semantics["exomast_MAXSES"],
            semantics["csv_tce_max_sngle_ev"],
        )
        self.assertEqual(result["tolerance_policy"]["scope"], "provisional_pair_specific")
        self.assertAlmostEqual(
            result["stage_specific_ephemerides"]["xml_tps_candidate_period_days"],
            9.022219,
        )
        self.assertNotEqual(
            result["stage_specific_ephemerides"]["xml_tps_candidate_period_days"],
            result["stage_specific_ephemerides"]["xml_all_transits_fit_period_days"],
        )

    def test_supports_exact_multi_sector_product_context(self):
        args = list(_inputs())
        csv_card, xml_card, exomast, resolution, manifest = args
        sector = "s0014-s0086"
        search = "tess2019199201929"
        tic = "24265684"
        obs_id = f"{search}-{sector}-0000000024265684-00366"
        product_filename = f"{obs_id}_dvr.xml"
        data_uri = f"mast:TESS/product/{product_filename}"

        csv_card["evidence_case"]["provenance"]["archive_product_preamble"]["search"] = search
        csv_card["evidence_case"]["provenance"]["archive_product_preamble"]["sectors"] = sector
        xml_card["evidence_case"]["provenance"]["source_url"] = (
            f"https://mast.stsci.edu/api/v0.1/Download/file?uri={data_uri}"
        )
        xml_card["evidence_case"]["provenance"]["root_metadata"]["sectors_observed"] = "14-86"
        exomast["request"]["sector_range"] = sector
        exomast["request"]["expected_listing_entry"] = f"{sector}:TCE_1"
        exomast["listing_query"]["matching_entry"] = f"{sector}:TCE_1"
        exomast["tce_metadata"]["DV Data Header"]["SECTORS"] = sector
        exomast["tce_metadata"]["DV Data Header"]["TESSDatetime"] = search
        exomast["tce_metadata"]["DV Primary Header"]["dvFileName"] = f"/archive/{obs_id}_dvt.fits"
        resolution["obs_id"] = obs_id
        resolution["product"]["productFilename"] = product_filename
        resolution["product"]["dataURI"] = data_uri
        manifest["mast_data_uri"] = data_uri

        result = audit_tess_tce_candidate_linkage(*args)
        self.assertEqual(result["status"], "supported_same_search_candidate_link")
        self.assertTrue(result["identity_checks"]["same_sector_range"])
        self.assertEqual(result["product_identity"]["xml_root_sectors_observed"], "14-86")

    def test_rejects_target_mismatch(self):
        args = list(_inputs())
        args[1]["evidence_case"]["target_id"] = "TIC 999999999"
        result = audit_tess_tce_candidate_linkage(*args)
        self.assertEqual(result["status"], "conflicting_target_identity")

    def test_rejects_tce_number_mismatch(self):
        args = list(_inputs())
        args[1]["evidence_case"]["provenance"]["selected_tce"]["planet_number"] = 2
        result = audit_tess_tce_candidate_linkage(*args)
        self.assertEqual(result["status"], "unresolved")
        self.assertFalse(result["identity_checks"]["same_tce_number"])

    def test_rejects_search_identifier_mismatch(self):
        args = list(_inputs())
        args[0]["evidence_case"]["provenance"]["archive_product_preamble"]["search"] = "different-search"
        result = audit_tess_tce_candidate_linkage(*args)
        self.assertEqual(result["status"], "unresolved")
        self.assertFalse(result["identity_checks"]["same_search_identifier"])

    def test_rejects_manifest_download_hash_mismatch(self):
        args = list(_inputs())
        args[4]["file_sha256"] = "c" * 64
        result = audit_tess_tce_candidate_linkage(*args)
        self.assertEqual(result["status"], "unresolved")
        self.assertFalse(result["identity_checks"]["downloaded_xml_hash_matches_card"])

    def test_reports_decimal_precision_consistency_without_overriding_strict_conflict(self):
        args = list(_inputs())
        csv_card, xml_card, exomast, _, _ = args
        csv_fit = csv_card["evidence_case"]["provenance"]["selected_fit_values"]
        xml_fit = xml_card["evidence_case"]["provenance"]["diagnostics"]["all_transits_fit"]["model_parameters"]
        csv_fit["period_days"] = 2.75639
        csv_fit["duration_hours"] = 3.31009
        csv_fit["depth_ppm"] = 2670.21
        xml_fit["orbitalPeriodDays"]["value"] = "2.7563940624080074"
        xml_fit["orbitalPeriodDays"]["uncertainty"] = "3.6096428E-6"
        xml_fit["transitDurationHours"]["value"] = "3.31009357191565"
        xml_fit["transitDurationHours"]["uncertainty"] = "0.11690154"
        xml_fit["transitDepthPpm"]["value"] = "2670.2144473413096"
        xml_fit["transitDepthPpm"]["uncertainty"] = "111.75024"
        exo_header = exomast["tce_metadata"]["DV Data Header"]
        exo_header["TPERIOD"] = 2.7563940624080074
        exo_header["TDUR"] = 3.31009357191565
        exo_header["TDEPTH"] = 2670.2144473413096

        result = audit_tess_tce_candidate_linkage(*args)
        self.assertEqual(result["status"], "same_search_context_with_measurement_conflict")
        for field in ("period_days", "duration_hours", "depth_ppm"):
            comparison = result["fit_measurement_comparisons_csv_vs_xml_all_transits_fit"][field]
            self.assertFalse(comparison["matches"])
            self.assertTrue(
                comparison["left_precision_diagnostic"]["rounds_to_same_decimal_value"]
            )
            self.assertTrue(comparison["left_precision_diagnostic"]["diagnostic_only"])
            self.assertTrue(comparison["left_precision_diagnostic"]["not_used_for_status"])
            self.assertTrue(comparison["within_3_reference_uncertainties"])
            self.assertTrue(comparison["uncertainty_diagnostic_only"])
        period = result["fit_measurement_comparisons_csv_vs_xml_all_transits_fit"]["period_days"]
        self.assertAlmostEqual(
            period["difference_in_reference_uncertainties"],
            1.1254321362,
            places=6,
        )

    def test_rejects_fit_measurement_conflict(self):
        args = list(_inputs())
        args[0]["evidence_case"]["provenance"]["selected_fit_values"]["depth_ppm"] = 900.0
        result = audit_tess_tce_candidate_linkage(*args)
        self.assertEqual(result["status"], "same_search_context_with_measurement_conflict")
        self.assertFalse(result["fit_measurement_comparisons_csv_vs_xml_all_transits_fit"]["depth_ppm"]["matches"])


if __name__ == "__main__":
    unittest.main()
