* BEOED example screen.
* Run from the repository root: the paths below are relative to it.
clear all
set more off
global BEOED "data/public"
use "$BEOED/beoed_public_latest.dta", clear

* Illustrative screen: large/growing markets where Bangladesh's current share is low.
keep if destination_market_usd >= 50000000

* Stata treats missing as larger than any number, so `keep if market_cagr_5y > 0` alone
* would RETAIN every row whose growth is missing. Growth is missing by construction
* wherever the five-year base was absent or below the de minimis threshold, which is a
* large share of the file, so the missing test is not optional here.
keep if market_cagr_5y > 0 & !missing(market_cagr_5y)

* Optional and recommended: restrict to rows whose growth base is actually reliable.
* market_growth_status records this explicitly.
* keep if market_growth_status == "stable_base"

keep if bd_market_share < .01 & !missing(bd_market_share)

gsort -market_attractiveness -trade_familiarity_index
list hs6 product_name destination_name destination_market_usd market_cagr_5y bd_market_share ///
     market_attractiveness trade_familiarity_index in 1/25, noobs clean

* These are descriptive screening indices, not forecasts. See docs/interpretation.md.
