# GM-SEUS (ground-mounted solar energy in the US): Portolan mirror

A [Portolan](https://www.portolan-sdi.org/) catalog of
[GM-SEUS](https://doi.org/10.5281/zenodo.14827818), the harmonized dataset of ground-mounted
solar energy in the United States by Stid et al. (Michigan State University). It maps
commercial- and utility-scale solar arrays and their individual panel-rows, with array metadata
(capacity, installation year, mount and module technology). The final arrays and panel-rows
GeoPackages become two collections, as GeoParquet with PMTiles, STAC metadata, styles,
thumbnails and agent guides.

- Catalog: <https://data.source.coop/portolan-mirrors/gm-seus-solar/catalog.json>
- Hosting page: <https://source.coop/portolan-mirrors/gm-seus-solar>
- Data browser: <https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/gm-seus-solar/catalog.json>
- Request: [portolan-data#206](https://github.com/portolan-sdi/portolan-data/issues/206)
- Contact: nissim@radiant.earth

The catalog's [README](catalog/README.md) lists the collections, the array area by state, and
the known gaps.

## What the conversion does

- Source: `GMSEUS.zip` of the newest GM-SEUS version on Zenodo, pinned in
  [`tools/upstream.json`](tools/upstream.json). The archive is about 3.7 GB, but only two of its
  members are needed (about 0.6 GB compressed): [`tools/remote_zip.py`](tools/remote_zip.py)
  reads the ZIP's central directory and streams just those GeoPackages with HTTP Range
  requests, one at a time and at most one a second, and checks each member's size and CRC-32.
  It sends a generic User-Agent and backs off on 429 and 403.
- GeoParquet (one per layer): every attribute copied unchanged with its name and type,
  including the -9999 missing code. The geometry is reprojected from the published EPSG:6350
  (NAD83(2011) / Conus Albers) to OGC:CRS84. Each file adds a `bbox` covering column and stores
  rows in Hilbert order. The GeoPackage row id `fid` is dropped: `arrayID` and `panelID` are the
  keys, and the build checks that they are unique.
- PMTiles: a column subset per layer, zoom 0 to 14. Every array is in every zoom, with a second
  layer of array centroids for the national view. The 3.4 million panel-rows are thinned at low
  zooms only.
- Styles: mount technology (the default), installation year and DC capacity for the arrays;
  mount technology and outline source for the panel-rows. The build counts the rows in every
  class of every style, and stops if a class is empty or a category value has no colour.
- Left out: the intermediate layers in the archive (NAIP-only arrays and panel-rows, panel-rows
  without quality control, rooftop arrays), the random-forest training tables, and
  `LabeledImages.zip` (image chips for deep learning, not map layers).

## License

GM-SEUS is licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), the licence
field of its Zenodo record. The converted files, styles, the data layer of the thumbnails and
this catalog's metadata and documentation are shared under CC BY 4.0 too. GM-SEUS compiles
array boundaries from other datasets; the authors' `sourceDataLicenses.xlsx` lists their
licences (among them OpenStreetMap's ODbL and TZ-SAM's CC BY-NC 4.0) and marks each as
compliant. The thumbnails draw the data over the Esri World Light Gray Base basemap (Esri,
HERE, Garmin, (c) OpenStreetMap contributors, and the GIS user community). That basemap is
Esri's, under Esri's terms, and CC BY 4.0 does not cover it.

Cite the dataset (Zenodo, DOI of the version mirrored) and the article: Stid et al. (2025), *A
harmonized dataset of ground-mounted solar energy in the US with enhanced metadata*, Scientific
Data 12, 1586, <https://doi.org/10.1038/s41597-025-05862-4>. The catalog README has the exact
text.

The code in `tools/` and `tests/` is under the Apache License 2.0 in [LICENSE](LICENSE).

## How this mirror stays current

The GM-SEUS team publishes each release as a new version of one Zenodo concept record (v1.0 in
2025, v2.0 in April 2026, v2.1 in July 2026), and a published version's files never change. The
[Sync workflow](.github/workflows/sync.yml) runs every Monday with no person or agent involved:

1. **Probe** (one Zenodo API request): the newest version of the concept record, with its files
   (name, size, MD5) and licence, compared with [`tools/upstream.json`](tools/upstream.json).
   Almost every week the run stops here.
2. **A new version**: one more Range request reads the new `GMSEUS.zip`'s directory and finds
   the arrays and panel-rows GeoPackages by name pattern. The runner streams just those two,
   checks their CRC-32, and rebuilds both layers. The guards stop the run on a new or missing
   column, a column with no researched description, a new geometry type, a new state code, or a
   category value with no colour.
3. If both layers' rows hash the same as before, nothing is republished; only the record of the
   check changes. Otherwise, before any upload, each outgoing GeoParquet and PMTiles is
   downloaded, checked against its `file:checksum`, and copied create-only to
   `<collection>/versions/<sync time>/` ([`tools/archive.py`](tools/archive.py)). Then the new data
   and the metadata are uploaded with the portolan-mirrors org OIDC role. A separate job commits
   the new metadata.
4. **A changed licence, a record without `GMSEUS.zip`, or a ZIP without exactly one arrays and
   one panel-rows GeoPackage**: the run fails and opens an issue for a person to review.

The schedule re-enables itself through the API, so GitHub's 60-day inactivity rule does not
switch it off. Each week a [Docs check](.github/workflows/docs-check.yml) runs every documented
query and claim check against the bucket. It also runs rashid on the published catalog, checks
that the bucket matches `main`, and opens an issue when any of these fail.

## Working on it

See [AGENTS.md](AGENTS.md) for the generators, the rebuild commands and the publish path, and
[docs/conformance.md](docs/conformance.md) for the validator gate.
