# Export a fitted R model to econparity's CSV format.
#
#   source("parity_export.R")
#   m <- fixest::feols(y ~ x | id, data, cluster = ~id)
#   parity_export(m, "r.csv")
#
# Works with fixest models and with anything coef(summary(model)) handles
# (lm, glm, ...). For fixest, the number of clusters and of estimated
# parameters (including absorbed fixed effects) are recorded too.

parity_export <- function(model, file, n_clusters = NA) {
  n_params <- NA
  if (inherits(model, "fixest")) {
    ct <- fixest::coeftable(model)
    v <- stats::vcov(model)
    if (is.na(n_clusters) && !is.null(attr(v, "G"))) n_clusters <- min(attr(v, "G"))
    if (!is.null(attr(v, "df.K"))) n_params <- attr(v, "df.K")
  } else {
    ct <- coef(summary(model))
    n_params <- nrow(ct)
  }
  nobs <- tryCatch(stats::nobs(model), error = function(e) NA)

  out <- data.frame(
    term = rownames(ct),
    estimate = format(ct[, 1], digits = 17),
    std_error = format(ct[, 2], digits = 17),
    nobs = nobs,
    n_clusters = n_clusters,
    n_params = n_params,
    row.names = NULL,
    stringsAsFactors = FALSE
  )
  utils::write.csv(out, file, row.names = FALSE, na = "")
  invisible(out)
}
