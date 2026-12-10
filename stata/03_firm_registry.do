* BEOED firm-capability seed: public professional/company data only
* Run from the repository root: the paths below are relative to it.
clear all
set more off

use "data/public/firm_registry/firm_registry_seed.dta", clear

describe
summarize n_observed_codes n_observed_hs4 capability_breadth_index

tab district
tab sector_group
list company_name sector_group district n_observed_hs4 in 1/15, noobs abbreviate(28)
