# Offline VIIRS Collection 2 reader

`viirs_c2.py` exposes `inspect_viirs_pair`, `iter_viirs_detections` and
`read_viirs_native_cell` for the DATA-05 Suomi NPP VNP14IMG/VNP03IMG
profile. A caller must explicitly select a profile and supply local file
paths, role, size, SHA-256 and processing provenance. The Standard
Processing profile admits the two source-inspected pairs. The synthetic
profile is limited to artificial controls and carries its own provenance.
The reader has no acquisition, application or service entry point.

Pair inspection checks source bytes and headers, the exact geolocation
pointer and acquisition labels, and every sparse record against all dense
fire-mask slots. Sparse results are an immutable snapshot in native
ordinal order. Individual cells recheck the file pins. Raw values,
attributes, index axes, build fields and asset identities accompany
decoded values. For the sealed fire assets, the recorded zero HDF5 creation
fill comes from source qualification. A NetCDF fill attribute and the
product guide's per-field zero sentinels have separate meanings.

Mask class 1 identifies downlink deletion even when reported geolocation
is finite. Algorithm QA bit 22 flags a retained fire detection, and
reserved bits are preserved. Geometry support is at most a matched
I-band centre. Per-pixel UTC, location uncertainty, footprints,
observation opportunity, M13 retrieval ownership and support, and FRP
allocation remain unknown or unavailable.

The candidate scan follows zero-based row divided by 32. The versioned
clock rule applies on 2024-01-01, subtracting the ten leap seconds since
the TAI93 epoch. Coverage comparisons normalize explicit offsets to UTC
and retain the original source labels. Offset-free native fire and range
labels denote UTC. Geolocation coverage labels require an explicit offset.

Scan starts must fall inside the nominal granule. For this reader profile
the final end may extend through 0.564 seconds after the granule label.
The NOAA guide distinguishes the Earth-view sector from the complete
1.779-second revolution. The 405 qualified native scan intervals had a
maximum stored end-minus-start duration of 0.563808084 seconds. The
profile allows one such interval rounded up to the next millisecond.
The nighttime endpoint at 19:36:00.397179 UTC is retained unchanged.
Raw scan clocks and quality accompany the conversion. The envelope
applies to these qualified inputs and their artificial controls.

Stored land/water codes 0 through 7 retain their native categories, and
255 remains explicit NetCDF fill. Other codes remain in the raw value
with an unknown decoded category.
The provisional same-pair angle reconciliation bound is 0.0051 degrees,
with circular difference for azimuth. Reference scan comparisons use a
1 microsecond arithmetic tolerance. These are extraction checks.

The default environment requires no NetCDF dependency. With the proposed
verification wheel set provisioned from the DATA-05-A evidence, run the
artificial controls explicitly.

```sh
python -m pytest -q --require-offline-tests backend/tests/native/test_data05_viirs_reader.py
```

The two sealed native pairs require a separate opt-in evidence command.
Offline Linux qualification passed for the two sealed Suomi NPP
Standard Processing pairs on source tree
`263d884e21d64d0cc87c32fed0dc77d0e08c37d4`. The qualification verified
the pinned runtime, dependency attribution, license notices and
byte-identical accepted reader output. The owner accepted the exact
zlib 1.4 archive for isolated qualification after its detached
signature failed SHA-1 verification. Native execution remains opt-in.
Production adoption, acquisition and dependency redistribution require
separate authorization.

- [NASA VIIRS Collection 2 active-fire product guide, Tables 1–3](https://ladsweb.modaps.eosdis.nasa.gov/archive/Document%20Archive/Science%20Data%20Product%20Documentation/VIIRS_C2_AF-375m_User_Guide_1.2.pdf#page=5)
- [NASA TAI93 definition](https://wiki.earthdata.nasa.gov/download/attachments/202211788/UG_MTDtk.pdf?api=v2&modificationDate=1764700347149&version=1#page=101)
- [IERS Bulletin C 68](https://datacenter.iers.org/data/html/bulletinc-068.html)

- [NOAA VIIRS SDR User Guide, Figure 2 and §2.2](https://www.star.nesdis.noaa.gov/jpss/documents/UserGuides/VIIRS_SDR_Users_Guide.pdf#page=12)
