from pathlib import Path

from mietcheck.collector.models import ListingDetail, ListingStub
from mietcheck.labels.sample import MIN_DESCRIPTION_CHARS, draw_sample
from mietcheck.storage.sqlite_repo import ListingRepository


def _db(path: Path) -> Path:
    repo = ListingRepository(path)
    long_text = "x" * MIN_DESCRIPTION_CHARS
    for portal, n in (("kleinanzeigen", 10), ("immoscout", 2)):
        stubs = [ListingStub(portal=portal, listing_id=str(i), url="u") for i in range(n)]
        repo.upsert_seen(stubs, has_details=True)
        for stub in stubs:
            text = long_text if stub.listing_id != "0" else "short"
            content = (
                {"description": text}
                if portal == "kleinanzeigen"
                else {"sections": [{"type": "TEXT_AREA", "title": "Beschreibung", "text": text}]}
            )
            repo.save_detail(
                ListingDetail(portal=portal, listing_id=stub.listing_id, content=content)
            )
    repo.close()
    return path


def test_sample_is_balanced_reproducible_and_skips_short_texts(tmp_path: Path) -> None:
    db = _db(tmp_path / "db.sqlite")
    sample = draw_sample(db, n=6, seed=1)
    assert len(sample) == 6
    assert (sample["description"].str.len() >= MIN_DESCRIPTION_CHARS).all()
    assert (sample["portal"] == "immoscout").sum() == 1  # only one long text there
    assert sample.equals(draw_sample(db, n=6, seed=1))
