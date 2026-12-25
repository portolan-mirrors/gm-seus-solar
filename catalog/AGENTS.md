# Agent guide: GM-SEUS, ground-mounted solar energy in the United States

Every claim here is quoted from a source or measured from the data with the query beside it. The
sources are the GM-SEUS [Zenodo record](https://zenodo.org/records/21445384) (v2.1), its
`README.txt`, and the article
[Stid et al. (2025)](https://doi.org/10.1038/s41597-025-05862-4) in Scientific Data.

Root: `https://data.source.coop/portolan-mirrors/gm-seus-solar/catalog.json`.

## Which collection

| You want | Read |
|---|---|
| Solar arrays: outlines, capacity, installation year, mount and module technology, state and county | [arrays](arrays/AGENTS.md) |
| Individual panel-rows: outline, size, azimuth, spacing, mount | [panels](panels/AGENTS.md) |

Each collection is one GeoParquet file (the `data` asset, OGC:CRS84, with a `bbox` covering
column) and one PMTiles file. The two layers share `arrayID`: a panel-row's `arrayID` names the
array it belongs to.

## Array area by state

The question the mirror was built for. `totArea` is the README's "total land footprint of
panel-rows and the space between them", in m²:

```sql
INSTALL httpfs; LOAD httpfs;
SELECT STATEFP, count(*) AS arrays,
       round(sum(totArea) / 1e6, 1) AS area_km2,
       round(sum(capMWDC)) AS capacity_mw_dc
FROM read_parquet('https://data.source.coop/portolan-mirrors/gm-seus-solar/arrays/arrays.parquet')
GROUP BY STATEFP
ORDER BY area_km2 DESC;
```

`STATEFP` is the Census state code as text (`48` is Texas, `06` California); the root
[README](README.md#array-area-by-state) has the measured top ten with postal codes. To measure
the outlines instead of trusting `totArea`, use `ST_Area_Spheroid(geometry)` (with
`SET geometry_always_xy = true`); the query compares its national total
with the `totArea` total:

```sql
INSTALL spatial; LOAD spatial; SET geometry_always_xy = true;
SELECT round(sum(totArea) / 1e6, 2) AS totarea_km2,
       round(sum(ST_Area_Spheroid(geometry)) / 1e6, 2) AS spheroid_km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/gm-seus-solar/arrays/arrays.parquet');
```

## Panel-rows in a bounding box

The larger layer: filter on `bbox` first so DuckDB reads only the row groups it needs. Here a
box around the Topaz Solar Farm area, San Luis Obispo County, California (longitude -120.2 to
-119.9, latitude 35.3 to 35.45):

```sql
SELECT rowMount, count(*) AS panel_rows, round(sum(rowArea)) AS row_area_m2
FROM read_parquet('https://data.source.coop/portolan-mirrors/gm-seus-solar/panels/panels.parquet')
WHERE bbox.xmin <= -119.9 AND bbox.xmax >= -120.2
  AND bbox.ymin <= 35.45 AND bbox.ymax >= 35.3
GROUP BY rowMount
ORDER BY panel_rows DESC;
```

## Joining panel-rows to arrays

`numRow` on an array counts its panel-rows, but the counts do not always agree with the
panel-rows layer: the v2.1 archive pairs the v2.1 arrays with the v2.0 panel-rows. Count the
mismatches before you rely on the join:

```sql
SELECT count(*) AS arrays_where_numRow_differs
FROM (SELECT a.arrayID, a.numRow, count(p.panelID) AS n
      FROM read_parquet('https://data.source.coop/portolan-mirrors/gm-seus-solar/arrays/arrays.parquet') a
      LEFT JOIN read_parquet('https://data.source.coop/portolan-mirrors/gm-seus-solar/panels/panels.parquet') p
        ON p.arrayID = a.arrayID
      GROUP BY a.arrayID, a.numRow
      HAVING a.numRow <> n);
```

## Traps that apply to both layers

- **-9999 is the missing code** in numeric columns (each column's description gives its count).
  Filter `col <> -9999` (or `col >= 0`) before averaging. The README does not name the code.
- **Reported and estimated values are mixed.** `instYr`, `capMWDC`, `capMWAC` and `tilt` are
  reported values "with gaps filled in by" the matching `...Est` column (README).
- **Azimuths run past 360.** `rowAzimuth` and `avgAzimuth` run past 360 (each agent
  guide has the measured range); take `% 360`.
- **Coordinates.** The GeoPackages are in EPSG:6350 (NAD83(2011) / Conus Albers); this mirror
  reprojected the geometry to OGC:CRS84. The arrays' `latitude` and `longitude` columns are the
  README's "NAD83" centroid.
- **Versions.** `version` says which GM-SEUS version derived the geometry and attributes
  (`v2_0` or `v2_1`); a new version may re-derive an array. Do not compare two GM-SEUS versions
  on anything but `arrayID`, which the v2.1 README says is "persistent" from v2.0.
- **Licence of the boundaries.** The data is CC BY 4.0, but boundaries come from other datasets
  (`Source`), some under other terms (see the root README).
