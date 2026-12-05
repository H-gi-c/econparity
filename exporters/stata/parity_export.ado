*! parity_export 0.1.0
*! Export the last estimation results to econparity's CSV format.
*!
*!   regress y x1 x2, vce(cluster id)
*!   parity_export using "stata.csv", replace
*!
*! Omitted and base-level terms (zero variance) are skipped.

program define parity_export
    version 14
    syntax using/ [, REPLACE]

    if "`e(cmd)'" == "" {
        display as error "no estimation results found; run a regression first"
        exit 301
    }

    tempname b V fh
    matrix `b' = e(b)
    matrix `V' = e(V)
    local names : colfullnames `b'
    local k = colsof(`b')

    local N = e(N)
    local G = e(N_clust)
    local rank = e(rank)
    foreach x in N G rank {
        if missing(``x'') local `x' ""
    }

    file open `fh' using `"`using'"', write text `replace'
    file write `fh' "term,estimate,std_error,nobs,n_clusters,n_params" _n
    forvalues j = 1/`k' {
        local var = `V'[`j', `j']
        if `var' == 0 | missing(`var') continue
        local term : word `j' of `names'
        local est : display %24.17g `b'[1, `j']
        local se  : display %24.17g sqrt(`var')
        local est = strtrim("`est'")
        local se  = strtrim("`se'")
        file write `fh' `"`term',`est',`se',`N',`G',`rank'"' _n
    }
    file close `fh'
    display as text `"econparity results written to `using'"'
end
