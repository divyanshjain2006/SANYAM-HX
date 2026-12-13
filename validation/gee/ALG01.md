# Google Earth Engine verification for ALG-01

This is a prepared workflow for later authorized execution. No account
authentication, external request or asset upload is required to review the
script and fixtures locally. The vector-angle expression follows Earth
Engine's receiver-as-x convention. Run
`node validation/gee/javascript/verify_alg01_offline.cjs EXPORT_DIR REPORT.json`
to exercise the actual comparator in a local API emulation. The regression
checks six analytical angles and all 16 complete endpoint sets.
[Official Number.atan2 reference](https://developers.google.com/earth-engine/apidocs/ee-number-atan2)

1. Verify the SHA-256 of `positioned-observations.geojson`,
   `observations.csv` and the candidate inventory. Verify the named
   experimental configuration, exact fixture origin and CRS84 order.
   For an authorized import of the GeoJSON, retain numeric
   `longitude`, `latitude` and integer `epoch_ms` properties,
   string scientific IDs and a boolean `source_detection`. Check a sample
   of imported fields and record the asset version and table row count.
2. Use [verify_alg01.js](javascript/verify_alg01.js) with that asset.
   Inspect the join keys and inspect reported UTC Z and source precision
   before comparing integer epoch milliseconds. The fixture has whole
   second data and uses the basic declared scope. The script explicitly
   targets that fixture. A later real-data run needs exact equivalent
   eligibility, including any descriptor, confidence or QC policy, special
   time support and microsecond-safe comparisons if applicable.
3. Export the cross-sensor edge table and compare locally against the
   Python endpoint pairs under each threshold pair. Check all 16 sets,
   signed distance/time residuals, both kinds of set disagreement and
   the input and export hashes. Compare explicit spherical 6,371,000 m
   distances. Earth Engine built-in geometry distances are a separate
   comparator until the radius/metric and error tolerance are established.
   The vector formula uses point properties directly and has no pixel
   scale or map-view projection dependency. Use exhaustive temporal joins
   only within a bounded scope.
4. For any future catalog test, verify the actual platform, instrument,
   collection, release, processing mode, band, QA code, native scale and
   time support against qualified product documentation and sample
   metadata. Record the catalog record and exact asset ID in a manifest.
   A daily composite has different temporal and spatial support than
   a source swath or FIRMS point table. Exact matching needs comparable
   observation units. Current Earth Engine product availability remains
   unverified under this offline task.
5. For a future footprint/area comparison, declare geometry edge mode,
   projection, resampling, mask, affine grid origin, scale, error
   margin and any geodesic setting. Test CRS/seam sensitivity and keep
   intentionally different estimands separate. For raster reductions use
   actual pixel area in the declared projection and validate clipped
   coverage with simple geometry and explicit residual accounting.
