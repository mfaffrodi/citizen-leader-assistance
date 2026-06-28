#!/usr/bin/env python3
"""Map kelurahan operasional (legacy) ke master wilayah BPS di database."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from sqlalchemy import select, update

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.database import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    Kelurahan,
    WilayahKabupaten,
    WilayahKecamatan,
    WilayahKelurahan,
    WilayahProvinsi,
)


async def map_by_name(name: str, dry_run: bool = False) -> bool:
    async with SessionLocal() as db:
        ops_result = await db.execute(select(Kelurahan).where(Kelurahan.name.ilike(name.strip())))
        ops_rows = ops_result.scalars().all()
        if not ops_rows:
            print(f"Tidak ada kelurahan operasional dengan nama '{name}'")
            return False

        master_result = await db.execute(
            select(WilayahKelurahan, WilayahKecamatan, WilayahKabupaten, WilayahProvinsi)
            .join(WilayahKecamatan, WilayahKelurahan.kecamatan_id == WilayahKecamatan.id)
            .join(WilayahKabupaten, WilayahKecamatan.kabupaten_id == WilayahKabupaten.id)
            .join(WilayahProvinsi, WilayahKabupaten.provinsi_id == WilayahProvinsi.id)
            .where(WilayahKelurahan.name.ilike(name.strip()))
            .order_by(WilayahKelurahan.id)
        )
        masters = master_result.all()
        if not masters:
            print(f"Tidak ada master wilayah dengan nama '{name}'")
            return False
        if len(masters) > 1:
            print(f"Peringatan: ditemukan {len(masters)} master '{name}', memakai yang pertama:")
            for wk, wkc, wkb, wp in masters:
                print(f"  - {wk.id}: {wk.name}, {wkc.name}, {wkb.name}, {wp.name}")

        wk, wkc, wkb, wp = masters[0]
        master_id = wk.id

        for k in ops_rows:
            print(f"Map operasional '{k.name}' ({k.id})")
            print(f"  -> master {wk.id} | {wk.name}, {wkc.name}, {wkb.name}, {wp.name}")
            if k.wilayah_kelurahan_id == master_id:
                print("  (sudah ter-mapping, lewati)")
                continue
            if k.wilayah_kelurahan_id and k.wilayah_kelurahan_id != master_id:
                print(f"  PERINGATAN: sudah punya mapping lain ({k.wilayah_kelurahan_id}), akan ditimpa")

            if not dry_run:
                k.wilayah_kelurahan_id = master_id
                k.code = master_id

        if dry_run:
            print("Dry-run: tidak ada perubahan disimpan.")
        else:
            await db.commit()
            print("Mapping berhasil disimpan.")
        return True


async def map_all_unmapped(dry_run: bool = False) -> int:
    mapped = 0
    async with SessionLocal() as db:
        unmapped = (await db.execute(select(Kelurahan).where(Kelurahan.wilayah_kelurahan_id.is_(None)))).scalars().all()
        if not unmapped:
            print("Semua kelurahan operasional sudah ter-mapping.")
            return 0

        for k in unmapped:
            masters = (
                await db.execute(
                    select(WilayahKelurahan, WilayahKecamatan, WilayahKabupaten, WilayahProvinsi)
                    .join(WilayahKecamatan, WilayahKelurahan.kecamatan_id == WilayahKecamatan.id)
                    .join(WilayahKabupaten, WilayahKecamatan.kabupaten_id == WilayahKabupaten.id)
                    .join(WilayahProvinsi, WilayahKabupaten.provinsi_id == WilayahProvinsi.id)
                    .where(WilayahKelurahan.name.ilike(k.name))
                    .order_by(WilayahKelurahan.id)
                )
            ).all()
            if len(masters) != 1:
                print(f"Lewati '{k.name}': master cocok = {len(masters)} (butuh tepat 1)")
                continue
            wk, wkc, wkb, wp = masters[0]
            print(f"Map '{k.name}' -> {wk.id} ({wkc.name}, {wkb.name}, {wp.name})")
            if not dry_run:
                k.wilayah_kelurahan_id = wk.id
                k.code = wk.id
            mapped += 1

        if not dry_run and mapped:
            await db.commit()
    print(f"Total mapped: {mapped}")
    return mapped


def main():
    parser = argparse.ArgumentParser(description="Map kelurahan legacy ke master wilayah")
    parser.add_argument("--name", help="Nama kelurahan, mis. 'Depok Jaya'")
    parser.add_argument("--all-unmapped", action="store_true", help="Map semua yang belum punya wilayah_kelurahan_id")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if args.all_unmapped:
        asyncio.run(map_all_unmapped(args.dry_run))
    elif args.name:
        asyncio.run(map_by_name(args.name, args.dry_run))
    else:
        parser.error("Pilih --name atau --all-unmapped")


if __name__ == "__main__":
    main()
