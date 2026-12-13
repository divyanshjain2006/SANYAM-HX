# QGIS verification for ALG-01

The [offline runner](../analytical/run_alg01.py) writes a complete observation
CSV, CRS84 point GeoJSON, reference candidate CSV, dispositions and the
configuration-specific candidate inventory. Verify their SHA-256 values
against the experiment report before comparing. Positionless observations
remain in the CSV and disposition inventory. Import points as longitude x,
latitude y in CRS84, interpreted in x/y order in QGIS EPSG:4326. Join
endpoints by the two observation IDs. The reference candidate CSV contains
the attempt, config and edge identifiers and both metric units.

Run `verify_alg01.py` with an existing PyQGIS interpreter and
`QT_QPA_PLATFORM=offscreen PROJ_NETWORK=OFF`. Pass the runner's output
directory followed by a new QGIS result directory. Use `--qgis-prefix`
and `PROJ_DATA` if needed to resolve local installations. The companion
script measures a 6,371,000 m sphere with QGIS's custom equal-axis
ellipsoid, an independent WGS 84 ellipsoid, and planar separation in
EPSG:6933 for the small equatorial synthetic fixture. It compares all
16 endpoint sets and UTC differences independently from the indexed
engine. It performs the temporal join inclusively using whole-second
synthetic data represented as integer epoch milliseconds. Real evaluations
must retain the declared time precision and confirm the same eligibility,
product and QC policy before recomputing. Preserve reference UTC labels
alongside all comparison metrics.

Load the reference comparison CSV as an attribute table. Join it twice to
the point layer by endpoint UUID-like scientific IDs and draw connections
with date-line splitting where applicable. Style engine-only, QGIS-only
and shared pairs separately, and inspect thresholds and signed residuals
by latitude and bearing. Ellipsoidal and EPSG:6933 planar comparisons
answer different geometric questions. EPSG:6933's area-preserving property
does not imply metre distance preservation. To evaluate a local
distance projection, declare its distortion budget, actual pipeline
and validity area. Do not force agreement between distance conventions.

For ALG-02, load qualified polygon and QA layers with each geometry
version and its source CRS. Validate topology, split date-line geometry
consistently and use a documented suitable equal-area analysis CRS per
domain. Intersect polygons and independently compare area, all overlap
fractions, touch versus positive intersection and polygon separation. Test
touches, containment, seam crossings and elongated intersections beyond the
centroid preset. Save discarded cases and geometry differences. For
ALG-03, construct cells from the declared CRS, origin and resolution,
intersect source geometry, and reconcile allocated plus residual support
with original areas and quantities. Save the project, tool versions,
parameters, residuals and CSV or GeoPackage checksums. The current
centroid fixture has no qualified footprints or FRP aggregation inputs.
