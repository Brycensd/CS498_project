"""supabase/seed.sql must match the in-memory seed, so both backends start with the same data."""

import importlib.util
from pathlib import Path

GENERATOR = Path(__file__).resolve().parents[1] / "supabase" / "generate_seed.py"


def test_seed_sql_is_up_to_date():
    spec = importlib.util.spec_from_file_location("generate_seed", GENERATOR)
    generator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generator)

    assert generator.SEED_FILE.read_text(encoding="utf-8") == generator.seed_sql(), (
        "Run `python supabase/generate_seed.py` after changing core/memory_repo.py"
    )
