#!/usr/bin/env python3
"""Seed master wilayah Indonesia (provinsi → kelurahan) from public API."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

import httpx
from sqlalchemy import select, func
from sqlalchemy.dialects.postgresql import insert

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.database import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    WilayahProvinsi,
    WilayahKabupaten,
    WilayahKecamatan,
    WilayahKelurahan,
)

CDN = "https://cdn.jsdelivr.net/gh/izzulabadi/api-wilayah-indonesia-2026@v1.0.4/api"


async def fetch_json(client: httpx.AsyncClient, url: str):
    resp = await client.get(url, timeout=60.0)
    resp.raise_for_status()
    return resp.json()


async def seed_villages_for_districts(client: httpx.AsyncClient, district_ids: list[str], batch_size: int = 40):
    sem = asyncio.Semaphore(batch_size)

    async def one(district_id: str):
        async with sem:
            try:
                rows = await fetch_json(client, f"{CDN}/villages/{district_id}.json")
            except Exception:
                return []
            return [
                {"id": r["id"], "kecamatan_id": r["districtId"], "name": r["name"]}
                for r in rows
            ]

    tasks = [one(did) for did in district_ids]
    chunks = await asyncio.gather(*tasks)
    return [row for chunk in chunks for row in chunk]


async def run_seed(province_filter: str | None = None):
    async with httpx.AsyncClient() as client:
        provinces = await fetch_json(client, f"{CDN}/provinces.json")
        regencies = await fetch_json(client, f"{CDN}/regencies.json")
        districts = await fetch_json(client, f"{CDN}/districts.json")

        if province_filter:
            provinces = [p for p in provinces if p["id"] == province_filter]
            regencies = [r for r in regencies if r["provinceId"] == province_filter]
            regency_ids = {r["id"] for r in regencies}
            districts = [d for d in districts if d["regencyId"] in regency_ids]

        prov_rows = [{"id": p["id"], "name": p["name"]} for p in provinces]
        kab_rows = [{"id": r["id"], "provinsi_id": r["provinceId"], "name": r["name"]} for r in regencies]
        kec_rows = [{"id": d["id"], "kabupaten_id": d["regencyId"], "name": d["name"]} for d in districts]
        district_ids = [d["id"] for d in districts]

        print(f"Provinsi: {len(prov_rows)}, Kab/Kota: {len(kab_rows)}, Kecamatan: {len(kec_rows)}")
        print("Mengunduh kelurahan/desa per kecamatan...")
        kel_rows = await seed_villages_for_districts(client, district_ids)
        print(f"Kelurahan/Desa: {len(kel_rows)}")

    async with SessionLocal() as db:
        if prov_rows:
            await db.execute(insert(WilayahProvinsi).values(prov_rows).on_conflict_do_nothing())
        if kab_rows:
            await db.execute(insert(WilayahKabupaten).values(kab_rows).on_conflict_do_nothing())
        if kec_rows:
            await db.execute(insert(WilayahKecamatan).values(kec_rows).on_conflict_do_nothing())
        if kel_rows:
            chunk = 2000
            for i in range(0, len(kel_rows), chunk):
                await db.execute(
                    insert(WilayahKelurahan).values(kel_rows[i : i + chunk]).on_conflict_do_nothing()
                )
        await db.commit()

        for model, label in (
            (WilayahProvinsi, "provinsi"),
            (WilayahKabupaten, "kabupaten"),
            (WilayahKecamatan, "kecamatan"),
            (WilayahKelurahan, "kelurahan"),
        ):
            count = (await db.execute(select(func.count()).select_from(model))).scalar_one()
            print(f"Total {label} di DB: {count}")


def main():
    parser = argparse.ArgumentParser(description="Seed master wilayah Indonesia")
    parser.add_argument("--provinsi", help="Hanya provinsi tertentu, mis. 32 untuk Jawa Barat")
    args = parser.parse_args()
    asyncio.run(run_seed(args.provinsi))


if __name__ == "__main__":
    main()
