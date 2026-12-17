"""Generate the three wind and solar results figures for the 2050s briefing."""
import os
import sys
from pathlib import Path

import cartopy.crs as ccrs
import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import StrMethodFormatter

from paper_figures.common.plotting import configure, export_panel_png
from paper_figures.common.spatial import countries
from paper_figures.config import ROOT, SNAPSHOTS, SSP_COLORS, SSPS, TECHS

OUT = ROOT / "document/ssp_story_20261215"
DATA = OUT / "source_data"
SUPP = ROOT / "paper_figures/supplementary"
SCRIPTS = Path(os.environ.get("NATURE_FIGURE_SCRIPTS", "~/.codex/skills/nature-figure/scripts")).expanduser()
sys.path.insert(0, str(SCRIPTS))
from audit_panel_alignment import require_matplotlib_panel_alignment

W, H = 183 * 72 / 25.4, 78 * 72 / 25.4
INK, AXIS, GRID = "#152431", "#41505A", "#DCE2E6"
PURPLE = "#71418E"
TEAL, RUST = "#147B77", "#BB5629"
UNITS = {"wind": "MWh MW⁻¹ yr⁻¹", "solar": "MWh MWp⁻¹ yr⁻¹"}
MARKS = dict(zip(SSPS, "os^", strict=True))
PROJ = ccrs.PlateCarree()
TITLES = ["2030s", "2040s", "2050s"]


def global_data():
    fixed = pd.read_csv(SUPP / "global_metric_trends/outputs/source_data/gem2025_fixed_models.csv")
    fixed = fixed.rename(columns={"pathway": "climate_ssp"}).assign(station_ssp="fixed2025")
    dispatch = pd.read_csv(SUPP / "dispatch_2025/outputs/source_data/annual_models.csv")
    yearly = pd.concat([fixed.assign(method="fixed"), dispatch.assign(method="dispatch")])
    yearly = yearly.loc[yearly.tech.isin(TECHS) & yearly.year.between(2030, 2059)].copy()
    keys = ["tech", "climate_ssp", "method", "station_ssp", "model"]
    assert len(yearly) == 1440 and not yearly.duplicated(keys + ["year"]).any()
    exp = yearly[yearly.method == "dispatch"]
    assert exp.climate_ssp.eq(exp.station_ssp).all()
    assert yearly.capacity_mw.gt(0).all()
    yearly["decade"] = yearly.year // 10 * 10
    yearly["loss"] = yearly.net_loss_mwh / yearly.capacity_mw
    yearly["generation"] = yearly.generation_mwh / yearly.capacity_mw
    yearly["total_twh"] = yearly.net_loss_mwh / 1e6
    yearly["fraction"] = 100 * yearly.net_loss_mwh / yearly.normal_annual_mwh
    for x, y in [("loss", "unit_loss_mwh_per_mw"), ("generation", "unit_generation_mwh_per_mw"),
                 ("fraction", "loss_fraction_pct")]:
        np.testing.assert_allclose(yearly[x], yearly[y])
    vals = ["capacity_mw", "exposure_days", "total_twh", "loss", "generation", "fraction"]
    yearly[keys + ["year", "decade"] + vals].to_csv(DATA / "annual.csv", index=False)
    per_model = yearly.groupby(keys + ["decade"])[vals].mean()
    result = per_model.groupby(["tech", "method", "climate_ssp", "decade"]).mean()
    result.to_csv(DATA / "global_decades.csv")
    return result


def country_data(world):
    by_model = pd.read_csv(DATA / "countries_2050s.csv")
    ids = ["tech", "method", "climate_ssp", "iso"]
    assert by_model.groupby(ids).model.nunique().eq(4).all()
    assert not by_model.duplicated(ids + ["model"]).any()
    for key, g in by_model.groupby(ids[:-1]):
        reference = world.loc[(*key, 2050)]
        for v in ["loss", "generation"]:
            np.testing.assert_allclose(np.average(g[v], weights=g.capacity_mw), reference[v])
    d = by_model[~by_model.iso.isin(["UNASSIGNED", "AMBIGUOUS"])].groupby(ids).mean(numeric_only=True)
    d.to_csv(DATA / "country_means.csv")
    return d


def canvas():
    return plt.figure(figsize=(183/25.4, 78/25.4), dpi=300, facecolor="white")


