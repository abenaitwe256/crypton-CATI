"""Tests that the Alembic initial migration is valid (Stage 4).

Runs without a live database. Verifies the migration script imports
cleanly and the Alembic config loads.
"""

from alembic.config import Config
from alembic.script import ScriptDirectory


def test_alembic_config_loads() -> None:
    cfg = Config("alembic.ini")
    assert cfg.get_main_option("script_location") == "alembic"


def test_initial_migration_module_valid() -> None:
    import importlib.util
    from pathlib import Path

    migration_path = Path("alembic/versions/0001_initial_schema.py").resolve()
    assert migration_path.exists(), f"migration not found: {migration_path}"
    spec = importlib.util.spec_from_file_location(
        "cati_migrations_0001_initial_schema", migration_path
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert hasattr(mod, "upgrade")
    assert hasattr(mod, "downgrade")
    assert mod.revision == "0001_initial_schema"
    assert mod.down_revision is None


def test_script_directory_loads() -> None:
    cfg = Config("alembic.ini")
    script = ScriptDirectory.from_config(cfg)
    assert script.get_current_head() == "0001_initial_schema"
