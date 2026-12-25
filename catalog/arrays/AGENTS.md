# Agent guide: GM-SEUS: solar arrays

Data: `https://data.source.coop/portolan-mirrors/gm-seus-solar/arrays/arrays.parquet`. MultiPolygon, Polygon in OGC:CRS84. `arrayID` is the key (the build checks that it is unique). The [catalog guide](../AGENTS.md) has the shared recipes and the traps that apply to both layers.

## Recipe

Capacity installed per year, reported or estimated (`capMWDC`), for the arrays with high geometry confidence:

```sql
SELECT instYr, count(*) AS arrays, round(sum(capMWDC)) AS mw_dc
FROM read_parquet('https://data.source.coop/portolan-mirrors/gm-seus-solar/arrays/arrays.parquet')
WHERE sourceConf = 'high'
GROUP BY instYr
ORDER BY instYr DESC
LIMIT 10;
```

## Traps

- `capMWDC`, `capMWAC`, `instYr`, `tilt` mix reported and estimated values; the `...Est` columns hold the estimate alone. Compare the two to tell them apart.
- `storage` is `Yes` for 4,701 arrays, but `storMW`, `storMWh` and `storInstYr` are -9999 in every row (measured). `storTech` is `Unknown` in 18,339 rows; the others spell the technologies several ways (`LIB`, `Lithium-Ion`, `Lithium-ion`, `Battery`, `LFP`, `Molten Salt`, `Lithium iron phosphate`, `NIB`, `Zinc`).
<!-- claim-check: SELECT 1 FROM read_parquet('https://data.source.coop/portolan-mirrors/gm-seus-solar/arrays/arrays.parquet') WHERE storMW <> -9999 OR storMWh <> -9999 OR storInstYr <> -9999 LIMIT 1 -->
- `totArea` is in m², measured in the published equal-area CRS (EPSG:6350). To measure the geometry yourself, use `ST_Area_Spheroid(geometry)` with `SET geometry_always_xy = true`; the totals agree to well under 0.01%.
- 11 geometries are not valid (OGC); `ST_MakeValid` them before overlays.
- `STATEFP` and `COUNTYFP` are text with leading zeros (`06` is California).
- `avgAzimuth` runs from 90.22 to 540, like the panel-rows' `rowAzimuth`: use `avgAzimuth % 360` for a compass bearing.
- `latitude`/`longitude` are the NAD83 centroid; they sit within 0.00004 degrees of the geometry's centroid (measured).

## What is filled in

Rows with no value, counted at build time: null, or the -9999 code. Columns not listed are filled in every row.

| Column | Null | -9999 | Share missing |
|---|---|---|---|
| `avgAzimuth` | 0 | 6,007 | 32% |
| `avgLength` | 0 | 6,007 | 32% |
| `avgSpace` | 0 | 6,007 | 32% |
| `avgWidth` | 0 | 6,007 | 32% |
| `capMWACest` | 0 | 193 | 1% |
| `capMWDCest` | 0 | 193 | 1% |
| `effInit` | 0 | 9 | 0% |
| `instYrEst` | 0 | 243 | 1% |
| `name` | 12,037 | 0 | 65% |
| `storInstYr` | 0 | 18,502 | 100% |
| `storMW` | 0 | 18,502 | 100% |
| `storMWh` | 0 | 18,502 | 100% |
| `tilt` | 0 | 6,188 | 33% |
| `tiltEst` | 0 | 8,448 | 46% |
