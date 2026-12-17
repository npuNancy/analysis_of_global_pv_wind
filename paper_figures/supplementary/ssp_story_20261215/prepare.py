"""Country-level annual net loss and generation in 2050–2059, per MW of valid capacity."""
import os
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

from paper_figures.common.io import write_csv
from paper_figures.common.spatial import assign, countries
from paper_figures.config import MODELS, ROOT, SSPS, TECHS
from paper_figures.supplementary.rq2_siting_loss.prepare_dispatch_cohorts import (
    DISPATCH,
    GEM,
    release,
    verified,
)

SUPP = ROOT / "paper_figures/supplementary"
OUT = ROOT / "document/ssp_story_20261215/source_data/countries_2050s.csv"
YEARS = np.arange(2050, 2060)
KEYS = ["tech", "model", "climate_ssp", "method"]
FIELDS = ["capacity_mw", "net_loss_mwh", "generation_mwh"]
boundaries = lru_cache(maxsize=1)(countries)
MIRROR = Path(os.environ.get("SSP_DATA_ROOT", "/"))


def local_file(entry):
    return verified({**entry, "path": MIRROR / entry["path"].lstrip("/")})


def summarize(task):
    tech, model, climate, method, entry, reference = task
    with np.load(local_file(entry), allow_pickle=False) as data:
        np.testing.assert_array_equal(data["years"][-10:], YEARS)
        supported = data["common_support"]
        if method == "fixed":
            path = SUPP / f"rq2_siting_loss/outputs/source_data/fixed2025_{tech}_2050s.npz"
            with np.load(path, allow_pickle=False) as stock:
                loc = pd.Index(data["grid_id"]).get_indexer(stock["grid_id"])
                assert (loc >= 0).all() and supported[loc].all()
                capacity = stock["capacity"]
                loss = stock["net_loss"][stock["models"].tolist().index(model),
                                         stock["ssps"].tolist().index(climate)]
                np.testing.assert_allclose(data["source_latitude"][loc], stock["lat"])
                np.testing.assert_allclose(data["source_longitude"][loc], stock["lon"])
        else:
            loc = np.flatnonzero(supported & (data["capacity_mw"][-1] > 0))
        archive_capacity = data["capacity_mw"][-10:, loc]
        assert (archive_capacity > 0).all() and (archive_capacity == archive_capacity[0]).all()
        if method == "dispatch":
            capacity = archive_capacity[0]
        # For fixed stock, apply per-MW values at the same grid IDs to 2025 capacities.
        net = data["net_loss_mwh"][-10:, loc] / archive_capacity
        generation = data["generation_mwh"][-10:, loc] / archive_capacity
        if method == "fixed":
            np.testing.assert_allclose(net.mean(axis=0), loss, atol=1e-8)
        else:
            loss = net.mean(axis=0)
        # Use station grid centres for country assignment in both layouts.
        iso = assign(data["longitude"][loc], data["latitude"][loc], boundaries())

    annual = np.column_stack((np.full(len(YEARS), capacity.sum()), net @ capacity, generation @ capacity))
    np.testing.assert_allclose(annual, reference, rtol=1e-8)
    frame = pd.DataFrame({"iso": iso, "capacity_mw": capacity, "net_loss_mwh": loss * capacity,
                          "generation_mwh": generation.mean(axis=0) * capacity})
    by_country = frame.groupby("iso", as_index=False)[FIELDS].sum()
    np.testing.assert_allclose(by_country[FIELDS].sum(), reference.mean(axis=0), rtol=1e-8)
    by_country["loss"] = by_country.net_loss_mwh / by_country.capacity_mw
    by_country["generation"] = by_country.generation_mwh / by_country.capacity_mw
    print(tech, model, climate, method, len(by_country), "groups verified", flush=True)
    return by_country.assign(tech=tech, model=model, climate_ssp=climate, method=method)


def tasks():
    for method, root in (("fixed", GEM), ("dispatch", DISPATCH)):
        index, checksum = release(MIRROR / root.relative_to("/"))
        print(root, checksum, flush=True)
        entries = {(e["tech"], e["model"], e["climate_ssp"], e["station_ssp"]): e
                   for e in index["annual_archives"] if e["phase"] == "future"}
        if method == "fixed":
            table = pd.read_csv(SUPP / "global_metric_trends/outputs/source_data/gem2025_fixed_models.csv")
            table = table.rename(columns={"pathway": "climate_ssp"})
        else:
            table = pd.read_csv(local_file(index["summaries"]["global_annual_models.csv"]))
            table = table[table.station_ssp == table.climate_ssp]
        for tech, model, climate in product(TECHS, MODELS, SSPS):
            station = "ssp560" if method == "fixed" and climate == "ssp585" else climate
            entry = entries[tech, model, climate, station]
            selected = table[(table.tech == tech) & (table.model == model) & (table.climate_ssp == climate)]
            reference = selected.set_index("year").loc[YEARS, FIELDS].to_numpy()
            yield tech, model, climate, method, entry, reference


def main():
    workers = int(os.environ.get("SLURM_CPUS_PER_TASK", "1"))
    with ProcessPoolExecutor(max_workers=workers) as pool:
        data = pd.concat(pool.map(summarize, list(tasks())), ignore_index=True)
    data = data[KEYS + ["iso", "capacity_mw", "loss", "generation"]].sort_values(KEYS + ["iso"])
    assert not data.duplicated(KEYS + ["iso"]).any() and data.notna().all().all()
    write_csv(OUT, data)
    print(f"Verified all 480 annual totals and wrote {len(data)} rows to {OUT}")


if __name__ == "__main__":
    main()
