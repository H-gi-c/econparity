# Fit the same regression (mpg ~ wt + hp on mtcars) several ways and export
# each result for econparity. Run from the repository root:
#
#   Rscript examples/mtcars_demo.R
#   econparity examples/output/lm_iid.csv examples/output/feols_iid.csv
#   econparity examples/output/hc0.csv examples/output/feols_hetero.csv
#   econparity examples/output/lm_iid.csv examples/output/feols_hetero.csv
#   econparity examples/output/lm_iid.csv examples/output/lm_drop_first.csv

source("exporters/r/parity_export.R")
suppressMessages(library(fixest))

out <- "examples/output"
dir.create(out, showWarnings = FALSE, recursive = TRUE)

# 1. Base R, iid standard errors
m_lm <- lm(mpg ~ wt + hp, data = mtcars)
parity_export(m_lm, file.path(out, "lm_iid.csv"))

# 2. fixest, iid standard errors: should match (1) exactly
m_iid <- feols(mpg ~ wt + hp, data = mtcars, vcov = "iid")
parity_export(m_iid, file.path(out, "feols_iid.csv"))

# 3. fixest, heteroskedasticity-robust standard errors
m_het <- feols(mpg ~ wt + hp, data = mtcars, vcov = "hetero")
parity_export(m_het, file.path(out, "feols_hetero.csv"))

# 4. HC0 robust standard errors computed by hand (no small-sample correction)
X <- model.matrix(m_lm)
e <- residuals(m_lm)
bread <- solve(crossprod(X))
V_hc0 <- bread %*% crossprod(X * e) %*% bread
hc0 <- data.frame(
  term = colnames(X),
  estimate = format(coef(m_lm), digits = 17),
  std_error = format(sqrt(diag(V_hc0)), digits = 17),
  nobs = nrow(X),
  n_params = ncol(X)
)
write.csv(hc0, file.path(out, "hc0.csv"), row.names = FALSE)

# 5. Same model on a slightly different sample (first row dropped)
m_drop <- lm(mpg ~ wt + hp, data = mtcars[-1, ])
parity_export(m_drop, file.path(out, "lm_drop_first.csv"))

cat("Wrote results to", out, "\n")
