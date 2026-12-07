async def test_root(client):
    resp = await client.get("/")
    assert resp.status_code == 200
    assert "message" in resp.json()


async def test_health_db(client):
    resp = await client.get("/health/db")
    assert resp.status_code == 200
    body = resp.json()
    assert body["database"] == "ok"
    assert body["latency_ms"] >= 0
