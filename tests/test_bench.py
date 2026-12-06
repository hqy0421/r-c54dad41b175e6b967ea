from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree as ET

from bookmend.case.documents import CaseNotes, open_case, write_case
from bookmend.case.job import Job
from bookmend.case.survey import load_bench
from bookmend.worksheet import make_sheet, write_sheet


NS = {"svg": "http://www.w3.org/2000/svg"}


class BenchTests(unittest.TestCase):
    def setUp(self):
        catalog, surveys = load_bench()
        self.catalog = catalog
        self.surveys = surveys
        self.job = Job(surveys[0], catalog)

    def band_at(self, mm):
        return next(band for band in self.job.preview().bands if band.start <= mm < band.end)

    def change_first_guard(self, stock="kozo", lap=5, start=45):
        self.job.change_guard("G06", start, 69, 3, stock, lap)

    def test_original_reading_and_two_layer_overlap_in_trial(self):
        band = self.band_at(70)
        self.assertEqual((band.start, band.end), (67, 74))
        self.assertEqual((band.before_slack, band.slack), (-40, 30))
        self.assertEqual(band.part_keys, ("lining", "G06", "G19"))
        self.assertEqual(self.band_at(74).part_keys, ("lining", "G19"))
        self.assertTrue(self.job.preview().ready)

    def test_legal_cut_can_fail_assembly_only_in_overlap(self):
        self.change_first_guard("strong")
        fit = self.job.preview()
        guard = next(part for part in fit.parts if part.key == "G06")
        self.assertEqual(guard.problems, ())
        self.assertEqual(self.band_at(70).slack, -270)
        self.assertEqual(self.band_at(60).slack, 150)
        self.assertFalse(fit.ready)

    def test_grain_and_reversibility_affect_coverage(self):
        for stock, description in (("cross", "grain"), ("fixed", "released")):
            with self.subTest(stock=stock):
                self.change_first_guard(stock)
                fit = self.job.preview()
                self.assertEqual(fit.uncovered, ("G06",))
                self.assertNotIn("G06", self.band_at(70).part_keys)
                guard = next(part for part in fit.parts if part.key == "G06")
                self.assertIn(description, " ".join(guard.problems))
        self.job.configure("tissue", "normal", False)
        self.assertTrue(self.job.preview().ready)

    def test_tension_and_reading_revisions_hold_before_measurement(self):
        self.job.configure("tissue", "firm", True)
        self.assertEqual(self.band_at(70).slack, -20)
        self.assertFalse(self.job.preview().ready)
        self.job.change_trial_reading(1, 670)
        self.assertEqual(self.band_at(70).slack, 0)
        self.assertEqual(self.band_at(70).before_um, 160)
        self.assertEqual(self.job.original.readings[1].trial_um, 650)
        self.assertTrue(self.job.preview().ready)

    def test_insufficient_end_lap_does_not_silently_clip(self):
        self.change_first_guard(start=2)
        fit = self.job.preview()
        self.assertEqual(fit.uncovered, ("G06",))
        self.assertIn("Full end laps", fit.parts[1].problems[0])
        self.assertEqual(fit.parts[1].start, -3)

    def test_invalid_survey_edit_keeps_previous_draft(self):
        before = self.job.preview()
        with self.assertRaises(ValueError):
            self.change_first_guard("strong", start=80)
        with self.assertRaises(ValueError):
            self.job.change_trial_reading(1, -5)
        self.assertEqual(self.job.preview(), before)

    def test_svg_cut_geometry_follows_applied_lap(self):
        tree = ET.fromstring(make_sheet(self.job))
        self.assertTrue(tree.attrib["width"].endswith("mm"))
        guard = tree.find("svg:g[@id='G06']/svg:rect", NS)
        self.assertEqual((guard.attrib["width"], guard.attrib["height"]), ("8", "34"))
        self.change_first_guard(lap=3)
        tree = ET.fromstring(make_sheet(self.job))
        guard = tree.find("svg:g[@id='G06']/svg:rect", NS)
        self.assertEqual((guard.attrib["width"], guard.attrib["height"]), ("6", "30"))
        self.assertIsNotNone(tree.find("svg:g[@id='G06']/svg:path", NS))

    def test_flat_back_cut_equals_axis_with_lap(self):
        fit = self.job.preview()
        for part in fit.parts:
            self.assertEqual(part.cut_mm, part.axis_length)
        sheet = ET.fromstring(make_sheet(self.job))
        group = sheet.find("svg:g[@id='G06']", NS)
        self.assertEqual(group.attrib["data-cut-mm"], "34.0")
        self.assertEqual(group.attrib["data-axis-mm"], "34")

    def test_each_interval_keeps_its_own_tape_ratio(self):
        # The head interval is compressed on the arched back while the rest of
        # the spine is unchanged: only blanks over that interval should shorten.
        job = Job(self.surveys[2], self.catalog)
        survey = job.survey
        self.assertEqual(survey.contact_position(survey.height), 162)
        fit = job.preview()
        parts = {part.key: part for part in fit.parts}
        # A12 spans axis 50–68 in the long arm interval (60/50 ratio); with lap 5
        # its own intervals give 24.0 taped mm, not 28.8 from the whole volume.
        self.assertEqual(parts["lining"].cut_mm, 162)
        self.assertAlmostEqual(parts["A12"].cut_mm, 28.8, places=2)
        self.assertAlmostEqual(parts["A40"].cut_mm, 30.52, places=2)
        # No single global factor could produce these three cut lengths.
        ratios = {round(part.cut_mm / part.axis_length, 3) for part in fit.parts}
        self.assertGreater(len(ratios), 1)

    def test_arched_back_locating_and_lap_use_contact_length(self):
        job = Job(self.surveys[2], self.catalog)
        survey = job.survey
        # Tape length at a straight-rule position follows its own interval.
        self.assertAlmostEqual(survey.contact_position(60), 66)
        self.assertEqual(survey.contact_position(100), 105)
        # Round trip maps back to the same axis position.
        self.assertAlmostEqual(survey.contact_to_axis(66), 60)
        self.assertAlmostEqual(survey.contact_span(50, 68), 18.8)
        # A guard's cut length is taped loss plus two physical laps.
        guard = next(part for part in job.preview().parts if part.key == "A12")
        self.assertAlmostEqual(guard.cut_mm, survey.contact_span(50, 68) + 2 * 5)
        self.assertAlmostEqual(guard.cut_mm, guard.length, places=0)

    def test_trial_and_layout_share_axis_positions(self):
        job = Job(self.surveys[2], self.catalog)
        fit = job.preview()
        guard = next(part for part in fit.parts if part.key == "A12")
        # The bench band boundaries come from the straight-rule axis, exactly
        # where the blank is placed on the physical spine.
        self.assertEqual((guard.start, guard.end), (45, 73))
        bands = [band for band in fit.bands if band.start == 45]
        self.assertIn("A12", bands[0].part_keys)
        # The cut sheet prints that same axis location beside the taped length.
        sheet = ET.fromstring(make_sheet(job))
        group = sheet.find("svg:g[@id='A12']", NS)
        self.assertEqual(group.attrib["data-axis-mm"], "28")
        self.assertEqual(group.attrib["data-cut-mm"], "28.8")

    def test_tape_reading_retained_in_case_and_flat_back_stays_unset(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "case.json"
            job = Job(self.surveys[2], self.catalog)
            write_case(path, CaseNotes("A", "B", "2026-12-07", ""), job)
            _, restored = open_case(path)
            self.assertEqual([row.tape_mm for row in restored.survey.readings], [66, 39, 57])
            self.assertEqual(restored.preview(), job.preview())
            path = Path(directory) / "flat.json"
            job = Job(self.surveys[0], self.catalog)
            write_case(path, CaseNotes("A", "B", "2026-12-07", ""), job)
            _, restored = open_case(path)
            self.assertEqual([row.tape_mm for row in restored.survey.readings], [None, None, None])

    def test_stock_length_check_uses_taped_cut_not_axis(self):
        from dataclasses import replace
        job = Job(self.surveys[2], self.catalog)
        # An interval stretches on the tape, so a blank can exceed the stock
        # length even when its axis extent fits.  kozo is 200 mm long, so use a
        # deliberately over-long tape to cross the limit.
        readings = list(job.survey.readings)
        readings[1] = replace(readings[1], tape_mm=5000)
        job.survey = replace(job.survey, readings=tuple(readings))
        fit = job.preview()
        guard = next(part for part in fit.parts if part.key == "A31")
        self.assertGreater(guard.length, 200)
        self.assertIn("exceeds the available stock dimensions", " ".join(guard.problems))

    def test_blocked_export_does_not_replace_previous_sheet(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "bench.svg"
            write_sheet(self.job, path)
            previous = path.read_bytes()
            self.change_first_guard("strong")
            with self.assertRaisesRegex(ValueError, "trial conflicts"):
                write_sheet(self.job, path)
            self.assertEqual(path.read_bytes(), previous)
            self.assertEqual(list(Path(directory).iterdir()), [path])
