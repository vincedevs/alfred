"""Search beyond the merged ranking: the re-ranker (on or off), the user's own words next to
the English query, and find_in_documents, which lists every occurrence."""

import asyncio
import json

import pytest
from test_library import fake_embedder, fake_vision, pdf_bytes, ready  # noqa: F401

from alfred import library as library_module
from alfred.config import SECRET_SETTINGS, load_config
from alfred.library import Library, Limits
from alfred.services import reranker

NOTES = [
    "Mindanao wind farm: INV-2025-0042 paid in March. Luzon solar: INV-2025-0043 pending.",
    "Site visit to Mindanao on 12 May. The Mindanao team asked for spare blades.",
    "Budget review: the deposit is held until the final inspection.",
]


def make(tmp_path, reranker=None) -> Library:
    return Library(tmp_path / "library", fake_vision, Limits(max_mb=5), fake_embedder, "fake",
                   reranker=reranker)  # fmt: skip


def with_library(tmp_path, body, reranker=None):
    async def main():
        library = make(tmp_path, reranker)
        library.start()
        try:
            await body(library)
        finally:
            await library.stop()

    asyncio.run(main())


def test_the_reranker_decides_the_order(tmp_path):
    asked = []

    async def rerank(query, passages):
        asked.append((query, passages))
        return [1.0 if "Budget review" in p else 0.0 for p in passages]  # the last page first

    async def body(library):
        await ready(library, "notes.pdf", pdf_bytes(tmp_path, NOTES))
        found = await library.search("Mindanao deposit")
        assert found[0]["location"] == "page 3" and len(asked) == 1
        query, passages = asked[0]
        assert query == "Mindanao deposit" and passages[0].startswith("notes.pdf › page")

    with_library(tmp_path, body, rerank)


@pytest.mark.parametrize("problem", ["slow", "error", "wrong count"])
def test_search_never_breaks_or_waits_long_on_the_reranker(tmp_path, monkeypatch, problem):
    monkeypatch.setattr(library_module, "RERANK_SECONDS", 0.1)

    async def rerank(query, passages):
        if problem == "slow":
            await asyncio.sleep(5)
        if problem == "error":
            raise RuntimeError("HTTP 429")
        return [1.0]

    async def body(library):
        await ready(library, "notes.pdf", pdf_bytes(tmp_path, NOTES))
        merged = await make_plain(tmp_path).search("Mindanao blades")
        assert await library.search("Mindanao blades") == merged  # the merged order stands

    with_library(tmp_path, body, rerank)


def make_plain(tmp_path) -> Library:
    """The same library without a re-ranker (it reads the same database)."""
    return Library(tmp_path / "library", fake_vision, Limits(max_mb=5), fake_embedder, "fake")


def test_the_users_own_words_are_searched_by_keyword_too(tmp_path):
    async def body(library):
        await ready(library, "notes.pdf", pdf_bytes(tmp_path, NOTES))
        searched = []
        real = library._by_keyword
        library._by_keyword = lambda text, *rest: searched.append(text) or real(text, *rest)
        found = await library.search("payment", words="INV-2025-0042")  # as they said it
        assert found[0]["location"] == "page 1" and "INV-2025-0042" in searched[0]

    with_library(tmp_path, body)


def test_every_occurrence_is_found_with_its_place(tmp_path, monkeypatch):
    async def body(library):
        await ready(library, "notes.pdf", pdf_bytes(tmp_path, NOTES))
        found = library.find_text("mindanao")  # any case
        assert found["found"] == 3 and {h["location"] for h in found["hits"]} == {
            "page 1",
            "page 2",
        }
        assert "Mindanao wind farm" in found["hits"][0]["text"]
        codes = library.find_text(r"INV-\d{4}-\d+", is_pattern=True)
        assert codes["found"] == 2 and "INV-2025-0043" in codes["hits"][1]["text"]
        assert library.find_text("blades", document="notes.pdf")["found"] == 1
        assert library.find_text("Cebu")["found"] == 0
        monkeypatch.setattr(library_module, "FOUND_AT_MOST", 1)
        capped = library.find_text("Mindanao")
        assert len(capped["hits"]) == 1 and capped["listed"] == "the first 1 of 3"

    with_library(tmp_path, body)


