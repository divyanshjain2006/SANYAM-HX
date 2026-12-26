# ALG-03-A controlled synthetic geographic association

The offline entry points are `evaluate` and `verify` in `scientific_core.matching.geographic`. They apply the independently approved synthetic profile `alg03-prep-f1-meridian-parallel-v1`. Every endpoint has a unique local identifier, a MODIS or VIIRS polarity, a signed representative time in integer microseconds and either a declared geographic box or unavailable support. Inputs are typed and may come from an independently checked local fixture. The production application and public exchange schema have no entry point for this profile. [Advance contribution issue](https://github.com/divyanshjain2006/SANYAM-HX/issues/36)

## Geometry and numerical policy

Each support is one closed, explicitly eastward WGS 84 longitude arc of at most one turn times an increasing latitude interval. Use longitude-first integer nanodegrees and the registered equator, Rajasthan, antimeridian, north polar or south polar domain. A north or south pole is one point regardless of longitude. The boundary model follows meridians and parallels. Geometry with holes, multiple pieces or arbitrary connecting curves requires a different reviewed profile.

The periodic interval cut uses three adjacent longitude lifts. The disjoint positive-width strips account for all area exactly once. Meridian, parallel, corner and pole contact have zero area. A declared pair of synthetic translation radii supplies an inner extent by shrinking and an outer extent by expanding. If an outer bound cannot be qualified on this domain, its pair remains unresolved. An unavailable search index triggers deterministic fallback through the same geometry proof.

On WGS 84 the ellipsoid area factor excluding `a² cosφ` lies between `99/100` and `100/99`. In each hemisphere the colatitude sine is bounded by its chord from 0 to π/2 and by its radian argument. Integrating these bounds with rational π bounds yields an exact rational interval in square metres for inner and outer intersection. A positive lower bound certifies overlap when the requested width is met. An upper bound of zero certifies no positive area. Otherwise the method abstains. The profile uses zero refinement steps. QGIS projection and sampled chords are independent offline corroboration. No projected area or floating tolerance participates in the certificate.

## Offline use

```python
from scientific_core.matching.geographic import Budget, Observation, evaluate, verify

observations = [
    Observation("m", "MODIS", 0, (0, 0, 1000, 1000)),
    Observation("v", "VIIRS", 0, (500, 0, 1500, 1000)),
]
candidate_bytes, execution = evaluate(observations, "equator", Budget())
verified_bytes, replay = verify(observations, "equator", candidate_bytes, Budget())
assert verified_bytes == candidate_bytes
assert execution["recipe"] == replay["recipe"]
```

Use independently retained trusted input and the same chart and requested `area_width` at publication. An optional width is a positive integer in m². The JSON artifact accounts for every pair across the two sensor sets, whether time-gated, pruned by disjoint certified outer bounds, evaluated directly or routed to fallback. Completed unresolved outcomes retain that status. Insufficient work, arithmetic width, full pair capacity or evidence budget raises `Incomplete` with a structured diagnostic and returns no completed artifact. The work model records deterministic reservations and does not measure actual CPU time or process memory.

A scientific recipe hashes the complete frozen profile, implementation source, normalized ordered supports, times, uncertainty, chart and requested area width. Each execution identity also binds its phase and effective finite limits. Equivalent input order or longitude relabelling preserves scientific bytes. Different sufficient limits can preserve the same scientific recipe with different execution identities.

ALG-01's point comparator and ALG-02's exact synthetic planar method continue under their own reviewed models. Native footprint reconstruction, pixel timing, uncertainty, arbitrary geographic overlays and deployment remain separate qualification gates.
