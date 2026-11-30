-- Adjacent-slot placard swaps: both graphics exchange in one signed transaction.
ALTER TABLE marker_screenings
    ADD COLUMN variant text NOT NULL DEFAULT 'with_ink'
    CHECK (variant IN ('with_ink', 'without_ink'));

CREATE TABLE marker_swaps (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    greenhouse text NOT NULL,
    first_bay text NOT NULL REFERENCES bays(code),
    second_bay text NOT NULL REFERENCES bays(code),
    first_marker text NOT NULL REFERENCES marker_prints(code),
    second_marker text NOT NULL REFERENCES marker_prints(code),
    first_old text NOT NULL REFERENCES marker_prints(code),
    second_old text NOT NULL REFERENCES marker_prints(code),
    state text NOT NULL DEFAULT 'pending' CHECK (state IN ('pending', 'signed')),
    created_by text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    signed_by text,
    signed_at timestamptz,
    CHECK (first_bay <> second_bay),
    CHECK (first_marker <> second_marker),
    CHECK (first_old <> second_old)
);

CREATE INDEX marker_swaps_pending ON marker_swaps(id) WHERE state = 'pending';

-- The four screens (two new prints x with-ink / without-ink) bound to the swap,
-- all taken from one shared reference corpus snapshot.
CREATE TABLE swap_screenings (
    swap bigint NOT NULL REFERENCES marker_swaps(id),
    marker text NOT NULL REFERENCES marker_prints(code),
    variant text NOT NULL CHECK (variant IN ('with_ink', 'without_ink')),
    screening bigint NOT NULL REFERENCES marker_screenings(id),
    PRIMARY KEY (swap, marker, variant)
);

-- One colour-masked trial pass: a single reader reports BOTH slots at once.
CREATE TABLE swap_reads (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    swap bigint NOT NULL REFERENCES marker_swaps(id),
    reader text NOT NULL,
    cohort text NOT NULL CHECK (cohort IN ('standard', 'reduced_colour')),
    conditions text NOT NULL CHECK (conditions IN ('dim', 'bright')),
    masked boolean NOT NULL DEFAULT true,
    first_batch text NOT NULL,
    first_symbol text NOT NULL,
    second_batch text NOT NULL,
    second_symbol text NOT NULL,
    recorded_by text NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (swap, reader, conditions)
);

CREATE TABLE swap_receipts (
    swap bigint PRIMARY KEY REFERENCES marker_swaps(id),
    registration text UNIQUE NOT NULL,
    screening_first_ink bigint NOT NULL REFERENCES marker_screenings(id),
    screening_first_no_ink bigint NOT NULL REFERENCES marker_screenings(id),
    screening_second_ink bigint NOT NULL REFERENCES marker_screenings(id),
    screening_second_no_ink bigint NOT NULL REFERENCES marker_screenings(id),
    signed_by text NOT NULL,
    signed_at timestamptz NOT NULL DEFAULT now()
);

-- The four paired trial reads (cohort x light) that backed the receipt.
CREATE TABLE swap_receipt_reads (
    receipt bigint NOT NULL REFERENCES swap_receipts(swap),
    read_id bigint NOT NULL REFERENCES swap_reads(id),
    cohort text NOT NULL,
    conditions text NOT NULL,
    PRIMARY KEY (receipt, cohort, conditions),
    UNIQUE (read_id)
);
