"""DB_SUFFIX: a test index (units_v2, chunks_v2, …) next to the live tables."""
import dataclasses

import httpx
import pytest

from app.config import settings
from app.store import SupabaseStore


def store_and_calls(suffix):
    calls = []

    def handler(request):
        calls.append(request.url.path.removeprefix("/rest/v1"))
        return httpx.Response(200, json=[])

    s = dataclasses.replace(settings, supabase_url="https://x.supabase.co", supabase_key="sb_secret_x",
                            db_suffix=suffix)
    client = httpx.Client(base_url="https://x.supabase.co/rest/v1", transport=httpx.MockTransport(handler))
    return SupabaseStore(s, client=client), calls


@pytest.mark.parametrize("suffix", ["", "_v2"])
def test_book_tables_get_the_suffix_feedback_does_not(suffix):
    store, calls = store_and_calls(suffix)
    store.load_units()
    store.match([0.0] * 4, "maliki", 3)
    store.ping()
    store.select("chunks", select="id")
    store.upsert("units", [{"key": "k"}])
    store.select("feedback")
    assert calls == [f"/units{suffix}", f"/rpc/match_chunks{suffix}", f"/index_meta{suffix}",
                     f"/chunks{suffix}", f"/units{suffix}", "/feedback"]


def test_suffix_is_validated():
    with pytest.raises(ValueError):
        dataclasses.replace(settings, db_suffix="; drop table units")
