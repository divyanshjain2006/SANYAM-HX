# Directory responsibilities

## Code and contracts

| Location | Ownership |
| --- | --- |
| `contracts/` | Authoritative shared observation and API definitions and versioned examples. Define cross-layer fields and their meanings here once the contracts tasks approve them. |
| `backend/scientific_core/models/` | Internal scientific domain models and invariants. Map shared contract data at the boundary and keep the core independent of application types and services. |
| `backend/app/schemas/` | Transport and persistence adapters derived from the shared definitions. Implement request and response validation here and keep scientific calculations in the core. |
| `frontend/` | Presentation and interaction using the shared API definitions. Display provenance, uncertainty, and missing-data states. |
| `docs/api/` | Human-readable explanations and examples linked to the authoritative definitions. |

## Validation and evidence

| Location | Ownership |
| --- | --- |
| `validation/` | Independent implementations, protocols, comparison procedures, and verification tolerances. Routine backend regression and performance tests belong in `backend/tests/`. |
| `datasets/manifests/` and `datasets/synthetic/` | Track sanitized asset manifests and small approved synthetic fixtures. Store local reference assets under ignored `datasets/reference/`. |
| `experiments/` | Versioned configurations and protocols that identify inputs, methods, and acceptance criteria. |
| `results/` | Ignored generated runs and intermediate outputs. Use `results/generated/` by default and keep run outputs keyed to provenance records. |
| `evidence/` | Selected, reviewed reports and small verification artifacts. Raw processing logs in `evidence/processing_logs/` stay local. |
| `backend/scientific_core/provenance/` and `backend/scientific_core/evidence/` | Implementation locations for emitting provenance and structured evidence. Agree on a distinct role for each before populating both. |

The scaffold is unchanged. Future methods receive code and dependencies when
their requirements and validation criteria are approved.
