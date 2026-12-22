from satyapan.patram import client as c


def test_transport_body_has_no_system_message_and_is_cached(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "CACHE_DIR", tmp_path)
    monkeypatch.delenv("PATRAM_URL", raising=False)
    sent = []

    def transport(body):
        sent.append(body)
        return {"choices": [{"message": {"content": "X"}, "finish_reason": "stop",
                             "logprobs": {"content": [{"token": "X", "logprob": -0.5}]}}]}
    cl = c.PatramClient(transport=transport)
    a, b = cl.ask([b"img"], "read", "p1"), cl.ask([b"img"], "read", "p1")
    assert [m["role"] for m in sent[0]["messages"]] == ["user"] and len(sent) == 1
    assert a.text == b.text == "X" and b.cached and b.token_logprobs == [-0.5]


def test_a_named_image_is_found_in_the_cache_even_when_its_bytes_differ(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "CACHE_DIR", tmp_path)
    monkeypatch.delenv("PATRAM_URL", raising=False)
    cl = c.PatramClient(transport=lambda b: {"choices": [{"message": {"content": "X"}}]})
    cl.ask([b"png on linux"], "read", "p1", image_ids=["abc:top"])
    assert c.PatramClient(offline=True).ask([b"png on mac"], "read", "p1", image_ids=["abc:top"]).cached