def test_a_bad_or_runaway_pattern_is_refused_or_stopped(tmp_path, monkeypatch):
    async def body(library):
        await ready(library, "slow.txt", ("a" * 5000 + "!").encode())
        assert "isn't valid" in library.find_text("(unclosed", is_pattern=True)["error"]
        assert "1 to 200" in library.find_text("x" * 201)["error"]
        assert "no document" in library.find_text("a", document="nothing.pdf")["error"]
        monkeypatch.setattr(library_module, "FIND_SECONDS", 0.2)
        stopped = library.find_text(r"(a+)+$", is_pattern=True)  # backtracks for ever
        assert "stopped" in stopped

    with_library(tmp_path, body)


def test_the_reranker_is_a_setting(monkeypatch):
    off = load_config({"OPENAI_API_KEY": "sk-x"})
    assert off.rerank_model == "" and reranker(off) is None
    no_key = load_config({"OPENAI_API_KEY": "sk-x", "ALFRED_RERANK_MODEL": "rerank-3-lite"})
    assert reranker(no_key) is None  # needs its key
    on = load_config({"OPENAI_API_KEY": "sk-x", "ALFRED_RERANK_MODEL": "rerank-3-lite",
                      "VOYAGE_API_KEY": "pa-secret"})  # fmt: skip
    assert reranker(on) is not None
    assert "voyage_api_key" in SECRET_SETTINGS and "pa-secret" not in repr(on)


def test_voyage_is_asked_the_documented_way(monkeypatch):
    import httpx

    sent = {}

    def answer(request):
        sent.update(url=str(request.url), auth=request.headers["Authorization"])
        sent["body"] = request.read().decode()
        scored = [{"index": 1, "relevance_score": 0.9}, {"index": 0, "relevance_score": 0.2}]
        return httpx.Response(200, json={"data": scored})

    real = httpx.AsyncClient
    monkeypatch.setattr(
        httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(answer), **kw)
    )
    scores = asyncio.run(library_module.voyage_reranker("pa-k", "rerank-3-lite")("q", ["a", "b"]))
    assert scores == [0.2, 0.9]
    assert sent["url"] == "https://api.voyageai.com/v1/rerank" and sent["auth"] == "Bearer pa-k"
    body = json.loads(sent["body"])
    assert body["model"] == "rerank-3-lite" and body["documents"] == ["a", "b"]