def rect(x, top, w, h):
    return (x/W, 1-(top+h)/H, w/W, h/H)


def panel(fig, letter, title, x, width, row, *, geo=False):
    top = 19 if row == 0 else 122
    ax = fig.add_axes(rect(x, top, width, 68), projection=PROJ if geo else None)
    ax.set_gid(letter)
    ax.text(-20/width, 1+11/68, letter, weight="bold", va="center",
            fontsize=8.8, transform=ax.transAxes)
    ax.text(-8/width, 1+11/68, title, weight="bold", va="center",
            fontsize=7.1, transform=ax.transAxes)
    ax.tick_params(direction="out", length=2.1, width=.55, pad=2)
    if not geo:
        ax.set_axisbelow(True)
        ax.grid(axis="y", color=GRID, lw=.4)
    return ax


def key(fig, center, handles, *, length=1.6, gap=1.8, top=212, size=6.6):
    fig.legend(handles=handles, bbox_to_anchor=(center/W, 1-top/H), loc="center",
               ncol=len(handles), borderpad=0, borderaxespad=0, columnspacing=gap,
               handlelength=length, handletextpad=.48, fontsize=size)


def pathways(fig, center):
    key(fig, center, [Line2D([], [], color=SSP_COLORS[s], marker=MARKS[s], ms=3.8,
                             lw=1.1, label=s.upper()) for s in SSPS])


def trend(ax, d, metric, limits, ticks, unit):
    ax.set(xlim=(-.13, 2.13), ylim=limits, yticks=ticks)
    ax.set_xticks(range(3), TITLES)
    ax.set_ylabel(unit, labelpad=2)
    for s in SSPS:
        y = d.loc[s].loc[list(SNAPSHOTS), metric].to_numpy()
        assert min(y) > limits[0] and max(y) < limits[1], (metric, s, y)
        ax.plot(np.arange(3), y, marker=MARKS[s], color=SSP_COLORS[s],
                ms=4 if s == "ssp585" else 3.7, lw=1.12, mec="white", mew=.33)


def country_bars(ax, world, country, tech, names):
    order = ["World", *names]
    group = country.loc[(tech, "fixed")].loss.unstack()
    group["World"] = world.loc[(tech, "fixed")].xs(2050, level="decade").loss
    ax.axvspan(-.5, .5, color="#EDF2F6", zorder=-3)
    for s, dx in zip(SSPS, [-.245, 0, .245], strict=True):
        ax.bar(np.arange(len(order))+dx, group.loc[s, order], width=.228,
               color=SSP_COLORS[s], linewidth=0)
    step = 60 if tech == "wind" else 35
    ax.set(xlim=(-.53, len(order)-.5), ylim=(0, step*3.12), yticks=np.arange(4)*step)
    assert group[order].max().max() < 3.12*step
    ax.set_xticks(range(len(order)), order, fontsize=6.1)
    ax.set_ylabel(UNITS[tech], labelpad=2)
    ax.get_xticklabels()[0].set_weight("bold")


def histogram(ax, frame, tech, scenario):
    wind = tech == "wind"
    left, right, step = (-15, 420, 15) if wind else (20, 260, 10)
    ax.set(xlim=(left, right+step), ylim=(0, 24), yticks=[0, 6, 12, 18, 24])
    ax.set_xticks([0, 150, 300, 420] if wind else [50, 100, 150, 200, 260],
                  ["0", "150", "300", "≥420"] if wind else ["50", "100", "150", "200", "≥260"])
    ax.set_ylabel("Grid cells (%)", labelpad=2)
    ax.set_xlabel(UNITS[tech], labelpad=.9, fontsize=5.9)
    ax.grid(False)
    sub = frame[(frame.tech == tech) & (frame.climate_ssp == scenario)]
    for group, fill, line in [("suitable", "#F5B391", "#D98155"), ("fixed2025", "#9261B0", PURPLE)]:
        rows = sub[sub.domain == group]
        idx = np.clip(rows.left.to_numpy(), left, right)
        edges = np.arange(left, right+step*2, step)
        hist = np.histogram(idx, bins=edges, weights=rows.relative_frequency)[0] * 100
        np.testing.assert_allclose(hist.sum(), 100)
        assert hist.max() < ax.get_ylim()[1]
        ax.bar(edges[:-1], hist, width=step, align="edge", fc=fill, ec="none", alpha=.74)
        ax.stairs(hist, edges, color=line, lw=.68)
    ax.axvline(150, ls=(0, (2, 1.8)), lw=.6, color="#485567")
    pct = sub[sub.left >= 150].groupby("domain").relative_frequency.sum() * 100
    for y, value, color in [(.91, "≥150", INK), (.76, f'{pct.fixed2025:.1f}%', PURPLE),
                            (.61, f'{pct.suitable:.1f}%', "#AF502B")]:
        ax.text(.92, y, value, transform=ax.transAxes, ha="right", va="center",
                color=color, fontsize=6.5, weight="bold")


