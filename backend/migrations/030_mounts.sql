CREATE TABLE bay_mounts(
    bay text PRIMARY KEY REFERENCES bays(code), marker text NOT NULL UNIQUE REFERENCES marker_prints(code),
    physical_code text NOT NULL UNIQUE
);
CREATE TABLE mount_receipts(
    marker text PRIMARY KEY REFERENCES marker_prints(code),
    bay text NOT NULL REFERENCES bays(code), removed_marker text REFERENCES marker_prints(code),
    screening bigint NOT NULL REFERENCES marker_screenings(id),
    registration text UNIQUE NOT NULL, signed_by text NOT NULL, signed_at timestamptz NOT NULL DEFAULT now()
);