def test_big_files_of_records_are_searched_by_keyword_and_rank_behind_documents(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(library_module, "RECORDS_FROM_MB", 0)  # any log counts as records
    embedded = []

    async def embed(texts):
        embedded.extend(texts)
        return await fake_embedder(texts)

    log = "".join(f"{n} dispatch hold on Ibayon Reach released by mirror\n" for n in range(400))

    async def main():
        library = Library(tmp_path / "library", fake_vision, Limits(max_mb=5), embed, "fake")
        library.start()
        try:
            doc = await ready(library, "notes.pdf", pdf_bytes(tmp_path, NOTES))
            records = await ready(library, "gateway.log", log.encode())
            assert records.records and not doc.records
            assert not any("gateway.log" in text for text in embedded)  # never embedded
            assert await library.embed_missing() == 0  # nor caught up later
            found = await library.search("Mindanao dispatch hold")
            assert found[0]["document"] == "notes.pdf"  # the document leads
            assert any(hit["document"] == "gateway.log" for hit in found)  # the log still there
            one = await library.search("released by mirror", document="gateway.log")
            assert one and all(hit["document"] == "gateway.log" for hit in one)
        finally:
            await library.stop()

    asyncio.run(main())


def test_a_table_is_cut_between_rows_each_piece_with_its_header():
    from alfred.library import CHUNK, chunks

    header = "| Row | SKU | Product | Unit Price | Unit Cost |\n| --- | --- | --- | --- | --- |"
    rows = [f"| {n} | SKU-{n:04d} | Product {n} | {n}.50 | {n}.25 |" for n in range(2, 400)]
    text = "# Inventory\n\nEvery product, by SKU.\n\n" + "\n".join([header, *rows])
    pieces = chunks(text)
    assert len(pieces) > 5 and all(len(p) <= CHUNK + len(header) + 1 for p in pieces)
    for piece in pieces[1:]:  # a row is never read without what its columns mean
        assert piece.startswith(header)
    kept = [
        line for p in pieces for line in p.splitlines() if line.startswith("| ") and "SKU-" in line
    ]
    assert kept == rows  # every row whole, once
    wide = "| " + " | ".join(f"column {n}" for n in range(300)) + " |"  # too wide to repeat
    rule = "|" + "---|" * 300
    table = "\n".join([wide, rule, *("| " + " | ".join(["1"] * 300) + " |" for _ in range(30))])
    assert sum(len(p) for p in chunks(table)) < len(table) * 1.5
    prose = "The committee met on Tuesday. " * 200
    assert chunks(prose) == library_module.windows(prose, CHUNK, library_module.OVERLAP)


def test_search_gives_the_whole_passage(tmp_path):
    async def body(library):
        text = ("Filler about the harbour. " * 50) + "The CIO is Mr. Leo M. Park."
        await ready(library, "org.txt", text.encode())
        (hit,) = await library.search("who is the CIO")
        assert "Leo M. Park" in hit["passage"]  # the end of the passage, not cut off

    with_library(tmp_path, body)


def test_a_name_said_in_full_finds_its_row_among_rows_alike(tmp_path):
    from alfred.library import word_pairs

    assert {"betty twin", "twin pack"} <= word_pairs("How much is the Betty Twin Pack at 7-Eleven?")
    assert word_pairs("Coca-Cola can 330 ml") == {"coca cola", "cola can", "can 330", "330ml"}
    assert word_pairs("Who is the CIO of the university") == set()  # everyday words: none

    async def body(library):
        header = "SKU,Product Name,Brand,Category,Unit Price (PHP),Unit Cost (PHP)\n"
        rows = [  # Betty's other products, and other brands' twin packs: the words, apart
            f"SKU-{n},Betty Tissue Pack {n},Betty,Personal Care,{n}.50,{n}.25" if n % 2 else
            f"SKU-{n},Twin Soap Pack {n},Safeguard,Personal Care,{n}.50,{n}.25"
            for n in range(1, 900)
        ]  # fmt: skip
        rows[640] = "SKU-641,Betty Twin Pack,Betty,Personal Care,94.06,68.53"
        await ready(library, "store.csv", (header + "\n".join(rows)).encode())
        ranked, named = library._by_phrase(word_pairs("Betty Twin Pack"), None, [])
        first = ranked[0]
        assert named[0] == first  # and it names the product: kept first above a re-ranker
        text = library._sql("SELECT text FROM chunks WHERE rowid = ?", (first,))[0][0]
        assert "Betty Twin Pack" in text  # first, over rows that have the words apart
        found = await library.search(
            "unit price of the product named Betty Twin Pack", words="Betty Twin Pack"
        )
        assert "Betty Twin Pack" in found[0]["passage"]
        whole = await library.search("Personal Care unit price", limit=8)  # one location,
        assert len({hit["passage"] for hit in whole}) > 1  # rows 2-501: its chunks all count

        async def contrary(query, texts):  # a re-ranker that gets it backwards
            return [float(i) for i in range(len(texts))]

        library._reranker = contrary
        found = await library.search(
            "unit price of the product named Betty Twin Pack", words="Betty Twin Pack"
        )
        assert "Betty Twin Pack" in found[0]["passage"]  # a name said in full stays on top

    with_library(tmp_path, body)


def test_a_short_page_comes_whole_so_nothing_on_it_is_missed(tmp_path):
    page = (
        "Vice Chancellor for Academic Affairs: Dr. Helena M. Cruz, Learning Sciences. "
        + "The schools report to the vice chancellors and meet every term. " * 25
        + "Chair of Quantitative Methods: Dr. Anders J. Cruz, Biostatistics."
    )

    async def body(library):
        await ready(library, "org.pdf", pdf_bytes(tmp_path, [page]))
        assert len(library._sql("SELECT rowid FROM chunks")) > 1  # the page is two chunks
        found = await library.search("Dr. Helena M. Cruz title", words="Doctor Cruz")
        assert "Helena" in found[0]["passage"] and "Anders" in found[0]["passage"]
        assert [hit["location"] for hit in found].count("page 1") == 1  # given once

    with_library(tmp_path, body)