def fixed_figure(world, country):
    fig = canvas()
    bins = pd.read_csv(SUPP/"rq2_siting_loss/outputs/source_data/histogram_bins.csv")
    bins.to_csv(DATA/"grid_histograms.csv", index=False)
    high = bins[bins.left >= 150].groupby(["tech", "climate_ssp", "domain"]).relative_frequency.sum()
    high.rename("fraction_at_least_150").to_csv(DATA/"high_loss_share.csv")
    fleet = country.xs(("fixed", "ssp126"), level=("method", "climate_ssp"))
    names = fleet.capacity_mw.groupby("iso").sum().nlargest(6).index.tolist()
    for i, t in enumerate(TECHS):
        tag = "Wind" if i == 0 else "PV"
        a, b, c, d = "abcd" if i == 0 else "efgh"
        ax = panel(fig, a, f"{tag} exposure", 30, 77, i)
        curve = world.loc[(t,"fixed")]
        trend(ax, curve, "exposure_days", (29.8, 33.55), [30, 31, 32, 33], "Days yr⁻¹")
        ax = panel(fig, b, f"{tag} net loss", 141, 77, i)
        lim, ticks = ((119, 128), [120, 122, 124, 126, 128]) if not i else ((84, 92), [84, 86, 88, 90, 92])
        trend(ax, curve, "loss", lim, ticks, UNITS[t])
        ax = panel(fig, c, f"{tag} net loss by country, 2050s", 252, 126, i)
        country_bars(ax, world, country, t, names)
        ax = panel(fig, d, f"{tag} losses, SSP126, 2050s", 412, 99, i)
        histogram(ax, bins, t, "ssp126")
    pathways(fig, 116)
    key(fig, 311, [Patch(fc=SSP_COLORS[s], label=s.upper()) for s in SSPS], length=.95, gap=1.1)
    key(fig, 456, [Patch(fc="#9261B0", label="2025 sites"), Patch(fc="#F5B391", label="Suitable grids")],
        length=1.1, gap=1.1, top=215)
    save(fig, 1, [("abef", 0, 225), ("cg", 225, 385), ("dh", 385, W)])

    detail = canvas()
    for row, tech in enumerate(TECHS):
        tag = "Wind" if tech == "wind" else "Solar PV"
        for col, scenario in enumerate(SSPS):
            letter = "abcdef"[3*row+col]
            ax = panel(detail, letter, f"{tag} net loss, {scenario.upper()}, 2050s",
                       30+171*col, 139, row)
            histogram(ax, bins, tech, scenario)
    key(detail, W/2, [Patch(fc="#9261B0", label="2025 installed grids"),
                      Patch(fc="#F5B391", label="Suitable grids")], top=215)
    save(detail, "01_dh_all_ssps", [])

