CREATE TABLE calibration_reads(
    serial text PRIMARY KEY, texture double precision NOT NULL CHECK(texture BETWEEN 0 AND 1),
    contrast double precision NOT NULL CHECK(contrast BETWEEN 0 AND 1),
    shape_separation double precision NOT NULL CHECK(shape_separation BETWEEN 0 AND 1),
    ink_saturation double precision NOT NULL CHECK(ink_saturation BETWEEN 0 AND 1), recognized boolean NOT NULL
);
CREATE TABLE marker_screenings(
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    marker text NOT NULL REFERENCES marker_prints(code), result jsonb NOT NULL
);
CREATE TABLE marker_observations(
    marker text NOT NULL REFERENCES marker_prints(code), reader text NOT NULL,
    cohort text NOT NULL CHECK(cohort IN('standard','reduced_colour')),
    conditions text NOT NULL CHECK(conditions IN('dim','bright')),
    reported_symbol text NOT NULL,
    PRIMARY KEY(marker,reader,conditions)
);
