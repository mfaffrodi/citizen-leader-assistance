"""Pydantic schemas."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from app.models import JobStatus, UserRole


class SetupStatus(BaseModel):
    is_setup_complete: bool
    has_oauth: bool


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class SetupRequest(BaseModel):
    admin_password: str
    new_password: str = Field(min_length=8)
    tenant_name: str
    tenant_slug: str
    admin_email: EmailStr
    admin_name: str


class UserOut(BaseModel):
    id: UUID
    email: str
    full_name: str
    role: UserRole
    tenant_id: UUID | None
    kelurahan_id: UUID | None = None
    rw_id: UUID | None = None
    rt_id: UUID | None = None

    model_config = {"from_attributes": True}


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str
    role: UserRole
    password: str | None = None
    tenant_id: UUID | None = None
    kelurahan_id: UUID | None = None
    rw_id: UUID | None = None
    rt_id: UUID | None = None


class UserUpdate(BaseModel):
    full_name: str | None = None
    role: UserRole | None = None
    kelurahan_id: UUID | None = None
    rw_id: UUID | None = None
    rt_id: UUID | None = None
    is_active: bool | None = None


class RegionRect(BaseModel):
    x: float
    y: float
    w: float
    h: float


class MemberRegions(BaseModel):
    start_y: float = 0.2
    row_height: float = 0.032
    max_rows: int = 12
    nama: dict[str, float]
    nik: dict[str, float]
    hubungan: dict[str, float]


class OcrRegions(BaseModel):
    aspect_ratio: float = 1.414
    no_kk: dict[str, float]
    alamat: dict[str, float]
    members: dict[str, Any]


class OcrTemplateOut(BaseModel):
    id: UUID
    tenant_id: UUID
    name: str
    is_active: bool
    reference_filename: str | None
    regions: dict[str, Any]
    reference_url: str | None = None

    model_config = {"from_attributes": True}


class OcrTemplateUpdate(BaseModel):
    name: str | None = None
    is_active: bool | None = None
    regions: dict[str, Any] | None = None


class TenantOut(BaseModel):
    id: UUID
    name: str
    slug: str
    composio_gdrive_alias: str | None

    model_config = {"from_attributes": True}


class TenantUpdate(BaseModel):
    composio_gdrive_alias: str | None = None


class KelurahanOut(BaseModel):
    id: UUID
    name: str
    code: str | None = None
    wilayah_kelurahan_id: str | None = None
    kecamatan_id: str | None = None
    kecamatan_name: str | None = None
    kabupaten_name: str | None = None
    provinsi_name: str | None = None

    model_config = {"from_attributes": True}


class KelurahanCreate(BaseModel):
    name: str | None = None
    code: str | None = None
    wilayah_kelurahan_id: str | None = None


class KelurahanFromMaster(BaseModel):
    wilayah_kelurahan_id: str


class WilayahProvinsiOut(BaseModel):
    id: str
    name: str

    model_config = {"from_attributes": True}


class WilayahKabupatenOut(BaseModel):
    id: str
    name: str
    provinsi_id: str

    model_config = {"from_attributes": True}


class WilayahKecamatanOut(BaseModel):
    id: str
    name: str
    kabupaten_id: str

    model_config = {"from_attributes": True}


class WilayahKelurahanOut(BaseModel):
    id: str
    name: str
    kecamatan_id: str

    model_config = {"from_attributes": True}


class RWOut(BaseModel):
    id: UUID
    number: int
    kelurahan_id: UUID
    label: str | None = None

    model_config = {"from_attributes": True}


class RWCreate(BaseModel):
    kelurahan_id: UUID
    number: int


class RTOut(BaseModel):
    id: UUID
    number: int
    rw_id: UUID
    label: str | None = None

    model_config = {"from_attributes": True}


class RTCreate(BaseModel):
    rw_id: UUID
    number: int


class WargaIn(BaseModel):
    nik: str = Field(min_length=16, max_length=16)
    nama: str
    tempat_lahir: str | None = None
    tanggal_lahir: date | None = None
    jenis_kelamin: str | None = None
    agama: str | None = None
    status_perkawinan: str | None = None
    pekerjaan: str | None = None
    kewarganegaraan: str | None = "WNI"
    hubungan_keluarga: str | None = None


class WargaOut(WargaIn):
    id: UUID
    kk_id: UUID

    model_config = {"from_attributes": True}


class KKCreate(BaseModel):
    rt_id: UUID
    no_kk: str = Field(min_length=16, max_length=16)
    alamat: str = ""
    latitude: float | None = None
    longitude: float | None = None
    catatan: str | None = None
    warga: list[WargaIn] = []


class KKUpdate(BaseModel):
    rt_id: UUID | None = None
    no_kk: str | None = None
    alamat: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    catatan: str | None = None


class KKOut(BaseModel):
    id: UUID
    tenant_id: UUID
    rt_id: UUID
    no_kk: str
    alamat: str
    latitude: float | None = None
    longitude: float | None = None
    catatan: str | None = None
    warga: list[WargaOut] = []
    created_at: datetime

    model_config = {"from_attributes": True}


class GDriveImportRequest(BaseModel):
    folder_id: str | None = None
    folder_url: str | None = None
    tenant_id: UUID | None = None


class GDriveStatusOut(BaseModel):
    configured: bool
    connected: bool
    email: str | None = None


class GDriveFolderOut(BaseModel):
    id: str
    name: str


class GDriveFolderListOut(BaseModel):
    parent_id: str
    parent_name: str
    folders: list[GDriveFolderOut]


class ImportStatus(BaseModel):
    job_id: UUID
    status: JobStatus
    filename: str
    error: str | None = None


class OcrDraftOut(BaseModel):
    id: UUID
    filename: str
    fields: dict[str, Any]
    confidence: dict[str, float]
    warga_drafts: list[dict[str, Any]]
    committed: bool

    model_config = {"from_attributes": True}


class OcrCommitRequest(BaseModel):
    rt_id: UUID
    no_kk: str
    alamat: str = ""
    latitude: float | None = None
    longitude: float | None = None
    warga: list[WargaIn]


class DashboardStats(BaseModel):
    total_kk: int
    total_warga: int
    total_rt: int
    pending_ocr: int


class MapsSettingsOut(BaseModel):
    google_maps_enabled: bool
    api_key: str | None = None


class MapsSettingsUpdate(BaseModel):
    api_key: str = ""