def geo_loss(fig, ax, sample, geometry, tech):
    # One colour scale for both technologies. The upper arrow includes all larger losses.
    scale = mpl.colors.Normalize(vmin=0, vmax=200, clip=True)
    cmap = mpl.colors.LinearSegmentedColormap.from_list(
        "net_loss", ["#FFF6C5", "#FEDD85", "#FBA851", "#F36B38", "#D52E28", "#871233"])
    shape_ids = {k for k, _, _ in geometry}
    assert set(sample.index) <= shape_ids and sample.loss.min() >= 0
    ax.set_extent([-180, 180, -57, 84.5], crs=PROJ)
    ax.set_facecolor("#F6F9FB")
    for iso, _, polygon in geometry:
        if polygon.bounds[3] < -57:
            continue
        color = cmap(scale(sample.loc[iso, "loss"])) if iso in sample.index else "#D9DFE2"
        ax.add_geometries([polygon], crs=PROJ, facecolor=color, edgecolor="#62656B", linewidth=.21)
    ax.gridlines(crs=PROJ, xlocs=[-120, 0, 120], ylocs=[-30, 0, 60],
                 ylim=(-39, 84), linewidth=.25, color="#657783", linestyle=":", alpha=.65)
    ax.set_yticks([-30, 0, 60], crs=PROJ)
    ax.set_yticklabels(["30°S", "0°", "60°N"], fontsize=5.5)
    for lon, name in zip([-120, 0, 120], ["120°W", "0°", "120°E"], strict=True):
        ax.text(lon, -55, name, ha="center", va="bottom", fontsize=5.3, color=AXIS, transform=PROJ)
    ax.spines["geo"].set_linewidth(.4)
    ax.spines["geo"].set_edgecolor("#7F8C94")
    cax = fig.add_axes(rect(387, 91.5, 121, 4.1), label="<colorbar>")
    bar = fig.colorbar(mpl.cm.ScalarMappable(norm=scale, cmap=cmap), cax=cax,
                       orientation="horizontal", extend="max", ticks=[0, 50, 100, 150, 200])
    bar.outline.set_linewidth(.36)
    bar.ax.tick_params(length=1.7, pad=1, width=.45, labelsize=5.8)
    fig.text(333/W, 1-96/H, UNITS[tech], fontsize=6, va="center")


def paired(ax, national, world, tech):
    wind = tech == "wind"
    paired = national.loc[tech, "dispatch", "ssp126"].join(
        national.loc[tech, "fixed", "ssp126"], rsuffix="_fixed", how="inner").copy()
    paired["x"] = paired.generation - paired.generation_fixed
    paired["y"] = paired.loss - paired.loss_fixed
    paired["shown"] = paired.capacity_mw_fixed >= 1000
    paired.to_csv(DATA / f"{tech}_paired.csv")
    p = paired.loc[paired.shown]
    diff = world.loc[tech, "dispatch", "ssp126", 2050] - world.loc[tech, "fixed", "ssp126", 2050]
    ax.grid(False)
    if wind:
        ax.set(xlim=(-2700, 580), ylim=(-185, 48), xticks=[-2400, -1600, -800, 0, 400],
               yticks=[-150, -100, -50, 0])
        labels = {"BRA": (0, 7), "PAK": (10, 6), "IND": (10, -6), "CHL": (11, 1)}
    else:
        ax.set(xlim=(-390, 214), ylim=(-9.7, 15.5), xticks=[-300, -200, -100, 0, 100, 200],
               yticks=[-5, 0, 5, 10, 15])
        labels = {"ARG": (10, 5), "KAZ": (-11, 0), "AUS": (12, 1), "USA": (12, 1)}
    assert p.x.between(*ax.get_xlim()).all() and p.y.between(*ax.get_ylim()).all()
    ax.axhline(0, color="#82919B", lw=.6)
    ax.axvline(0, color="#82919B", lw=.6)
    colors = np.where(p.y >= 0, "#929FA9", np.where(p.x > 0, TEAL, RUST))
    ax.scatter(p.x, p.y, c=colors, s=13, edgecolor="white", lw=.38, alpha=.89, zorder=3)
    for iso, pos in labels.items():
        ax.annotate(iso, (p.at[iso, "x"], p.at[iso, "y"]), xytext=pos, textcoords="offset points",
                    ha="center", va="center", fontsize=5.7, weight="bold")
    ax.scatter(diff.generation, diff.loss, marker="D", s=23, color=INK,
               edgecolor="white", lw=.56, zorder=4)
    ax.set_xlabel(f"Δ generation ({UNITS[tech]})", labelpad=.7, fontsize=6.1)
    ax.set_ylabel(f"Δ loss ({UNITS[tech]})", labelpad=1.3, fontsize=6.1)
    return p


