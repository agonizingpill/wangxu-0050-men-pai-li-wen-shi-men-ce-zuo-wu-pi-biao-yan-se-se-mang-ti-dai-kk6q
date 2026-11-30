CREATE TABLE bays(
    code text PRIMARY KEY, greenhouse text NOT NULL, mounting_slot text NOT NULL,
    UNIQUE(greenhouse,mounting_slot)
);
CREATE TABLE crops(
    batch text PRIMARY KEY, bay text NOT NULL REFERENCES bays(code), crop_name text NOT NULL,
    registered_on date NOT NULL
);
CREATE TABLE marker_prints(
    code text PRIMARY KEY, batch text NOT NULL REFERENCES crops(batch), symbol text NOT NULL,
    texture double precision NOT NULL CHECK(texture BETWEEN 0 AND 1),
    contrast double precision NOT NULL CHECK(contrast BETWEEN 0 AND 1),
    shape_separation double precision NOT NULL CHECK(shape_separation BETWEEN 0 AND 1),
    ink_saturation double precision NOT NULL CHECK(ink_saturation BETWEEN 0 AND 1),
    state text NOT NULL DEFAULT 'draft' CHECK(state IN('draft','active','retired')),
    created_by text NOT NULL
);
CREATE UNIQUE INDEX single_active_print_per_batch ON marker_prints(batch) WHERE state='active';
