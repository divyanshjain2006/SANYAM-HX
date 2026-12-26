"""Forward-only SQLite migrations, bundled with the application archive."""

MIGRATIONS = (
    (
        """CREATE TABLE datasets (
            id TEXT PRIMARY KEY NOT NULL, origin TEXT NOT NULL CHECK (origin IN ('REAL','SYNTHETIC')),
            detail TEXT NOT NULL, bundle TEXT NOT NULL
        )""",
        """CREATE TABLE observations (
            id TEXT PRIMARY KEY NOT NULL, payload TEXT NOT NULL
        )""",
        """CREATE TABLE dataset_observations (
            dataset_id TEXT NOT NULL REFERENCES datasets(id),
            observation_id TEXT NOT NULL REFERENCES observations(id),
            PRIMARY KEY (dataset_id, observation_id)
        )""",
        """CREATE TABLE dataset_artifacts (
            dataset_id TEXT NOT NULL REFERENCES datasets(id), ref TEXT NOT NULL,
            content BLOB NOT NULL, PRIMARY KEY (dataset_id, ref)
        )""",
        """CREATE TABLE qualifications (
            dataset_id TEXT NOT NULL REFERENCES datasets(id),
            algorithm TEXT NOT NULL, version TEXT NOT NULL, evidence_ref TEXT NOT NULL,
            PRIMARY KEY (dataset_id, algorithm, version),
            FOREIGN KEY (dataset_id, evidence_ref) REFERENCES dataset_artifacts(dataset_id, ref)
        )""",
        """CREATE TABLE processing_runs (
            id TEXT PRIMARY KEY NOT NULL, dataset_id TEXT NOT NULL REFERENCES datasets(id),
            status TEXT NOT NULL CHECK (status IN ('PLANNED','RUNNING','COMPLETED','FAILED','ABORTED')),
            view TEXT NOT NULL, experiment_label TEXT, UNIQUE (id, dataset_id)
        )""",
        """CREATE TABLE run_events (
            run_id TEXT NOT NULL REFERENCES processing_runs(id), status TEXT NOT NULL,
            at TEXT NOT NULL, PRIMARY KEY (run_id, status)
        )""",
        """CREATE TABLE idempotency_records (
            caller_scope TEXT NOT NULL, route TEXT NOT NULL, key_digest TEXT NOT NULL,
            request_digest TEXT NOT NULL, run_id TEXT NOT NULL UNIQUE REFERENCES processing_runs(id),
            receipt TEXT NOT NULL, PRIMARY KEY (caller_scope, route, key_digest)
        )""",
        """CREATE TABLE run_results (
            run_id TEXT NOT NULL, dataset_id TEXT NOT NULL,
            kind TEXT NOT NULL CHECK (kind IN ('listAssociations','listDispositions','listEvidence','listExports')),
            id TEXT NOT NULL, payload TEXT NOT NULL, first_obs TEXT, second_obs TEXT,
            PRIMARY KEY (run_id, kind, id),
            FOREIGN KEY (run_id, dataset_id) REFERENCES processing_runs(id, dataset_id),
            FOREIGN KEY (dataset_id, first_obs) REFERENCES dataset_observations(dataset_id, observation_id),
            FOREIGN KEY (dataset_id, second_obs) REFERENCES dataset_observations(dataset_id, observation_id),
            CHECK (
                (kind = 'listAssociations' AND first_obs IS NOT NULL AND second_obs IS NOT NULL)
                OR (kind = 'listDispositions' AND first_obs IS NOT NULL AND second_obs IS NULL)
                OR (kind IN ('listEvidence','listExports') AND first_obs IS NULL AND second_obs IS NULL)
            )
        )""",
        """CREATE UNIQUE INDEX disposition_once ON run_results(run_id, first_obs)
            WHERE kind = 'listDispositions'""",
        """CREATE TABLE run_artifacts (
            run_id TEXT NOT NULL REFERENCES processing_runs(id), ref TEXT NOT NULL,
            content BLOB NOT NULL, PRIMARY KEY (run_id, ref)
        )""",
        "CREATE INDEX run_state ON processing_runs(status, id)",
        """CREATE TRIGGER run_transition BEFORE UPDATE ON processing_runs
        WHEN NEW.id <> OLD.id OR NEW.dataset_id <> OLD.dataset_id
        OR NEW.experiment_label IS NOT OLD.experiment_label OR NOT (
            (OLD.status = 'PLANNED' AND NEW.status IN ('RUNNING','FAILED','ABORTED'))
            OR (OLD.status = 'RUNNING' AND NEW.status IN ('COMPLETED','FAILED','ABORTED'))
        ) BEGIN SELECT RAISE(ABORT, 'invalid run transition'); END""",
        *(
            f"""CREATE TRIGGER immutable_{table}_{event.lower()} BEFORE {event} ON {table}
            BEGIN SELECT RAISE(ABORT, 'immutable record'); END"""
            for table in (
                "datasets",
                "observations",
                "dataset_observations",
                "dataset_artifacts",
                "qualifications",
                "run_events",
                "idempotency_records",
                "run_results",
                "run_artifacts",
                "processing_runs",
            )
            for event in (("DELETE",) if table == "processing_runs" else ("UPDATE", "DELETE"))
        ),
    ),
    (
        """CREATE TABLE dataset_publications (
            dataset_id TEXT PRIMARY KEY NOT NULL REFERENCES datasets(id),
            manifest_ref TEXT NOT NULL, acquisition_scope TEXT NOT NULL
                CHECK (acquisition_scope IN ('COMPLETE_RESPONSE_SET','PARTIAL_ACQUISITION')),
            payload TEXT NOT NULL,
            FOREIGN KEY (dataset_id, manifest_ref) REFERENCES dataset_artifacts(dataset_id, ref)
        )""",
        """CREATE TRIGGER qualify_acquisition_scope BEFORE INSERT ON qualifications
        WHEN EXISTS (
            SELECT 1 FROM dataset_publications p WHERE p.dataset_id = NEW.dataset_id
                AND (p.acquisition_scope <> 'COMPLETE_RESPONSE_SET' OR p.manifest_ref = NEW.evidence_ref)
        ) OR (EXISTS (SELECT 1 FROM datasets d WHERE d.id = NEW.dataset_id AND d.origin = 'REAL')
            AND NOT EXISTS (SELECT 1 FROM dataset_publications p WHERE p.dataset_id = NEW.dataset_id))
        BEGIN SELECT RAISE(ABORT, 'dataset requires complete acquisition and separate qualification'); END""",
        *(
            f"""CREATE TRIGGER immutable_dataset_publication_{event.lower()} BEFORE {event}
            ON dataset_publications BEGIN SELECT RAISE(ABORT, 'immutable publication'); END"""
            for event in ("UPDATE", "DELETE")
        ),
    ),
    (
        """CREATE TABLE experiments (
            id TEXT PRIMARY KEY NOT NULL,
            dataset_id TEXT NOT NULL REFERENCES datasets(id),
            submitted_at TEXT NOT NULL, manifest BLOB NOT NULL,
            assignment BLOB NOT NULL, assignment_sha256 TEXT NOT NULL
        )""",
        """CREATE TABLE experiment_members (
            experiment_id TEXT NOT NULL REFERENCES experiments(id),
            ordinal INTEGER NOT NULL CHECK (ordinal BETWEEN 1 AND 16),
            run_id TEXT NOT NULL UNIQUE REFERENCES processing_runs(id),
            config_id TEXT NOT NULL,
            PRIMARY KEY (experiment_id, ordinal), UNIQUE (experiment_id, config_id)
        )""",
        """CREATE TABLE experiment_receipts (
            scope TEXT NOT NULL, key_digest TEXT NOT NULL, request_digest TEXT NOT NULL,
            experiment_id TEXT NOT NULL UNIQUE REFERENCES experiments(id),
            assignment_sha256 TEXT NOT NULL, receipt BLOB NOT NULL, location TEXT NOT NULL,
            PRIMARY KEY (scope, key_digest)
        )""",
        """CREATE TABLE experiment_control (
            id INTEGER PRIMARY KEY CHECK (id = 1), generation INTEGER NOT NULL,
            active_claim BLOB
        )""",
        "INSERT INTO experiment_control VALUES (1, 0, NULL)",
        *(
            f"""CREATE TRIGGER immutable_{table}_{event.lower()} BEFORE {event} ON {table}
            BEGIN SELECT RAISE(ABORT, 'immutable experiment record'); END"""
            for table in ("experiments", "experiment_members", "experiment_receipts")
            for event in ("UPDATE", "DELETE")
        ),
    ),
    ("ALTER TABLE experiment_control ADD COLUMN pending_publication BLOB",),
    (
        "ALTER TABLE experiment_control ADD COLUMN pending_admission BLOB",
        "ALTER TABLE experiment_control ADD COLUMN pending_transition BLOB",
    ),
)