def transition(world, national, geometry, tech, i):
    wind = tech == "wind"
    fig = canvas()
    curve = world.loc[tech, "dispatch"]
    a = panel(fig, "a", "Global wind net loss" if wind else "Global PV net loss", 32, 119, 0)
    b = panel(fig, "b", "Net loss per MW" if wind else "Net loss per MWp", 185, 119, 0)
    c = panel(fig, "c", "Net loss by country, SSP126, 2050s", 338, 173, 0, geo=True)
    d = panel(fig, "d", "Generation per MW" if wind else "Generation per MWp", 32, 119, 1)
    e = panel(fig, "e", "Share of generation lost", 185, 119, 1)
    f = panel(fig, "f", "Change from fixed 2025 fleet, SSP126, 2050s", 338, 173, 1)
    for ax, name, unit, w, pv in [
        (a, "total_twh", "TWh yr⁻¹", ((0, 1500), [0, 450, 900, 1350]), ((90, 222), [100, 130, 160, 190, 220])),
        (b, "loss", UNITS[tech], ((100, 134), [100, 110, 120, 130]), ((78, 93), [80, 84, 88, 92])),
        (d, "generation", UNITS[tech], ((1160, 1800), [1200, 1400, 1600, 1800]),
         ((1820, 2050), [1850, 1900, 1950, 2000, 2050])),
        (e, "fraction", "% of normal generation", ((6.5, 8.12), [6.5, 7, 7.5, 8]), ((3.65, 4.78), [3.8, 4.1, 4.4, 4.7])),
    ]:
        limits, ticks = w if wind else pv
        trend(ax, curve, name, limits, ticks, unit)
    e.yaxis.set_major_formatter(StrMethodFormatter("{x:.1f}"))
    geo_loss(fig, c, national.loc[tech, "dispatch", "ssp126"], geometry, tech)
    p = paired(f, national, world, tech)
    pathways(fig, 161)
    categories = [("D", INK, "World"), ("o", RUST, "Both lower")]
    if (p.y.lt(0) & p.x.gt(0)).any():
        categories.append(("o", TEAL, "More output, less loss"))
    categories.append(("o", "#929FA9", "Higher loss"))
    key(fig, 415, [Line2D([], [], marker=m, lw=0, ms=3.5, color=color, label=label)
                   for m, color, label in categories], gap=1, length=.85, top=215.2, size=6.1)
    print(tech, len(p), "countries, lower loss and lower/higher output",
          (p.y.lt(0) & p.x.lt(0)).sum(), (p.y.lt(0) & p.x.gt(0)).sum())
    save(fig, i, [("abde", 0, 310), ("cf", 310, W)])


def save(fig, number, groups):
    name = f"fig{number:02d}" if groups else f"fig{number}"
    qa = DATA / "qa"
    qa.mkdir(exist_ok=True)
    n = 4 if number == 1 else 3
    grid = np.array(list("abcdefgh"[:n*2])).reshape(2, n)
    # Quantitative time series have equal widths. Other charts need their own aspect ratios.
    require_matplotlib_panel_alignment(
        fig, json_out=qa / f"{name}.alignment.json", require_panel_labels=True, strict=True,
        row_groups=grid.tolist(), column_groups=grid.T.tolist(),
        exemptions=[{"panels": grid[:, 2:].ravel().tolist(), "checks": ["panel-width"],
                     "reason": "Wide national comparisons and map geometry require distinct horizontal space."}])
    if path := os.environ.get("FIGURE_QA_DIR"):
        fig.savefig(Path(path) / f"{name}.pdf", dpi=600)
        fig.savefig(Path(path) / f"{name}.svg", dpi=600)
    folder = OUT if groups else OUT / "panels"
    export_panel_png(fig, folder / f"{name}.png", bounds=(0, 0, 1, 1), close=False)
    for letters, x0, x1 in groups:
        export_panel_png(fig, OUT / "panels" / f"{name}_{letters}.png",
                         bounds=(x0/W, 0, x1/W, 1), close=False)
    plt.close(fig)


def main():
    configure()
    mpl.rcParams.update({"font.family": ["Arial", "DejaVu Sans"], "font.size": 6.6,
                         "axes.linewidth": .59, "axes.labelcolor": INK, "axes.edgecolor": AXIS,
                         "axes.labelsize": 6.6, "text.color": INK, "xtick.color": INK,
                         "ytick.color": INK, "xtick.labelsize": 6.3, "ytick.labelsize": 6.3,
                         "pdf.fonttype": 42, "svg.fonttype": "none"})
    DATA.mkdir(exist_ok=True, parents=True)
    world = global_data()
    national = country_data(world)
    fixed_figure(world, national)
    geometry = countries()
    assert all(g.is_valid for _, _, g in geometry)
    for i, tech in enumerate(TECHS, 2):
        transition(world, national, geometry, tech, i)


if __name__ == "__main__":
    main()

