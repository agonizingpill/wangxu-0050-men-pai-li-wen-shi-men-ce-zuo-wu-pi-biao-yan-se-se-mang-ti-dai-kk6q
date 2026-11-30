"""Synthetic feature trial corpus and one physically occupied greenhouse bay."""
def seed(conn):
    conn.execute("INSERT INTO bays VALUES('BAY-A01','Pine-east','03') ON CONFLICT DO NOTHING")
    conn.execute("INSERT INTO crops VALUES('LOT-MINT','BAY-A01','Mint','2026-11-25') ON CONFLICT DO NOTHING")
    conn.execute(
        "INSERT INTO marker_prints VALUES('MARK-OLD','LOT-MINT','circle',.3,.6,.4,.7,'active','operator') "
        "ON CONFLICT DO NOTHING"
    )
    conn.execute("INSERT INTO bay_mounts VALUES('BAY-A01','MARK-OLD','CLIP-OLD') ON CONFLICT DO NOTHING")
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
