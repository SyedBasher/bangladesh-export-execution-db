* Observed EPB firm-product links. These are registry relationships, not capacity claims.
* Run from the repository root: the paths below are relative to it.
clear all
set more off

use "data/public/firm_registry/firm_product_links_seed.dta", clear

tab hs2

* Count distinct HS4 codes per firm using official Stata only. `egen ... = nvals()` comes
* from Nick Cox's egenmore package on SSC and errors on a stock installation, so the
* tag-and-total idiom is used instead.
egen byte _tag = tag(epb_exporter_id hs4)
bysort epb_exporter_id: egen n_hs4 = total(_tag)
drop _tag

label variable n_hs4 "Distinct observed HS4 codes for this firm"

list company_name observed_hs_code hs4 n_hs4 link_type in 1/25, noobs abbreviate(28)

* observed_hs_code is the registration string exactly as EPB published it and is usually
* HS4, occasionally HS8. hs4 is the normalised join key to the product-market tables.
tab observed_digits
