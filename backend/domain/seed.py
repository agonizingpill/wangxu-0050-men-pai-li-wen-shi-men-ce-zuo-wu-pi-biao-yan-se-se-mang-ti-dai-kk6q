"""Synthetic feature trial corpus and two adjacent physically occupied bays."""
def seed(conn):
    conn.execute("INSERT INTO bays VALUES('BAY-A01','Pine-east','03') ON CONFLICT DO NOTHING")
    conn.execute("INSERT INTO bays VALUES('BAY-A02','Pine-east','04') ON CONFLICT DO NOTHING")
    conn.execute("INSERT INTO crops VALUES('LOT-MINT','BAY-A01','Mint','2026-11-25') ON CONFLICT DO NOTHING")
    conn.execute("INSERT INTO crops VALUES('LOT-BASIL','BAY-A02','Basil','2026-11-25') ON CONFLICT DO NOTHING")
    conn.execute(
        "INSERT INTO marker_prints VALUES('MARK-OLD','LOT-MINT','circle',.3,.6,.4,.7,'active','operator') "
        "ON CONFLICT DO NOTHING"
    )
    conn.execute(
        "INSERT INTO marker_prints VALUES('MARK-OLD-B','LOT-BASIL','triangle',.35,.65,.45,.6,'active','operator') "
        "ON CONFLICT DO NOTHING"
    )
    conn.execute("INSERT INTO bay_mounts VALUES('BAY-A01','MARK-OLD','CLIP-OLD') ON CONFLICT DO NOTHING")
    conn.execute("INSERT INTO bay_mounts VALUES('BAY-A02','MARK-OLD-B','CLIP-OLD-B') ON CONFLICT DO NOTHING")
    # Two drafts whose graphics exchange the two occupied bays' symbols, so a
    # single swap on BAY-A01/BAY-A02 is ready to screen once trials are filed.
    conn.execute(
        "INSERT INTO marker_prints VALUES('MARK-NA','LOT-MINT','triangle',.8,.9,.8,.35,'draft','operator') "
        "ON CONFLICT DO NOTHING"
    )
    conn.execute(
        "INSERT INTO marker_prints VALUES('MARK-NB','LOT-BASIL','circle',.75,.9,.75,.4,'draft','operator') "
        "ON CONFLICT DO NOTHING"
    )
    with conn.cursor() as cursor:
        corpus = []
        for n in range(72):
            texture = ((n*7)%23)/22
            contrast = ((n*13)%37)/36
            shape = ((n*19)%35)/34
            saturation = ((n*11)%27)/26
            recognized = contrast + shape*.82 + texture*.18 > .94
            corpus.append((f"READ-{n:03}",texture,contrast,shape,saturation,recognized))
        cursor.executemany("INSERT INTO calibration_reads VALUES(%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",corpus)
