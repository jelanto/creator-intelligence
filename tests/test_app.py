import re

from ci import youtube


def csrf(client):
    with client.session_transaction() as s:
        return s.get("csrf")


def get_otp(capsys):
    out = capsys.readouterr().out
    return re.findall(r"OTP for \S+: (\d{6})", out)[-1]


def register(client, capsys, email="jelci@example.com"):
    client.get("/register")
    client.post("/register", data={"csrf": csrf(client), "full_name": "Jelci Antoniya", "email": email})
    code = get_otp(capsys)
    return client.post("/verify", data={"csrf": csrf(client), "otp": code}, follow_redirects=True)


class FakeRequest:
    def __init__(self, payload): self.payload = payload
    def execute(self): return self.payload


class FakeClient:
    def videos(self):
        class V:
            def list(self, **kw):
                return FakeRequest({"items": [{"snippet": {"title": "Learn Flask", "channelTitle": "Code Channel",
                                                           "publishedAt": "2026-10-14T00:00:00Z", "thumbnails": {}},
                                               "statistics": {"viewCount": "10000", "likeCount": "500", "commentCount": "120"}}]})
        return V()

    def commentThreads(self):
        class C:
            def list(self, **kw):
                texts = ["Love this, so helpful!", "great tutorial thanks", "worst audio", "which editor is this",
                         "amazing and clear!!", "boring intro", "thanks a lot", "ok"]
                return FakeRequest({"items": [{"snippet": {"topLevelComment": {"snippet": {"textDisplay": t}}}} for t in texts]})
        return C()


def test_requires_login(app):
    assert app.test_client().get("/dashboard").headers["Location"].endswith("/login")


def test_register_login_and_wrong_otp(app, capsys):
    c = app.test_client()
    r = register(c, capsys)
    assert b"Welcome back, Jelci" in r.data
    c.get("/logout")
    c.get("/login")
    c.post("/login", data={"csrf": csrf(c), "email": "jelci@example.com"})
    get_otp(capsys)
    r = c.post("/verify", data={"csrf": csrf(c), "otp": "000000"}, follow_redirects=True)
    assert b"not correct" in r.data


def test_post_without_csrf_is_rejected(app):
    r = app.test_client().post("/login", data={"email": "x@example.com"})
    assert r.status_code == 400


def test_full_analysis_flow(app, capsys, monkeypatch):
    monkeypatch.setattr(youtube, "get_client", lambda key: FakeClient())
    c = app.test_client()
    register(c, capsys)
    r = c.post("/analyze", data={"csrf": csrf(c), "url": "https://youtu.be/dQw4w9WgXcQ"}, follow_redirects=True)
    assert r.status_code == 200
    assert b"Sentiment Results" in r.data and b"Learn Flask" in r.data and b"5.00%" in r.data   # LVR = 500/10000
    h = c.get("/history")
    assert b"Learn Flask" in h.data
    d = c.get("/dashboard")
    assert b"Total analyses" in d.data


def test_invalid_link_shows_message(app, capsys):
    c = app.test_client()
    register(c, capsys)
    r = c.post("/analyze", data={"csrf": csrf(c), "url": "not a link"}, follow_redirects=True)
    assert b"doesn&#39;t look like a YouTube video link" in r.data


def test_other_users_results_are_hidden(app, capsys, monkeypatch):
    monkeypatch.setattr(youtube, "get_client", lambda key: FakeClient())
    a = app.test_client(); register(a, capsys, "a@example.com")
    r = a.post("/analyze", data={"csrf": csrf(a), "url": "dQw4w9WgXcQ"})
    rid = r.headers["Location"].rsplit("/", 1)[-1]
    b = app.test_client(); register(b, capsys, "b@example.com")
    assert b.get(f"/results/{rid}").status_code == 404

