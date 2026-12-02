"""0.7.4 (the frame words rule, written before the code): frame words out of BM25, vendored code out of code links and
overview, the save reminder once per REMIND_HOURS per memory (not per server process). Synthetic data."""

from cotrail import graphify as GF
from cotrail import memory_mcp as M
from cotrail.memory import ProjectMemory, frame_lemmas


def _t(i, role, text, ts, session="s1"):
    return {"id": f"t{i}", "session": session, "role": role, "ts": ts, "text": text, "source": "transcript"}


TURNS = [
    _t(1, "user", "Перенеси бота на новый хостинг.", "2026-03-01T10:00:00Z", "a"),
    _t(2, "assistant", "Код бота менять не пришлось: он берёт адрес из файла настроек.", "2026-03-01T10:05:00Z", "a"),
    _t(3, "user", "Подпиши сборку постоянным ключом.", "2026-03-02T10:00:00Z", "b"),
    _t(4, "assistant", "Файл сборки менять не пришлось, ключ лежит вне репозитория.", "2026-03-02T10:05:00Z", "b"),
    _t(5, "user", "Решили: колесо стоит 100 звёзд за прокрутку.", "2026-03-03T10:00:00Z", "c"),
    _t(6, "assistant", "Цена колеса задаётся в таблице wheel_config, коммит 1a2b3c4.", "2026-03-03T10:05:00Z", "c"),
]


def _mem(tmp_path, monkeypatch):
    monkeypatch.delenv("COTRAIL_QUALITY", raising=False)
    monkeypatch.setenv("COTRAIL_ECONOMY", "off")
    m = ProjectMemory(tmp_path / "proj", home=tmp_path / "home")
    m.import_turns(TURNS)
    return m


def test_frame_words_do_not_bring_records_without_the_subject(tmp_path, monkeypatch):
    import cotrail.memory as MM

    monkeypatch.setattr(MM, "FRAME_ON", True)  # off by default (COTRAIL_FRAME=on)
    m = _mem(tmp_path, monkeypatch)
    hits = [h for h in m.recall("что в коде придётся менять, если колесо подешевеет", k=6) if h.line == "main"]
    texts = " ".join(m.s.q("SELECT text FROM episodes WHERE id=?", (h.episode,))[0][0] for h in hits)
    assert "колесо" in texts.lower() or "колеса" in texts.lower()
    assert "хостинг" not in texts and "ключом" not in texts  # matched only «код / менять / придётся»


def test_only_frame_words_are_scored_as_they_are(tmp_path, monkeypatch):
    import cotrail.memory as MM

    monkeypatch.setattr(MM, "FRAME_ON", True)
    m = _mem(tmp_path, monkeypatch)
    hits = [h for h in m.recall("что в коде менять?", k=6) if h.line == "main"]
    assert hits  # nothing else in the question: the frame words still find records


def test_frame_rule_is_off_by_default(tmp_path, monkeypatch):
    import cotrail.memory as MM

    monkeypatch.setattr(MM, "FRAME_ON", False)
    m = _mem(tmp_path, monkeypatch)
    m._lexical("что в коде придётся менять, если колесо подешевеет")
    assert m._frame_drop("что в коде придётся менять, если колесо подешевеет") == set()


def test_frame_list_is_normalized():
    fr = frame_lemmas()
    assert {"код", "менять", "code"} <= fr and "колесо" not in fr


def test_vendored_paths_and_submodules(tmp_path):
    for f in ("third_party/zlib/inflate.c", "app/vendor/lib.js", "x/node_modules/a/index.js", "deps/sqlite/sqlite3.c",
              "External/foo.cc", "web/app.min.js", "lib/Pods/AFNetworking/a.m"):
        assert GF.is_vendored(f), f
    for f in ("src/spa/spa_validator.cc", "src/tunnel/h2_transport.cc", "backend/deploy/script.py", "vendors.md"):
        assert not GF.is_vendored(f), f
    (tmp_path / ".gitmodules").write_text('[submodule "libs/xray"]\n\tpath = libs/xray\n\turl = https://example.org/x.git\n',
                                          "utf-8")
    subs = GF.submodule_paths(tmp_path)
    assert subs == ["libs/xray"] and GF.is_vendored("libs/xray/core/main.go", subs)
    assert not GF.is_vendored("libs/xray2/main.go", subs)


def test_overview_leaves_out_vendored_and_submodules(tmp_path):
    from cotrail import overview as O

    (tmp_path / ".gitmodules").write_text('[submodule "ext"]\n\tpath = ext/lib\n', "utf-8")
    files = {"src/app.py", "third_party/x/y.c", "ext/lib/a.c"}
    assert O._excluded(tmp_path, files, repo=False) == {"third_party/x/y.c", "ext/lib/a.c"}


def test_link_conversation_skips_vendored_code(tmp_path):
    db = GF.connect(tmp_path / "g.sqlite")
    db.execute("CREATE TABLE IF NOT EXISTS concepts (id TEXT, label TEXT, kind TEXT)")
    db.executemany("INSERT INTO concepts VALUES (?,?,?)", [("c1", "inflate_fast", "identifier"),
                                                          ("c2", "check_replay", "identifier")])
    db.executemany("INSERT INTO code_nodes (id, label, file, loc, file_type, community) VALUES (?,?,?,?,?,?)",
                   [("n1", "inflate_fast()", "third_party/zlib/inflate.c", "", "code", 0),
                    ("n2", "check_replay()", "src/spa/spa_validator.cc", "", "code", 0)])
    db.commit()
    GF.link_conversation(db)
    assert [r[0] for r in db.execute("SELECT code FROM code_links")] == ["n2"]


def test_save_reminder_once_across_server_processes(tmp_path, monkeypatch):
    m = _mem(tmp_path, monkeypatch)
    M._reminded = False
    assert "has not been saved yet" in M._save_reminder(m, "claude-ai")
    M._reminded = False  # a client that starts the server again for the next call
    assert M._save_reminder(m, "claude-ai") == ""
