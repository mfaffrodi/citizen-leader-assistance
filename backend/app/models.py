"""SQLAlchemy ORM models."""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime

from geoalchemy2 import Geography
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class UserRole(str, enum.Enum):
    super_admin = "super_admin"
    camat = "camat"
    lurah = "lurah"
    rw = "rw"
    rt = "rt"


class JobStatus(str, enum.Enum):
    pending = "pending"
    processing = "processing"
    done = "done"
    failed = "failed"


class Tenant(Base):
    __tablename__ = "tenants"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    composio_gdrive_alias: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    users: Mapped[list[User]] = relationship(back_populates="tenant")
    kelurahan_list: Mapped[list[Kelurahan]] = relationship(back_populates="tenant")


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id"))
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    username: Mapped[str | None] = mapped_column(String(100), unique=True)
    password_hash: Mapped[str | None] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(200), default="")
    role: Mapped[UserRole] = mapped_column(Enum(UserRole), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    kelurahan_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("kelurahan.id"))
    rw_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("rw.id"))
    rt_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("rt.id"))
    google_sub: Mapped[str | None] = mapped_column(String(255))
    google_drive_refresh_token: Mapped[str | None] = mapped_column(String(512))
    google_drive_access_token: Mapped[str | None] = mapped_column(Text)
    google_drive_token_expiry: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    google_drive_email: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    tenant: Mapped[Tenant | None] = relationship(back_populates="users")


