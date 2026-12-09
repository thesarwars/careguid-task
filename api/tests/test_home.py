def test_root_serves_swagger_docs(client):
    res = client.get("/")
    assert res.status_code == 200
    assert b"swagger" in res.content.lower()
