import math
import os
import tempfile
import unittest

from econparity import compare, compare_pair, export, read_csv, write_csv
from econparity.cli import main
from econparity.results import Result, normalize_term


def make(label, est, se, **kw):
    return Result(label, dict(est), dict(se), **kw)


class TestReadWrite(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.dir.cleanup()

    def path(self, name):
        return os.path.join(self.dir.name, name)

    def test_round_trip_keeps_full_precision(self):
        p = self.path("a.csv")
        write_csv(p, ["_cons", "x"], [0.1 + 0.2, 1 / 3], [0.5, 2 / 7], nobs=100, n_clusters=12, n_params=2)
        r = read_csv(p)
        self.assertEqual(r.label, "a")
        self.assertEqual(r.terms, ["(Intercept)", "x"])
        self.assertEqual(r.estimates["x"], 1 / 3)
        self.assertEqual(r.std_errors["x"], 2 / 7)
        self.assertEqual((r.nobs, r.n_clusters, r.n_params), (100, 12, 2))

    def test_reads_broom_tidy_columns(self):
        p = self.path("broom.csv")
        with open(p, "w") as f:
            f.write("term,estimate,std.error,statistic,p.value\n")
            f.write('"(Intercept)",1.5,0.25,6,0.001\n"x",2,0.5,4,0.01\n')
        r = read_csv(p, label="R")
        self.assertEqual(r.label, "R")
        self.assertEqual(r.std_errors["x"], 0.5)
        self.assertIsNone(r.nobs)

    def test_missing_column_is_reported(self):
        p = self.path("bad.csv")
        with open(p, "w") as f:
            f.write("term,estimate\nx,1\n")
        with self.assertRaisesRegex(ValueError, "std_error"):
            read_csv(p)

    def test_stata_missing_values_become_none(self):
        p = self.path("stata.csv")
        with open(p, "w") as f:
            f.write("term,estimate,std_error,nobs,n_clusters,n_params\nx,1,0.1,50,.,2\n")
        self.assertIsNone(read_csv(p).n_clusters)

    def test_intercept_aliases(self):
        for name in ["_cons", "(Intercept)", "Intercept", "const"]:
            self.assertEqual(normalize_term(name), "(Intercept)")
        self.assertEqual(normalize_term("constant_term"), "constant_term")


class TestCompare(unittest.TestCase):
    est = {"(Intercept)": 1.0, "x": 2.0, "z": -0.5}
    se = {"(Intercept)": 0.3, "x": 0.1, "z": 0.2}

    def test_identical_results_match(self):
        cmp = compare_pair(make("stata", self.est, self.se, nobs=100),
                           make("r", self.est, self.se, nobs=100))
        self.assertTrue(cmp.all_match)
        self.assertIn("match", cmp.notes[0])

    def test_tiny_numerical_noise_still_matches(self):
        noisy = {k: v * (1 + 1e-12) for k, v in self.est.items()}
        self.assertTrue(compare_pair(make("a", self.est, self.se), make("b", noisy, self.se)).all_match)

    def test_constant_factor_is_named_as_hc1_correction(self):
        n, k = 32, 3
        factor = math.sqrt(n / (n - k))
        hc1 = {t: s * factor for t, s in self.se.items()}
        cmp = compare_pair(make("hc0", self.est, self.se, nobs=n, n_params=k),
                           make("hc1", self.est, hc1, nobs=n, n_params=k))
        self.assertTrue(cmp.estimates_match)
        self.assertFalse(cmp.std_errors_match)
        text = " ".join(cmp.notes)
        self.assertIn("constant factor", text)
        self.assertIn("sqrt(n/(n-k))", text)

    def test_constant_factor_is_named_as_stata_cluster_correction(self):
        n, k, g = 500, 3, 40
        factor = math.sqrt(g / (g - 1) * (n - 1) / (n - k))
        stata = {t: s * factor for t, s in self.se.items()}
        cmp = compare_pair(make("r", self.est, self.se, nobs=n, n_params=k, n_clusters=g),
                           make("stata", self.est, stata, nobs=n, n_params=k, n_clusters=g))
        self.assertIn("Stata's cluster correction", " ".join(cmp.notes))

    def test_varying_ratios_point_to_different_estimator(self):
        other = {"(Intercept)": 0.35, "x": 0.1, "z": 0.3}
        cmp = compare_pair(make("iid", self.est, self.se), make("robust", self.est, other))
        self.assertIn("different variance estimators", " ".join(cmp.notes))

    def test_different_estimates_stop_the_se_diagnosis(self):
        other = dict(self.est, x=2.5)
        cmp = compare_pair(make("a", self.est, self.se), make("b", other, self.se))
        self.assertFalse(cmp.estimates_match)
        self.assertIn("not the same", " ".join(cmp.notes))
        self.assertNotIn("variance estimator", " ".join(cmp.notes))

    def test_sample_size_and_term_mismatch_are_explained(self):
        fewer = {t: v for t, v in self.est.items() if t != "z"}
        fewer_se = {t: v for t, v in self.se.items() if t != "z"}
        cmp = compare_pair(make("stata", self.est, self.se, nobs=1000),
                           make("r", fewer, fewer_se, nobs=987))
        self.assertFalse(cmp.all_match)
        self.assertEqual(cmp.only_reference, ["z"])
        text = " ".join(cmp.notes)
        self.assertIn("Sample sizes differ", text)
        self.assertIn("singleton", text)
        self.assertIn("only one source", text)

    def test_compare_uses_first_as_reference_and_needs_unique_labels(self):
        a, b, c = (make(l, self.est, self.se) for l in "abc")
        out = compare([a, b, c])
        self.assertEqual([x.other.label for x in out], ["b", "c"])
        with self.assertRaises(ValueError):
            compare([a, make("a", self.est, self.se)])
        with self.assertRaises(ValueError):
            compare([a])


class FakeStatsmodels:
    """Mimics the statsmodels results attributes econparity reads."""

    class _Series(dict):
        @property
        def index(self):
            return list(self.keys())

    def __init__(self):
        self.params = self._Series(const=1.0, x=2.0)
        self.bse = self._Series(const=0.1, x=0.2)
        self.nobs = 50.0


class FakePyfixest:
    """Mimics the pyfixest model methods econparity reads."""

    def __init__(self):
        self._N = 50

    def coef(self):
        return FakeStatsmodels._Series(x=2.0)

    def se(self):
        return FakeStatsmodels._Series(x=0.2)


class TestExportAndCli(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.dir.cleanup()

    def path(self, name):
        return os.path.join(self.dir.name, name)

    def test_export_statsmodels_like(self):
        p = self.path("py.csv")
        export(FakeStatsmodels(), p)
        r = read_csv(p)
        self.assertEqual(r.terms, ["(Intercept)", "x"])
        self.assertEqual((r.nobs, r.n_params), (50, 2))

    def test_export_pyfixest_like(self):
        p = self.path("pf.csv")
        export(FakePyfixest(), p, n_clusters=10)
        r = read_csv(p)
        self.assertEqual((r.nobs, r.n_clusters, r.n_params), (50, 10, None))

    def test_export_rejects_unknown_models(self):
        with self.assertRaises(TypeError):
            export(object(), self.path("x.csv"))

    def test_cli_exit_codes(self):
        a, b, c = self.path("a.csv"), self.path("b.csv"), self.path("c.csv")
        write_csv(a, ["x"], [1.0], [0.1])
        write_csv(b, ["x"], [1.0], [0.1])
        write_csv(c, ["x"], [1.5], [0.1])
        self.assertEqual(main([a, f"R={b}"]), 0)
        self.assertEqual(main([a, c]), 1)
        self.assertEqual(main([a, self.path("missing.csv")]), 2)


if __name__ == "__main__":
    unittest.main()
