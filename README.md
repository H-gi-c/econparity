# econparity

**Check that a regression gives the same answer in Stata, R and Python, and find out why it doesn't.**

Applied economists move between Stata, R and Python all the time, and the "same" regression often
gives slightly different results in each. Usually the cause is a default nobody wrote down: a
small-sample correction, how clustered standard errors are scaled, or singleton observations that
one package drops and another keeps. Tracking that down by hand takes hours.

econparity takes the results from each language, compares them term by term, and tells you what
kind of difference it is.

```
$ econparity examples/output/hc0.csv examples/output/feols_hetero.csv

feols_hetero vs hc0
-------------------
Result: DIFFERENT
Estimates: match (max relative difference 2.77e-14)
Std. errors: differ
  term                  est hc0  est feols_hetero          se hc0  se feols_hetero   se ratio
  (Intercept)           37.2273           37.2273         1.93891         2.03674     1.0505
  wt                   -3.87783          -3.87783        0.619928        0.651204     1.0505
  hp                 -0.0317729        -0.0317729      0.00664606      0.00698136     1.0505
Why:
  - Standard errors differ by one constant factor (1.050451, larger in feols_hetero)
    across all terms. That usually means the same variance estimator with a different
    small-sample (degrees-of-freedom) correction.
  - The factor equals sqrt(n/(n-k)) with n=32, k=3 (e.g. HC1 vs HC0 robust SEs).
```

## What it diagnoses

| What it sees | What it tells you |
|---|---|
| Different N | Different sample: missing values or singleton groups (Stata's `reghdfe` drops singletons by default) |
| Terms in only one source | Naming of factor levels or interactions, base levels, or collinear terms dropped |
| Point estimates differ | The models aren't the same yet, so it stops before comparing SEs |
| SEs differ by one constant factor | Same estimator, different small-sample correction, and which one when it can tell: `sqrt(n/(n-k))`, `sqrt((n-1)/(n-k))`, `sqrt(G/(G-1))`, Stata's cluster correction |
| SE ratios vary by term | Different variance estimators (iid / robust / clustered) or different cluster variables |

## Usage

**1. Export the result from each language** to a small CSV (`term, estimate, std_error`, plus
optional `nobs`, `n_clusters`, `n_params`).

Stata (copy `exporters/stata/parity_export.ado` to your ado path):

```stata
reghdfe y x1 x2, absorb(id) vce(cluster id)
parity_export using "stata.csv", replace
```

R:

```r
source("exporters/r/parity_export.R")
m <- fixest::feols(y ~ x1 + x2 | id, data, cluster = ~id)
parity_export(m, "r.csv")
```

The output of `broom::tidy()` written with `write.csv()` works too.

Python (statsmodels or pyfixest):

```python
import econparity
econparity.export(fit, "python.csv")
```

**2. Compare.** The first file is the reference:

```bash
econparity stata.csv r.csv python.csv
econparity Stata=stata.csv R=r.csv     # custom labels
```

The exit code is 0 if everything matches and 1 if not, so it can run in a replication package's
CI. Use `--rtol` / `--atol` to change the tolerance (default 1e-6 relative).

## Install

```bash
pip install git+https://github.com/H-gi-c/econparity
```

No dependencies beyond the Python standard library (Python 3.8+).

## Try it

`examples/mtcars_demo.R` fits one model five ways in R and writes the results to
`examples/output/`, so you can run the comparisons above without any data of your own.

## Status and roadmap

Early (v0.1). The R exporter and the comparison logic are tested against real `lm` and `fixest`
output, including fixest's clustered standard errors. The Stata exporter has not been tested in
Stata yet.

Next:

- Map factor-level and interaction names across languages (`2.group`, `group2`, `C(group)[T.2]`)
- Account for absorbed fixed effects in the degrees-of-freedom diagnosis
- Test cases against `reghdfe`, `fixest` and `pyfixest` on shared datasets
- Run the specification in all three languages directly (via `pystata` and `rpy2`)

Contributions and bug reports with two results that don't match are very welcome.

## License

MIT
