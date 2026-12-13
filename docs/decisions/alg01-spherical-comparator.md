# ALG-01 numerical implementation decision

**ID** SD-002 implementation addendum · **Status** EXPERIMENTAL, pending
independent mathematical review and owner disposition.

**Question.** How should the accepted configurable spherical comparator
implement geometry, floating-point boundaries and search completeness?

**Approach.** Use the reported UTC time and complementary Haversine
formulation in the [mathematical specification](../../research/mathematical_models/alg01-harmonization.md).
Use inclusive comparisons of the calculated values, with any
index expansion removed by the exact same final time gate. Preserve
6,371,000 m from the accepted synthetic fixture as a provisional reference
radius and require an explicit radius in configuration. Publish with the
new executable method version `alg-01-v1`. Archived illustrative
`draft-1` records retain their method identity.

**Alternatives and trade-offs.** An ellipsoidal geodesic is a different
comparison model, with latitude/direction-dependent residuals against this
sphere. A spatial hash might improve dense-time performance but would need
a complete search bound across poles and the date line. An exhaustive
enumeration is simpler to review and useful as a comparator. The
temporal index eliminates distant-time work without a spatial model change.

**Evidence and validation.** The [verification handoff](../algorithm/alg01-review.md)
lists analytical limits, an independently implemented vector-based oracle,
actual benchmarks, and the separate qualification and evaluation gates.
Last-bit boundary differences and timestamp representativeness are
documented limits. Track D owns run creation and canonical publication.
A new numerical contract version, if needed, requires owner review.
