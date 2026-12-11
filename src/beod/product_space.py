from __future__ import annotations
from pathlib import Path
import numpy as np
import pandas as pd


def zscore(x):
    x = np.asarray(x, dtype=float)
    sd = np.nanstd(x)
    return (x-np.nanmean(x))/sd if sd > 0 else np.zeros_like(x, dtype=float)


DEFAULT_MIN_COUNTRY_EXPORTS_USD = 1_000_000_000.0
DEFAULT_MIN_COUNTRY_DIVERSITY = 1


def compute_latest_complexity(
    country_product_file: Path,
    bd_code: int = 50,
    min_country_exports_usd: float = DEFAULT_MIN_COUNTRY_EXPORTS_USD,
    min_country_diversity: int = DEFAULT_MIN_COUNTRY_DIVERSITY,
) -> tuple[pd.DataFrame,pd.DataFrame]:
    """Transparent Hausmann-Hidalgo-style RCA/ECI/PCI/product-space layer.

    The complexity literature estimates these measures on a filtered reporter set rather
    than on every economy that appears in the source. Micro-reporters and entrepot
    territories attain RCA>=1 on a handful of lines, which inflates the ubiquity of exactly
    the products the index is supposed to treat as rare and pushes noise into the tails of
    PCI. Economies below ``min_country_exports_usd`` of total merchandise exports, or below
    ``min_country_diversity`` products at RCA>=1, are therefore excluded from estimation.
    All products are retained, so PCI coverage of the screening file is unaffected.

    These remain internally derived measures. They should be benchmarked against an
    independent implementation before external publication of exact ECI/PCI ranks.
    """
    d = pd.read_parquet(country_product_file, columns=["country_code","hs6","export_value_usd"])
    d["hs6"] = d["hs6"].astype(str).str.zfill(6)
    # The product universe is fixed before any reporter filtering. Narrowing the rows first
    # would silently drop products exported only by excluded economies, and those products
    # would then be missing from the screening merge rather than merely uninformative.
    products = np.sort(d["hs6"].unique())
    world_exports_full = (
        d.groupby("hs6")["export_value_usd"].sum().reindex(products).fillna(0.0).to_numpy(float)
    )
    if min_country_exports_usd and min_country_exports_usd > 0:
        totals = d.groupby("country_code")["export_value_usd"].sum()
        keep = set(totals[totals >= float(min_country_exports_usd)].index.tolist())
        keep.add(bd_code)
        d = d[d["country_code"].isin(keep)]
    countries = np.sort(d["country_code"].unique())
    ci = {c:i for i,c in enumerate(countries)}
    pi = {p:i for i,p in enumerate(products)}
    X = np.zeros((len(countries),len(products)), dtype=np.float64)
    rr = d["country_code"].map(ci).to_numpy()
    cc = d["hs6"].map(pi).to_numpy()
    np.add.at(X, (rr,cc), d["export_value_usd"].to_numpy(float))
    ctot = X.sum(axis=1)
    ptot = X.sum(axis=0)
    world = X.sum()
    expected = np.outer(ctot,ptot)/world if world > 0 else np.zeros_like(X)
    rca = np.divide(X,expected,out=np.zeros_like(X),where=expected>0)
    M = (rca >= 1.0).astype(np.float64)
    kc = M.sum(axis=1)
    kp = M.sum(axis=0)
    valid_c = kc >= max(1, int(min_country_diversity))
    valid_p = kp > 0
    B = np.zeros_like(M)
    B[np.ix_(valid_c,valid_p)] = M[np.ix_(valid_c,valid_p)] / np.sqrt(np.outer(kc[valid_c],kp[valid_p]))
    U,S,Vt = np.linalg.svd(B,full_matrices=False)
    idx = 1 if len(S)>1 else 0
    eci_raw = np.divide(U[:,idx],np.sqrt(kc),out=np.full(len(kc),np.nan),where=kc>0)
    pci_raw = np.divide(Vt[idx,:],np.sqrt(kp),out=np.full(len(kp),np.nan),where=kp>0)

    if np.nanstd(eci_raw) > 0 and np.nanstd(kc) > 0:
        corr = np.corrcoef(np.nan_to_num(eci_raw),kc)[0,1]
        if np.isfinite(corr) and corr < 0:
            eci_raw *= -1
            pci_raw *= -1

    eci = zscore(eci_raw)
    pci = zscore(pci_raw)
    # An economy outside the estimation set contributes an all-zero row to B and would
    # otherwise be handed a numerically valid but meaningless ECI.
    eci = np.where(valid_c, eci, np.nan)
    cdf = pd.DataFrame({
        "country_code":countries,
        "eci":eci,
        "diversity_rca1":kc.astype(int),
        "total_exports_usd":ctot,
        "in_estimation_set":valid_c,
    })
    cdf["min_country_exports_usd"] = float(min_country_exports_usd)
    cdf["min_country_diversity"] = int(min_country_diversity)
    pdf = pd.DataFrame({
        "hs6":products,
        "pci":pci,
        "ubiquity_rca1":kp.astype(int),
        # Reported over all reporters, not just the estimation set, so the published world
        # market size stays comparable with the destination-market figures in the trade core layer.
        "world_exports_usd":world_exports_full,
        "world_exports_estimation_set_usd":ptot,
    })
    pdf["pci_rank"] = pdf["pci"].rank(method="min",ascending=False).astype("Int64")
    pdf["pci_percentile"] = pdf["pci"].rank(pct=True,method="average")

    if bd_code in ci:
        b = ci[bd_code]
        active = M[b,:]
        density = np.full(len(products),np.nan,dtype=float)
        M16 = M.astype(np.uint16)
        for start in range(0,len(products),300):
            end = min(start+300,len(products))
            co = M16[:,start:end].T @ M16
            den = np.maximum(kp[start:end,None],kp[None,:])
            phi = np.divide(co,den,out=np.zeros_like(co,dtype=float),where=den>0)
            for local,pidx in enumerate(range(start,end)):
                phi[local,pidx] = 0.0
            denom = phi.sum(axis=1)
            numer = phi @ active
            density[start:end] = np.divide(numer,denom,out=np.zeros_like(numer,dtype=float),where=denom>0)
        pdf["density_bd"] = density
        pdf["density_bd_percentile"] = pdf["density_bd"].rank(pct=True,method="average")
        pdf["rca_bd"] = rca[b,:]
        pdf["bd_rca1"] = active.astype(bool)
        pdf["bd_exports_usd"] = X[b,:]
    return cdf,pdf