class AppSettings(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[dict] = mapped_column(JSONB, default=dict)


class WilayahProvinsi(Base):
    __tablename__ = "wilayah_provinsi"

    id: Mapped[str] = mapped_column(String(2), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)

    kabupaten_list: Mapped[list[WilayahKabupaten]] = relationship(back_populates="provinsi")


class WilayahKabupaten(Base):
    __tablename__ = "wilayah_kabupaten"

    id: Mapped[str] = mapped_column(String(4), primary_key=True)
    provinsi_id: Mapped[str] = mapped_column(String(2), ForeignKey("wilayah_provinsi.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)

    provinsi: Mapped[WilayahProvinsi] = relationship(back_populates="kabupaten_list")
    kecamatan_list: Mapped[list[WilayahKecamatan]] = relationship(back_populates="kabupaten")


class WilayahKecamatan(Base):
    __tablename__ = "wilayah_kecamatan"

    id: Mapped[str] = mapped_column(String(6), primary_key=True)
    kabupaten_id: Mapped[str] = mapped_column(String(4), ForeignKey("wilayah_kabupaten.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)

    kabupaten: Mapped[WilayahKabupaten] = relationship(back_populates="kecamatan_list")
    kelurahan_list: Mapped[list[WilayahKelurahan]] = relationship(back_populates="kecamatan")


class WilayahKelurahan(Base):
    __tablename__ = "wilayah_kelurahan"

    id: Mapped[str] = mapped_column(String(10), primary_key=True)
    kecamatan_id: Mapped[str] = mapped_column(String(6), ForeignKey("wilayah_kecamatan.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)

    kecamatan: Mapped[WilayahKecamatan] = relationship(back_populates="kelurahan_list")
    kelurahan_ops: Mapped[list[Kelurahan]] = relationship(back_populates="wilayah_kelurahan")


class Kelurahan(Base):
    __tablename__ = "kelurahan"
    __table_args__ = (
        UniqueConstraint("tenant_id", "wilayah_kelurahan_id", name="uq_kelurahan_tenant_master"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    wilayah_kelurahan_id: Mapped[str | None] = mapped_column(String(10), ForeignKey("wilayah_kelurahan.id"), index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str | None] = mapped_column(String(20))

    tenant: Mapped[Tenant] = relationship(back_populates="kelurahan_list")
    wilayah_kelurahan: Mapped[WilayahKelurahan | None] = relationship(back_populates="kelurahan_ops")
    rw_list: Mapped[list[RW]] = relationship(back_populates="kelurahan")


class RW(Base):
    __tablename__ = "rw"
    __table_args__ = (UniqueConstraint("kelurahan_id", "number", name="uq_rw_kelurahan_number"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    kelurahan_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("kelurahan.id"), nullable=False)
    number: Mapped[int] = mapped_column(Integer, nullable=False)

    kelurahan: Mapped[Kelurahan] = relationship(back_populates="rw_list")
    rt_list: Mapped[list[RT]] = relationship(back_populates="rw")


class RT(Base):
    __tablename__ = "rt"
    __table_args__ = (UniqueConstraint("rw_id", "number", name="uq_rt_rw_number"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    rw_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("rw.id"), nullable=False)
    number: Mapped[int] = mapped_column(Integer, nullable=False)

    rw: Mapped[RW] = relationship(back_populates="rt_list")
    kk_list: Mapped[list[KK]] = relationship(back_populates="rt")


class KK(Base):
    __tablename__ = "kk"
    __table_args__ = (UniqueConstraint("tenant_id", "no_kk", name="uq_kk_tenant_no"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    rt_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("rt.id"), nullable=False)
    no_kk: Mapped[str] = mapped_column(String(16), nullable=False)
    alamat: Mapped[str] = mapped_column(Text, default="")
    location: Mapped[object | None] = mapped_column(Geography(geometry_type="POINT", srid=4326))
    catatan: Mapped[str | None] = mapped_column(Text)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    rt: Mapped[RT] = relationship(back_populates="kk_list")
    warga_list: Mapped[list[Warga]] = relationship(back_populates="kk", cascade="all, delete-orphan")
    documents: Mapped[list[KKDocument]] = relationship(back_populates="kk", cascade="all, delete-orphan")


class Warga(Base):
    __tablename__ = "warga"
    __table_args__ = (UniqueConstraint("tenant_id", "nik", name="uq_warga_tenant_nik"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    kk_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("kk.id"), nullable=False)
    nik: Mapped[str] = mapped_column(String(16), nullable=False)
    nama: Mapped[str] = mapped_column(String(200), nullable=False)
    tempat_lahir: Mapped[str | None] = mapped_column(String(100))
    tanggal_lahir: Mapped[date | None] = mapped_column(Date)
    jenis_kelamin: Mapped[str | None] = mapped_column(String(20))
    agama: Mapped[str | None] = mapped_column(String(50))
    status_perkawinan: Mapped[str | None] = mapped_column(String(50))
    pekerjaan: Mapped[str | None] = mapped_column(String(100))
    kewarganegaraan: Mapped[str | None] = mapped_column(String(50), default="WNI")
    hubungan_keluarga: Mapped[str | None] = mapped_column(String(50))
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False)

    kk: Mapped[KK] = relationship(back_populates="warga_list")


class KKDocument(Base):
    __tablename__ = "kk_documents"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    kk_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("kk.id"))
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    filename: Mapped[str] = mapped_column(String(500), nullable=False)
    source: Mapped[str] = mapped_column(String(50), default="upload")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    kk: Mapped[KK | None] = relationship(back_populates="documents")


class OcrJob(Base):
    __tablename__ = "ocr_jobs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))
    filename: Mapped[str] = mapped_column(String(500))
    status: Mapped[JobStatus] = mapped_column(Enum(JobStatus), default=JobStatus.pending)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class OcrDraft(Base):
    __tablename__ = "ocr_drafts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    job_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("ocr_jobs.id"))
    filename: Mapped[str] = mapped_column(String(500))
    fields: Mapped[dict] = mapped_column(JSONB, default=dict)
    confidence: Mapped[dict] = mapped_column(JSONB, default=dict)
    warga_drafts: Mapped[list] = mapped_column(JSONB, default=list)
    committed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    action: Mapped[str] = mapped_column(String(100))
    entity: Mapped[str] = mapped_column(String(100))
    entity_id: Mapped[str | None] = mapped_column(String(100))
    detail: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class OcrTemplate(Base):
    __tablename__ = "ocr_templates"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), default="Template KK")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    reference_filename: Mapped[str | None] = mapped_column(String(500))
    regions: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
