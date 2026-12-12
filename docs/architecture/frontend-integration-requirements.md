# UX-02 frontend integration requirements

The frontend uses the committed API v1 contract and the existing synthetic deployment. The items below describe integration dependencies for experiences that API v1 cannot currently supply. Backend design and API approval remain with the integration owner.

| Experience | Behavior available in UX-02 | Dependency for expanded support |
| --- | --- | --- |
| Overview and run history | Shows counts for catalog records returned by discovery and the published offline fixture summary. The example link is scoped to the admitted demonstration deployment. | Authorized run discovery with ordering, pagination, and a documented definition of recent activity. |
| Research Studio | Loads approved presets, previews the exact review request, and shows the server's review and execution capability separately. Sensitivity inputs stay on the page. | Approved sensitivity request and results semantics, versioned parameters, and an execution capability that the backend can advertise and enforce. |
| Run comparison | Looks up a second explicitly entered run on the current endpoint. Displays provenance, status, method, and available counts for each individual run. | An approved comparison contract for paired scientific analysis, including dataset comparability, metric definitions, and handling of partial result pages. |
| Historical fire activity | A UTC planning calendar renders days as unavailable. Region and sensor drafts do not issue requests. | Qualified historical datasets and approved aggregation and coverage interfaces by UTC window, region, sensor, and dataset revision. Responses must distinguish unavailable, outside coverage, valid non-detection, and observed activity. |
| Historical FRP | Explains why historical summaries are unavailable. Explorer preserves each observation's native FRP and distinguishes valid zero from missing. | Qualified instrument-specific measurements and published time aggregation, comparability, and uncertainty rules. |
| Geometry and geographic context | Displays admitted geometry with provenance and edge warnings over an offline coordinate grid. Region presets fill rectangular request bounds. | Qualified footprint and coverage products. Geographic basemap sources, attribution, and delivery would need separate approval. |
| Evidence and exports | Shows available run manifests, evidence records, and export metadata. | Authorized download and generation behavior before the UI can offer exports beyond metadata. Scientific validation claims also require separately accepted evidence. |

The frontend has no live-data acquisition path and applies no numerical harmonization. An HTTP connection indicates transport reachability. Dataset and result origin come from API metadata. Unsupported features stay explicit, and endpoint-scoped run selections remain inactive when their originating scope cannot be verified.
