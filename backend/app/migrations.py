"""Lightweight schema migrations run at startup."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

MIGRATIONS = [
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS google_drive_refresh_token VARCHAR(512)",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS google_drive_access_token TEXT",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS google_drive_token_expiry TIMESTAMPTZ",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS google_drive_email VARCHAR(255)",
    """
    CREATE TABLE IF NOT EXISTS ocr_templates (
        id UUID PRIMARY KEY,
        tenant_id UUID NOT NULL REFERENCES tenants(id),
        name VARCHAR(200) NOT NULL DEFAULT 'Template KK',
        is_active BOOLEAN NOT NULL DEFAULT TRUE,
        reference_filename VARCHAR(500),
        regions JSONB NOT NULL DEFAULT '{}',
        created_at TIMESTAMPTZ DEFAULT NOW(),
        updated_at TIMESTAMPTZ DEFAULT NOW()
    )
    """,
    "ALTER TABLE kelurahan ADD COLUMN IF NOT EXISTS wilayah_kelurahan_id VARCHAR(10) REFERENCES wilayah_kelurahan(id)",
    "CREATE UNIQUE INDEX IF NOT EXISTS uq_rw_kelurahan_number ON rw (kelurahan_id, number)",
    "CREATE UNIQUE INDEX IF NOT EXISTS uq_rt_rw_number ON rt (rw_id, number)",
]


async def run_migrations(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        for sql in MIGRATIONS:
            await conn.execute(text(sql))
