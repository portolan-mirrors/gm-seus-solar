# GM-SEUS: ground-mounted solar energy in the United States (arrays and panel-rows)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/gm-seus-solar/catalog.json) · [Source repository](https://github.com/portolan-mirrors/gm-seus-solar) · [Report a problem](https://github.com/portolan-mirrors/gm-seus-solar/issues) · [Hosting repository](https://source.coop/portolan-mirrors/gm-seus-solar)

Mirror of [GM-SEUS v2.1](https://zenodo.org/records/21445384), the Ground-Mounted Solar Energy in the United States dataset by Stid et al. (Michigan State University): 18,502 commercial- and utility-scale solar arrays and 3,429,157 panel-rows, with array metadata (capacity, installation year, mount and module technology). Two collections, as GeoParquet with PMTiles. CC BY 4.0. Start with the [agent guide](AGENTS.md).

## Collections

| Collection | GeoPackage in `GMSEUS.zip` | Records | Docs |
|---|---|---|---|
| [Solar arrays](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/gm-seus-solar/arrays/collection.json) | `GMSEUS_Arrays_Final_2025_v2_1.gpkg` | 18,502 | [README](arrays/README.md) · [agent guide](arrays/AGENTS.md) |
| [Solar panel-rows](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/gm-seus-solar/panels/collection.json) | `GMSEUS_Panels_Final_2025_v2_0.gpkg` | 3,429,157 | [README](panels/README.md) · [agent guide](panels/AGENTS.md) |

The archive also holds the NAIP-only arrays and panel-rows, the panel-rows without quality
control, the rooftop arrays and two random-forest tables, and the record has a separate
`LabeledImages.zip` of image chips for deep learning. This mirror carries the two layers the
README calls the "Final array dataset" and the "Final panel-row dataset". It leaves out the
rest: the v2.1 README calls the rooftop layer "intended as an exclusionary resource", and
says that as of v2.0 the training tables and labeled images "have not been updated beyond
v1.0".

## Array area by state

The total array footprint (`totArea`, m²: "total land footprint of panel-rows and the space
between them", README) by state, straight from the bucket:

```sql
SELECT STATEFP, count(*) AS arrays,
       round(sum(totArea) / 1e6, 1) AS area_km2,
       round(sum(capMWDC)) AS capacity_mw_dc
FROM read_parquet('https://data.source.coop/portolan-mirrors/gm-seus-solar/arrays/arrays.parquet')
GROUP BY STATEFP
ORDER BY area_km2 DESC
LIMIT 10;
```

Measured at build time (`State` is the Census postal code of `STATEFP`):

| `STATEFP` | State | Arrays | Array area (km²) | DC capacity (MW) |
|---|---|---|---|---|
| 48 | TX | 531 | 875.4 | 51,004 |
| 06 | CA | 5,078 | 622.9 | 36,113 |
| 12 | FL | 382 | 248.6 | 17,260 |
| 04 | AZ | 648 | 166.5 | 10,021 |
| 37 | NC | 967 | 146.2 | 10,218 |
| 13 | GA | 466 | 127.5 | 8,254 |
| 32 | NV | 196 | 124.6 | 6,001 |
| 18 | IN | 338 | 98.2 | 7,592 |
| 51 | VA | 237 | 96.2 | 6,374 |
| 39 | OH | 300 | 92.9 | 5,590 |

In all, 3,686 km² over 49 values of
`STATEFP`.

## Uses and limits

- **What it is for.** The request that started this mirror
  ([portolan-data#206](https://github.com/portolan-sdi/portolan-data/issues/206)): measure the land area of solar, and join arrays to land
  cover and grid data. `totArea`, `capMWDC` and the outlines support that directly.
- **Accuracy, as the authors state it.** The v2.0 README gives the installation-year method,
  "extending range to 2006–2024", an "MAE: 1.84 years" (`instYr` here also holds earlier
  years, from other sources). The v2.1 README: "When restricted to arrays verifiable through
  high-resolution satellite and aerial imagery (hand-delineated spatial data sources and/or
  containing panel-row information ~ low commission error), the dataset contains 15,835
  arrays, representing 179 GW<sub>DC</sub> and 3,032 km<sup>2</sup>". `sourceConf` rates each
  geometry `high`, `medium` or `low`; filter on it when false positives matter.
- **Not for.** Rooftop solar (the README's rooftop layer is not mirrored), or reported
  capacity where `capMWDC` equals the estimate `capMWDCest` (the README: "gaps filled in by
  **capMWDCest**"), or battery storage sizes (see Known gaps).

## Known gaps

- **Battery storage values.** The README lists `storMW`, `storMWh` and `storInstYr`
  "from LBNL USS", but every row holds -9999 in v2.1 (the [arrays agent guide](arrays/AGENTS.md) has the check).
- **Panel-rows and arrays.** The v2.1 archive pairs the `v2_1` arrays file with the `v2_0` panel-rows file. 76,775 panel-rows name one of
  314 `arrayID` values that are not in the arrays layer, and
  1,044 have none.
- **Undocumented or mislabelled panel columns.** The panel-row `Source` holds array-source
  names; the outline source the README describes is in `pnlSource`, which the README does not
  list. `rowAzimuth` runs to 540 degrees.
- **Coverage.** Commercial- and utility-scale ground-mounted solar in the conterminous United
  States; the README calls the rooftop layer "Non-exhaustive" and rooftop systems are not in
  these collections.
- **Estimates fill gaps.** Capacity, installation year, tilt and ground-cover ratio are
  reported where a source gave them and estimated otherwise; the README describes each
  estimate.

## The source

The GM-SEUS team publishes each version on Zenodo under the concept DOI
[10.5281/zenodo.14827818](https://doi.org/10.5281/zenodo.14827818). This mirror converts
[v2.1](https://zenodo.org/records/21445384) (published 2026-07-19). The README of v2.1: "All input
datasets and solar panel-row delineation results are up-to-date through November 7th, 2025."
The processing code is at [github.com/stidjaco/GMSEUS](https://github.com/stidjaco/GMSEUS).

## License and citation

GM-SEUS is licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): the Zenodo record's licence field is
`cc-by-4.0`. This catalog's converted files, styles, the data layer of the thumbnails and the
documentation are shared under CC BY 4.0 too. The thumbnails draw the data over the
Esri World Light Gray Base basemap: Esri, HERE, Garmin, (c) OpenStreetMap contributors, and the GIS user community; that basemap is Esri's, under Esri's terms, and not covered by CC BY 4.0.

GM-SEUS compiles boundaries from other datasets, each under its own licence. The authors'
`sourceDataLicenses.xlsx` (in `Documentation.zip` on the record) lists, among others,
OpenStreetMap under the ODbL and TZ-SAM under CC BY-NC 4.0, and marks each as compliant with
GM-SEUS. The `Source` column names the dataset each array is attributed to (arrays with
`newBound = 1` have an outline GM-SEUS re-derived from panel-rows); check that source's terms
for reuse beyond CC BY 4.0.

Cite the dataset and the article:

> Stid, J., Kendall, A., Rapp, J., James Bingaman, Anctil, A., & Hyndman, D. (2026). GM-SEUS 2025: A harmonized dataset of ground-mounted solar energy in the US with enhanced metadata (Version v2.1) [Dataset]. Zenodo. https://doi.org/10.5281/zenodo.21445384

> Stid, J.T., Kendall, A.D., Anctil, A., Rapp, J., Bingaman, J.C., Hyndman, D.W. A harmonized dataset of ground-mounted solar energy in the US with enhanced metadata. Sci Data 12, 1586 (2025). https://doi.org/10.1038/s41597-025-05862-4

## Contact

The mirror is maintained in [portolan-mirrors/gm-seus-solar](https://github.com/portolan-mirrors/gm-seus-solar) and answers
[portolan-data#206](https://github.com/portolan-sdi/portolan-data/issues/206). Report a problem in its [issue tracker](https://github.com/portolan-mirrors/gm-seus-solar/issues), or write to
nissim@radiant.earth. Questions about the data itself go to the GM-SEUS authors (the Zenodo record and
the [code repository](https://github.com/stidjaco/GMSEUS)).
