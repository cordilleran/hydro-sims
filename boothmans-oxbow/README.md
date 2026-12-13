[All models in hydro-sims](../README.md)

# How Boothman's Oxbow fills

A small flood model of [Boothman's Oxbow Provincial Park](https://bcparks.ca/boothmans-oxbow-park), on the Kettle River just east of Grand Forks, British Columbia. The river rises beside a gauge that marks recent years and the largest floods since 1997, so a level on a map becomes a year people remember.

![The oxbow filling as the river rises](outputs/oxbow_filling.gif)

[Video (MP4)](outputs/oxbow_filling.mp4) · [2018 still](outputs/still_2018.png) · [half percent flood still](outputs/still_half_percent.png)

> **This is an illustration, not a flood map.** It has no engineering review and has not been checked against water levels observed at the site. Do not use it for design, regulation, property decisions or emergency response. For those, use the [floodplain maps and reports of the Regional District of Kootenay Boundary](https://rdkb.com/Plan-Build/Planning/Floodplain-Bylaw-1844/Background-Information) (RDKB).

## What it shows

The oxbow is a meander the river left behind (dashed yellow). Its floor lies below its outlet, so the river stays out until it tops the outlet sill, at about 503.1 m. Then the old channel floods.

**The oxbow is rarely dry.** The lowest ground usually holds standing water. The lidar recorded it on 4 July 2025 as two flat patches at about 501.9 m, roughly 2 m above the river beside them. They are drawn in teal. The lidar shows about 0.7 ha; reeds hide the rest, and the depth is not known. The level changes a lot from year to year: the province's July 2018 lidar, flown about two months after that year's flood, shows one continuous pond of about 4 ha, roughly 0.7 m higher.

- The river reaches the sill at about 690 m³/s, the combined flow of the Granby River and the Kettle River near Ferry.
- In the simulated record, daily flows passed the sill in 13 of the 60 years from 1967 to 2026, for 48 days in all. Thirteen of those days were in 2018.
- **That count is sensitive to level.** With the sill 0.3 m lower it is 27 years; with the sill 0.3 m higher, 7 years.
- On the highest day of 2018, about 15 ha inside the outline is wet, holding about 210,000 m³. At the instantaneous peak shown in the animation, it is 16 ha and 240,000 m³.
- The top level is the **half percent chance annual flood**: 0.5% AEP (1:200-year). AEP is annual exceedance probability, the chance of a flood at least that large in any one year. Over 30 years, the chance of at least one is about 14%. For the 5% AEP (1:20-year) flood it is about 79%. These are NHC's design floods, which allow for climate change.

![The simulated gauge, 1967 to 2026](outputs/simulated_gauge.png)

**There is no gauge at the oxbow.** The levels are simulated. The flows are measured upstream, at Grand Forks and near Ferry, Washington. The record starts in 1967, when daily flows are available at both. A longer record exists downstream, on the Kettle River near Laurier, from 1929. It is not used here: the river corridor has changed since then, so going further back on today's ground would add even more uncertainty.

## How often the river reaches each spot

![Number of years in which the river reached each spot](outputs/how_often.png)

This map counts the years, from 1967 to 2026, in which the simulated river reached each spot on at least one day. I hope it is useful for people who look after the park or plant in it. It uses daily mean flows, so short peaks are missed. It does not show depth, timing, or how long the water stays, which also matter to cottonwood and willow, so it is not a map of where to plant.

The grid behind it is [`outputs/years_reached.tif`](outputs/years_reached.tif): the number of years in each 1 m cell, from 0 (never) to 60 (the river channel), in EPSG:2955.

The river is only part of the oxbow's water:

- **Pumping.** The park's [2009 management direction statement](https://nrs.objectstore.gov.bc.ca/kuwyyf/boothmans_oxbow_pk_mds_20090928_690efa2fe8.pdf) says that oxbow levels depended historically on seasonal flooding, were declining as the Kettle River realigned, and were topped up by a Ducks Unlimited Canada pump: as described in the park plan, in most years, but this may depend on the capacity and condition of the equipment. It has not run in some recent years.
- **A water licence.** The provincial register lists a conservation storage licence on the Kettle River beside the outlet (C053824, priority 1979) for about 37,000 m³ a year. I read it in the [Water Rights Licences layer](https://catalogue.data.gov.bc.ca/dataset?q=water+rights+licences) on 12 December 2026; it is not in this repository. For scale, the model holds about 58,000 m³ in the oxbow when the river just tops the sill.
- **Groundwater, rain and snowmelt** are not in the model. The floor can be wet when the map says the river did not reach it.

## How it works

1. **Terrain.** Provincial lidar flown on 4 July 2025, on a 1 m grid. Water gaps are filled from their edges.
2. **HAND.** Each land cell is followed downhill to the first river cell it reaches. Its *height above nearest drainage* (HAND) is its height above that cell (Nobre et al. 2011).
3. **River surface.** Three profiles along the river are known: low water, from the lidar; and the 5% AEP (1:20-year) and 0.5% AEP (1:200-year) floods, read from sheet 4 of the floodplain maps that Northwest Hydraulic Consultants (NHC) made for the RDKB in 2023. Levels between them are interpolated.
4. **Flooding.** A cell is wet if the river surface at its river cell is above the ground, and wet cells join it to the river.
5. **Rating.** Flow comes from level through Manning's equation, summed over the wet cells of the 1.1 km reach between the two published levels either side of the outlet. The oxbow is left out, because its water is nearly still. Roughness is from NHC's report: 0.028 in the channel and 0.06 on the floodplain. A hidden channel depth of 0.52 m, uniform along the reach, makes the low-water surface carry that day's flow of 34 m³/s. The curve is then scaled to pass through NHC's two points.
6. **Simulated gauge.** Daily flows since 1967 go through the rating to give a daily level, and from that the days the oxbow was joined to the river.

### How well does it do?

Before scaling, the rating gives 1,435 m³/s at NHC's 0.5% AEP (1:200-year) level, where their flow is 1,368 (5% high). At the 5% AEP (1:20-year) level it gives 1,198 against 981 (22% high). The scaling removes both differences, so the two points are no longer a test of the final curve.

By eye, the outer edge of the model's 0.5% AEP flood follows the edge of flooding on NHC's sheet 4. The model leaves two places dry that their sheet maps as flooded: the high centre of the oxbow loop, and part of the field south of the river beside Manly Meadows Road.

### Next to investigate

- **The culvert at the outlet.** The oxbow's outlet has a culvert, which the model leaves out. If it lets river water in below the sill, the oxbow would join the river at lower flows, and in more years than the 13 counted here. Its level, size and condition are not known yet.
- **Dated photos of high water** near the site, to compare with the modelled flood.

## Limits

- **No time and no momentum.** Each frame is a still surface. The oxbow fills at once when the sill is passed; really it would take time, and a short peak might not fill it. It also drains at once, where water would in fact pond below the sill. The standing water is drawn at one level, from one day; in reality it rises and falls.
- **The sill is one low spot on a 1 m lidar grid.** A culvert, a ditch or a few centimetres of error would change when the oxbow connects.
- **Two lidar surveys, about 0.17 m apart.** NHC used the province's July 2018 lidar; this model uses the 2025 survey. On open, flat ground in this window the 2018 survey is a median of 0.18 m higher, and on roads 0.16 m, which accounts for the 0.17 m difference at the ground heights printed on NHC's sheet. NHC's flood levels are used as published, with no adjustment. Raising the sill by 0.17 m, to match the 2018 survey, gives 10 years instead of 13.
- **Flows are added, not routed.** The two gauges rarely peak in the same hour, and creeks between them and the site are left out. The published design flows are added the same way.
- **Peaks.** Bars run from the highest daily mean to the instantaneous peak. The instantaneous peak is measured at both gauges for 1997, 2006, 2017, 2018 and 2020. For other years it is the daily mean times 1.08, the average ratio for those five.
- **Design floods include climate change,** as in the NHC report (flows raised by 4% at 5% AEP and 15% at 0.5% AEP on the Kettle, and by 5% and 17% on the Granby). The top dashed line adds their 0.6 m of freeboard to the 0.5% AEP (1:200-year) level.
- **Today's ground for every year.** The 2025 terrain is used for floods back to 1967, though the river has moved since.
- **Trees** are lidar surface heights over 3 m. A few buildings are included.
- **Recent flows are provisional.** Granby flows from January to 5 May 2025 are missing.

## Reproduce it

Needs Python 3.12 or later and [ffmpeg](https://ffmpeg.org/). The data are in the repository.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
./run_all.sh            # model, tables, maps, animation: about two minutes
./run_all.sh --fetch    # the same, after downloading the map data and flows again
python -m pytest        # checks on a made-up valley and on this site
```

| Path | Content |
|---|---|
| `site.toml` | Settings for this place: window, centreline, oxbow outline, published levels and flows |
| `hand.py` | The HAND model: gap filling, river cells, flow paths, flooding |
| `model.py`, `rating.py` | The site's water surface and outlet sill; the synthetic rating |
| `scripts/` | 1 map data, 2 flows, 3 model run, 4 maps, charts and animation |
| `data/` | Terrain, canopy height, map layers, daily flows, instantaneous peaks |
| `outputs/` | Animation, maps, rating, event levels, simulated gauge, years reached, wetland curve |

**For another site,** change `site.toml`, the gauges in `scripts/2_get_flows.py`, `data/peaks_instantaneous.csv`, and the titles and labels in `scripts/4_animate.py`. You need 1 m lidar, a river centreline, at least two published levels for each flood with their flows, and the flow on the day of the lidar.

**More public data for this park** in the [BC Data Catalogue](https://catalogue.data.gov.bc.ca/): invasive plant sites, species and ecosystems at risk, fish observations and water licences. They are not drawn here.

## Sources

- **Terrain and canopy:** LidarBC, Province of British Columbia: the 2025 survey. The 2018 survey is used only for the comparisons in this README.
- **Map layers:** park boundary (Tantalis) and roads and trail (Digital Road Atlas), from the BC Data Catalogue.
- **Flows:** Water Survey of Canada 08NN002, Granby River at Grand Forks; US Geological Survey 12401500, Kettle River near Ferry.
- **Flood levels, design flows, roughness and peak flows:** Northwest Hydraulic Consultants Ltd. (2023). *Regional District of Kootenay Boundary – Floodplain Mapping for Boundary Region: Kettle River – Carson Townsite to Cascade Falls.* Final Report, Rev. 2, 13 March 2023.
- **Park:** BC Parks (2009). *Management Direction Statement for Boothman's Oxbow Provincial Park.*
- **HAND:** Nobre, A. D., et al. (2011). Height Above the Nearest Drainage – a hydrologically relevant new terrain model. *Journal of Hydrology* 404, 13–29. [doi:10.1016/j.jhydrol.2011.03.051](https://doi.org/10.1016/j.jhydrol.2011.03.051)
- **Synthetic rating:** Zheng, X., et al. (2018). River channel geometry and rating curve estimation using Height Above the Nearest Drainage. *JAWRA* 54, 785–806. [doi:10.1111/1752-1688.12661](https://doi.org/10.1111/1752-1688.12661)
- **Flow paths:** [pyflwdir](https://github.com/Deltares/pyflwdir) (Deltares).

NHC, the RDKB, BC Parks and Ducks Unlimited Canada had no part in this model.

## Methods and licence

I set the concept and direction and Claude Code (Anthropic, Claude Opus 5.5) built the model, code and text.

Code: MIT ([`LICENSE`](../LICENSE)). Figures and derived tables: CC BY 4.0. Source data keep their own terms: [`LICENSE-DATA.md`](LICENSE-DATA.md).
