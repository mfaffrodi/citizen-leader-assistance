"""API route handlers."""

from __future__ import annotations

import asyncio
import uuid
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse, RedirectResponse, Response
from geoalchemy2.elements import WKTElement
from geoalchemy2.shape import to_shape
from sqlalchemy import delete, func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth import (
    create_access_token,
    generate_state,
    get_current_user,
    hash_password,
    require_roles,
    verify_password,
)
from app.config import get_settings
from app.database import get_db
from app.google_oauth import DRIVE_SCOPE, LOGIN_SCOPE, is_drive_configured, is_oauth_configured, resolve_oauth_config
from app.import_.gdrive import (
    download_file,
    extract_folder_id,
    get_drive_access_token,
    get_file_metadata,
    list_folder_images,
    list_folders,
)
from app.import_.ocr import extract_kk_fields
from app.import_.align import auto_align_kk
from app.import_.image_utils import normalize_image_bytes
from app.import_.ocr_template import default_regions, extract_kk_fields_templated
from app.models import (
    AppSettings,
    AuditLog,
    JobStatus,
    KK,
    KKDocument,
    Kelurahan,
    OcrDraft,
    OcrJob,
    OcrTemplate,
    RT,
    RW,
    Tenant,
    User,
    UserRole,
    Warga,
    WilayahKabupaten,
    WilayahKecamatan,
    WilayahKelurahan,
    WilayahProvinsi,
)
from app.schemas import (
    DashboardStats,
    GDriveFolderListOut,
    GDriveImportRequest,
    GDriveStatusOut,
    ImportStatus,
    KKCreate,
    KKOut,
    KKUpdate,
    KelurahanCreate,
    KelurahanFromMaster,
    KelurahanOut,
    LoginRequest,
    MapsSettingsOut,
    MapsSettingsUpdate,
    OcrCommitRequest,
    OcrDraftOut,
    OcrTemplateOut,
    OcrTemplateUpdate,
    RTCreate,
    RTOut,
    RWCreate,
    RWOut,
    SetupRequest,
    SetupStatus,
    TenantOut,
    TenantUpdate,
    TokenResponse,
    UserCreate,
    UserOut,
    UserUpdate,
    WargaIn,
    WargaOut,
    WilayahKabupatenOut,
    WilayahKecamatanOut,
    WilayahKelurahanOut,
    WilayahProvinsiOut,
)

settings = get_settings()
router = APIRouter()
UPLOAD_DIR = Path(__file__).resolve().parents[2] / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
TEMPLATE_DIR = UPLOAD_DIR / "ocr_templates"
TEMPLATE_DIR.mkdir(parents=True, exist_ok=True)

_oauth_states: dict[str, str] = {}
_gdrive_oauth_states: dict[str, str] = {}


async def _load_db_oauth(db: AsyncSession) -> dict | None:
    result = await db.execute(select(AppSettings).where(AppSettings.key == "google_oauth"))
    row = result.scalar_one_or_none()
    return row.value if row else None


async def is_setup_complete(db: AsyncSession) -> bool:
    result = await db.execute(select(AppSettings).where(AppSettings.key == "setup_complete"))
    row = result.scalar_one_or_none()
    return bool(row and row.value.get("done"))


async def log_audit(db: AsyncSession, user: User, action: str, entity: str, entity_id: str | None = None, detail: dict | None = None):
    db.add(AuditLog(tenant_id=user.tenant_id, user_id=user.id, action=action, entity=entity, entity_id=entity_id, detail=detail))


def kk_to_out(kk: KK) -> KKOut:
    lat, lng = None, None
    if kk.location is not None:
        try:
            point = to_shape(kk.location)
            lat, lng = point.y, point.x
        except Exception:
            pass
    return KKOut(
        id=kk.id,
        tenant_id=kk.tenant_id,
        rt_id=kk.rt_id,
        no_kk=kk.no_kk,
        alamat=kk.alamat,
        latitude=lat,
        longitude=lng,
        catatan=kk.catatan,
        warga=[WargaOut.model_validate(w) for w in kk.warga_list if not w.is_deleted],
        created_at=kk.created_at,
    )


def apply_scope_kk(query, user: User):
    if user.role == UserRole.super_admin:
        return query
    if user.role == UserRole.camat:
        return query.where(KK.tenant_id == user.tenant_id)
    if user.role == UserRole.lurah and user.kelurahan_id:
        return query.join(RT).join(RW).where(RW.kelurahan_id == user.kelurahan_id)
    if user.role == UserRole.rw and user.rw_id:
        return query.join(RT).where(RT.rw_id == user.rw_id)
    if user.role == UserRole.rt and user.rt_id:
        return query.where(KK.rt_id == user.rt_id)
    return query.where(KK.tenant_id == user.tenant_id)


@router.get("/health")
async def health():
    return {"status": "ok", "domain": settings.app.domain}


@router.get("/setup/status", response_model=SetupStatus)
async def setup_status(db: AsyncSession = Depends(get_db)):
    complete = await is_setup_complete(db)
    db_oauth = await _load_db_oauth(db)
    return SetupStatus(is_setup_complete=complete, has_oauth=is_oauth_configured(db_oauth))


@router.post("/setup")
async def setup(req: SetupRequest, db: AsyncSession = Depends(get_db)):
    if await is_setup_complete(db):
        raise HTTPException(status_code=400, detail="Setup sudah selesai")
    if req.admin_password != settings.super_admin.password:
        raise HTTPException(status_code=401, detail="Password admin dari config salah")

    admin = User(
        email=req.admin_email,
        username=settings.super_admin.username,
        password_hash=hash_password(req.new_password),
        full_name=req.admin_name,
        role=UserRole.super_admin,
    )
    tenant = Tenant(name=req.tenant_name, slug=req.tenant_slug, composio_gdrive_alias=req.tenant_slug)
    db.add(tenant)
    await db.flush()
    admin.tenant_id = tenant.id
    db.add(admin)
    db.add(AppSettings(key="setup_complete", value={"done": True}))
    await db.commit()
    return {"message": "Setup berhasil"}


@router.post("/auth/login", response_model=TokenResponse)
async def login(req: LoginRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(User).where((User.username == req.username) | (User.email == req.username))
    )
    user = result.scalar_one_or_none()
    if not user or not user.password_hash or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Username atau password salah")
    token = create_access_token({"sub": str(user.id), "role": user.role.value})
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.get("/auth/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)):
    return UserOut.model_validate(user)


@router.get("/auth/google")
async def google_auth(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    db_oauth = await _load_db_oauth(db)
    oauth = resolve_oauth_config(db_oauth)
    if not oauth["client_id"] or not oauth["client_secret"]:
        raise HTTPException(status_code=400, detail="Google OAuth belum dikonfigurasi")
    state = generate_state()
    _oauth_states[state] = str(user.id)
    params = {
        "client_id": oauth["client_id"],
        "redirect_uri": oauth["redirect_uri"],
        "response_type": "code",
        "scope": LOGIN_SCOPE,
        "state": state,
        "access_type": "offline",
        "prompt": "consent",
    }
    return {"url": f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}"}


@router.get("/auth/google/callback")
async def google_callback(code: str, state: str, db: AsyncSession = Depends(get_db)):
    user_id = _oauth_states.pop(state, None)
    if not user_id:
        raise HTTPException(status_code=400, detail="Invalid state")
    db_oauth = await _load_db_oauth(db)
    oauth = resolve_oauth_config(db_oauth)
    if not oauth["client_id"] or not oauth["client_secret"]:
        raise HTTPException(status_code=400, detail="OAuth not configured")
    async with httpx.AsyncClient() as client:
        token_resp = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": oauth["client_id"],
                "client_secret": oauth["client_secret"],
                "redirect_uri": oauth["redirect_uri"],
                "grant_type": "authorization_code",
            },
        )
        token_resp.raise_for_status()
        tokens = token_resp.json()
        userinfo = await client.get(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
        )
        userinfo.raise_for_status()
        info = userinfo.json()

    result = await db.execute(select(User).where(User.email == info["email"]))
    user = result.scalar_one_or_none()
    if not user:
        return RedirectResponse(url=f"https://{settings.app.domain}/login?error=not_provisioned")
    user.google_sub = info.get("sub")
    await db.commit()
    token = create_access_token({"sub": str(user.id), "role": user.role.value})
    response = RedirectResponse(url=f"https://{settings.app.domain}/dashboard")
    response.set_cookie("access_token", token, httponly=True, secure=True, samesite="lax", max_age=28800)
    return response


@router.get("/dashboard/stats", response_model=DashboardStats)
async def dashboard_stats(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    kk_q = select(func.count(KK.id)).where(KK.is_deleted.is_(False))
    warga_q = select(func.count(Warga.id)).where(Warga.is_deleted.is_(False))
    rt_q = select(func.count(RT.id))
    ocr_q = select(func.count(OcrJob.id)).where(OcrJob.status == JobStatus.pending)
    if user.tenant_id and user.role != UserRole.super_admin:
        kk_q = kk_q.where(KK.tenant_id == user.tenant_id)
        warga_q = warga_q.where(Warga.tenant_id == user.tenant_id)
    total_kk = (await db.execute(kk_q)).scalar() or 0
    total_warga = (await db.execute(warga_q)).scalar() or 0
    total_rt = (await db.execute(rt_q)).scalar() or 0
    pending_ocr = (await db.execute(ocr_q)).scalar() or 0
    return DashboardStats(total_kk=total_kk, total_warga=total_warga, total_rt=total_rt, pending_ocr=pending_ocr)


# --- Maps settings ---
@router.get("/settings/maps", response_model=MapsSettingsOut)
async def get_maps_settings(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(AppSettings).where(AppSettings.key == "google_maps"))
    row = result.scalar_one_or_none()
    api_key = (row.value.get("api_key") or "") if row else ""
    enabled = bool(api_key)
    # Client-side Maps JS key is required by the map UI for any logged-in user.
    if user.role == UserRole.super_admin or enabled:
        return MapsSettingsOut(google_maps_enabled=enabled, api_key=api_key)
    return MapsSettingsOut(google_maps_enabled=False)


@router.put("/settings/maps", response_model=MapsSettingsOut)
async def update_maps_settings(
    req: MapsSettingsUpdate,
    user: User = Depends(require_roles(UserRole.super_admin, UserRole.camat)),
    db: AsyncSession = Depends(get_db),
):
    api_key = req.api_key.strip()
    result = await db.execute(select(AppSettings).where(AppSettings.key == "google_maps"))
    row = result.scalar_one_or_none()
    if row:
        row.value = {"api_key": api_key}
    else:
        db.add(AppSettings(key="google_maps", value={"api_key": api_key}))
    await log_audit(db, user, "update", "google_maps", detail={"configured": bool(api_key)})
    await db.commit()
    return MapsSettingsOut(google_maps_enabled=bool(api_key), api_key=api_key)


async def _get_or_create_ocr_template(db: AsyncSession, tenant_id: uuid.UUID) -> OcrTemplate:
    result = await db.execute(
        select(OcrTemplate).where(OcrTemplate.tenant_id == tenant_id, OcrTemplate.is_active.is_(True))
    )
    template = result.scalar_one_or_none()
    if template:
        return template
    template = OcrTemplate(tenant_id=tenant_id, name="Template KK", is_active=True, regions=default_regions())
    db.add(template)
    await db.flush()
    return template


def _template_to_out(template: OcrTemplate) -> OcrTemplateOut:
    out = OcrTemplateOut.model_validate(template)
    if template.reference_filename:
        out.reference_url = f"/api/admin/ocr-template/reference"
    return out


@router.get("/ocr-template/active")
async def get_active_ocr_template(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if not user.tenant_id:
        raise HTTPException(status_code=400, detail="Tenant required")
    template = await _get_or_create_ocr_template(db, user.tenant_id)
    await db.commit()
    return {
        "aspect_ratio": template.regions.get("aspect_ratio", 1.414),
        "regions": template.regions,
        "has_reference": bool(template.reference_filename),
        "reference_url": "/api/ocr-template/reference" if template.reference_filename else None,
    }


@router.get("/ocr-template/reference")
async def get_user_ocr_template_reference(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await get_ocr_template_reference(user=user, db=db)


@router.get("/admin/ocr-template", response_model=OcrTemplateOut)
async def get_admin_ocr_template(
    user: User = Depends(require_roles(UserRole.super_admin, UserRole.camat)),
    db: AsyncSession = Depends(get_db),
):
    if not user.tenant_id:
        raise HTTPException(status_code=400, detail="Tenant required")
    template = await _get_or_create_ocr_template(db, user.tenant_id)
    await db.commit()
    return _template_to_out(template)


@router.put("/admin/ocr-template", response_model=OcrTemplateOut)
async def update_admin_ocr_template(
    req: OcrTemplateUpdate,
    user: User = Depends(require_roles(UserRole.super_admin, UserRole.camat)),
    db: AsyncSession = Depends(get_db),
):
    if not user.tenant_id:
        raise HTTPException(status_code=400, detail="Tenant required")
    template = await _get_or_create_ocr_template(db, user.tenant_id)
    if req.name is not None:
        template.name = req.name
    if req.is_active is not None:
        template.is_active = req.is_active
    if req.regions is not None:
        template.regions = req.regions
    await log_audit(db, user, "update", "ocr_template", str(template.id))
    await db.commit()
    await db.refresh(template)
    return _template_to_out(template)


@router.post("/admin/ocr-template/reference")
async def upload_ocr_template_reference(
    file: UploadFile = File(...),
    user: User = Depends(require_roles(UserRole.super_admin, UserRole.camat)),
    db: AsyncSession = Depends(get_db),
):
    if not user.tenant_id:
        raise HTTPException(status_code=400, detail="Tenant required")
    template = await _get_or_create_ocr_template(db, user.tenant_id)
    ext = Path(file.filename or "reference.jpg").suffix or ".jpg"
    fname = f"{template.id}{ext}"
    dest = TEMPLATE_DIR / fname
    dest.write_bytes(normalize_image_bytes(await file.read(), ext))
    template.reference_filename = fname
    regions = dict(template.regions or default_regions())
    from PIL import Image
    from io import BytesIO
    with Image.open(dest) as ref_img:
        w, h = ref_img.size
        if h:
            regions["aspect_ratio"] = round(w / h, 4)
    template.regions = regions
    await db.commit()
    return {"reference_url": "/api/admin/ocr-template/reference"}


@router.get("/admin/ocr-template/reference")
async def get_ocr_template_reference(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not user.tenant_id:
        raise HTTPException(status_code=400, detail="Tenant required")
    result = await db.execute(
        select(OcrTemplate).where(OcrTemplate.tenant_id == user.tenant_id, OcrTemplate.is_active.is_(True))
    )
    template = result.scalar_one_or_none()
    if not template or not template.reference_filename:
        raise HTTPException(status_code=404, detail="Gambar referensi belum diupload")
    path = TEMPLATE_DIR / template.reference_filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="File referensi tidak ditemukan")
    return FileResponse(path)


# --- Tenants ---
@router.get("/tenants", response_model=list[TenantOut])
async def list_tenants(user: User = Depends(require_roles(UserRole.super_admin)), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Tenant))
    return [TenantOut.model_validate(t) for t in result.scalars()]


@router.patch("/tenants/{tenant_id}", response_model=TenantOut)
async def update_tenant(tenant_id: uuid.UUID, req: TenantUpdate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if user.role not in (UserRole.super_admin, UserRole.camat) and user.tenant_id != tenant_id:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    tenant = result.scalar_one_or_none()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant tidak ditemukan")
    if req.composio_gdrive_alias is not None:
        tenant.composio_gdrive_alias = req.composio_gdrive_alias
    await db.commit()
    return TenantOut.model_validate(tenant)


# --- Users ---
@router.get("/users", response_model=list[UserOut])
async def list_users(user: User = Depends(require_roles(UserRole.super_admin, UserRole.camat, UserRole.lurah)), db: AsyncSession = Depends(get_db)):
    q = select(User)
    if user.role != UserRole.super_admin:
        q = q.where(User.tenant_id == user.tenant_id)
    result = await db.execute(q)
    return [UserOut.model_validate(u) for u in result.scalars()]


@router.post("/users", response_model=UserOut, status_code=201)
async def create_user(req: UserCreate, user: User = Depends(require_roles(UserRole.super_admin, UserRole.camat, UserRole.lurah)), db: AsyncSession = Depends(get_db)):
    tenant_id = req.tenant_id or user.tenant_id
    new_user = User(
        email=req.email,
        full_name=req.full_name,
        role=req.role,
        tenant_id=tenant_id,
        kelurahan_id=req.kelurahan_id,
        rw_id=req.rw_id,
        rt_id=req.rt_id,
        password_hash=hash_password(req.password) if req.password else None,
    )
    db.add(new_user)
    await log_audit(db, user, "create", "user", detail={"email": req.email})
    await db.commit()
    await db.refresh(new_user)
    return UserOut.model_validate(new_user)


@router.patch("/users/{user_id}", response_model=UserOut)
async def update_user(
    user_id: uuid.UUID,
    req: UserUpdate,
    user: User = Depends(require_roles(UserRole.super_admin, UserRole.camat, UserRole.lurah)),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.id == user_id))
    target = result.scalar_one_or_none()
    if not target:
        raise HTTPException(status_code=404, detail="User tidak ditemukan")
    if user.role != UserRole.super_admin and target.tenant_id != user.tenant_id:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    for field in ("full_name", "role", "kelurahan_id", "rw_id", "rt_id", "is_active"):
        val = getattr(req, field)
        if val is not None:
            setattr(target, field, val)
    await log_audit(db, user, "update", "user", str(target.id))
    await db.commit()
    await db.refresh(target)
    return UserOut.model_validate(target)


# --- Wilayah master (Indonesia) ---
@router.get("/wilayah/provinsi", response_model=list[WilayahProvinsiOut])
async def list_wilayah_provinsi(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(WilayahProvinsi).order_by(WilayahProvinsi.name))
    return [WilayahProvinsiOut.model_validate(p) for p in result.scalars()]


@router.get("/wilayah/kabupaten", response_model=list[WilayahKabupatenOut])
async def list_wilayah_kabupaten(
    provinsi_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(WilayahKabupaten)
        .where(WilayahKabupaten.provinsi_id == provinsi_id)
        .order_by(WilayahKabupaten.name)
    )
    return [WilayahKabupatenOut.model_validate(k) for k in result.scalars()]


@router.get("/wilayah/kecamatan", response_model=list[WilayahKecamatanOut])
async def list_wilayah_kecamatan(
    kabupaten_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(WilayahKecamatan)
        .where(WilayahKecamatan.kabupaten_id == kabupaten_id)
        .order_by(WilayahKecamatan.name)
    )
    return [WilayahKecamatanOut.model_validate(k) for k in result.scalars()]


@router.get("/wilayah/kelurahan", response_model=list[WilayahKelurahanOut])
async def list_wilayah_kelurahan(
    kecamatan_id: str,
    q: str | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(WilayahKelurahan).where(WilayahKelurahan.kecamatan_id == kecamatan_id)
    if q:
        stmt = stmt.where(WilayahKelurahan.name.ilike(f"%{q.strip()}%"))
    stmt = stmt.order_by(WilayahKelurahan.name).limit(500)
    result = await db.execute(stmt)
    return [WilayahKelurahanOut.model_validate(k) for k in result.scalars()]


async def _kelurahan_to_out(db: AsyncSession, k: Kelurahan) -> KelurahanOut:
    data = KelurahanOut.model_validate(k).model_dump()
    if not k.wilayah_kelurahan_id:
        return KelurahanOut(**data)
    row = await db.execute(
        select(WilayahKelurahan, WilayahKecamatan, WilayahKabupaten, WilayahProvinsi)
        .join(WilayahKecamatan, WilayahKelurahan.kecamatan_id == WilayahKecamatan.id)
        .join(WilayahKabupaten, WilayahKecamatan.kabupaten_id == WilayahKabupaten.id)
        .join(WilayahProvinsi, WilayahKabupaten.provinsi_id == WilayahProvinsi.id)
        .where(WilayahKelurahan.id == k.wilayah_kelurahan_id)
    )
    hit = row.first()
    if hit:
        wk, wkc, wkb, wp = hit
        data.update(
            {
                "kecamatan_id": wkc.id,
                "kecamatan_name": wkc.name,
                "kabupaten_name": wkb.name,
                "provinsi_name": wp.name,
            }
        )
    return KelurahanOut(**data)


# --- Wilayah operasional (tenant) ---
@router.get("/kelurahan", response_model=list[KelurahanOut])
async def list_kelurahan(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    q = select(Kelurahan)
    if user.tenant_id:
        q = q.where(Kelurahan.tenant_id == user.tenant_id)
    result = await db.execute(q.order_by(Kelurahan.name))
    out = []
    for k in result.scalars():
        out.append(await _kelurahan_to_out(db, k))
    return out


@router.post("/kelurahan/from-master", response_model=KelurahanOut, status_code=201)
async def create_kelurahan_from_master(
    req: KelurahanFromMaster,
    user: User = Depends(require_roles(UserRole.super_admin, UserRole.camat, UserRole.lurah, UserRole.rw, UserRole.rt)),
    db: AsyncSession = Depends(get_db),
):
    if not user.tenant_id:
        raise HTTPException(status_code=400, detail="Tenant required")
    master = await db.get(WilayahKelurahan, req.wilayah_kelurahan_id)
    if not master:
        raise HTTPException(status_code=404, detail="Kelurahan master tidak ditemukan")
    existing = await db.execute(
        select(Kelurahan).where(
            Kelurahan.tenant_id == user.tenant_id,
            Kelurahan.wilayah_kelurahan_id == req.wilayah_kelurahan_id,
        )
    )
    k = existing.scalar_one_or_none()
    if not k:
        k = Kelurahan(tenant_id=user.tenant_id, name=master.name, code=master.id, wilayah_kelurahan_id=master.id)
        db.add(k)
        await db.commit()
        await db.refresh(k)
    return await _kelurahan_to_out(db, k)


@router.post("/kelurahan", response_model=KelurahanOut, status_code=201)
async def create_kelurahan(
    req: KelurahanCreate,
    user: User = Depends(require_roles(UserRole.super_admin, UserRole.camat)),
    db: AsyncSession = Depends(get_db),
):
    if req.wilayah_kelurahan_id:
        return await create_kelurahan_from_master(KelurahanFromMaster(wilayah_kelurahan_id=req.wilayah_kelurahan_id), user, db)
    if not req.name:
        raise HTTPException(status_code=400, detail="Nama kelurahan wajib diisi")
    k = Kelurahan(tenant_id=user.tenant_id, name=req.name, code=req.code)
    db.add(k)
    await db.commit()
    await db.refresh(k)
    return await _kelurahan_to_out(db, k)


@router.get("/rw", response_model=list[RWOut])
async def list_rw(kelurahan_id: uuid.UUID | None = None, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    q = select(RW)
    if kelurahan_id:
        q = q.where(RW.kelurahan_id == kelurahan_id)
    elif user.tenant_id:
        q = q.join(Kelurahan).where(Kelurahan.tenant_id == user.tenant_id)
    q = q.order_by(RW.number)
    result = await db.execute(q)
    return [RWOut(id=r.id, number=r.number, kelurahan_id=r.kelurahan_id, label=f"RW {r.number}") for r in result.scalars()]


@router.post("/rw", response_model=RWOut, status_code=201)
async def create_rw(
    req: RWCreate,
    user: User = Depends(require_roles(UserRole.super_admin, UserRole.camat, UserRole.lurah, UserRole.rw, UserRole.rt)),
    db: AsyncSession = Depends(get_db),
):
    if req.number < 1:
        raise HTTPException(status_code=400, detail="Nomor RW harus bilangan bulat positif")
    existing = await db.execute(
        select(RW).where(RW.kelurahan_id == req.kelurahan_id, RW.number == req.number)
    )
    rw = existing.scalar_one_or_none()
    if not rw:
        rw = RW(kelurahan_id=req.kelurahan_id, number=req.number)
        db.add(rw)
        await db.commit()
        await db.refresh(rw)
    return RWOut(id=rw.id, number=rw.number, kelurahan_id=rw.kelurahan_id, label=f"RW {rw.number}")


@router.get("/rt", response_model=list[RTOut])
async def list_rt(rw_id: uuid.UUID | None = None, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    q = select(RT)
    if rw_id:
        q = q.where(RT.rw_id == rw_id)
    elif user.tenant_id:
        q = q.join(RW).join(Kelurahan).where(Kelurahan.tenant_id == user.tenant_id)
    q = q.order_by(RT.number)
    result = await db.execute(q)
    return [RTOut(id=r.id, number=r.number, rw_id=r.rw_id, label=f"RT {r.number}") for r in result.scalars()]


@router.post("/rt", response_model=RTOut, status_code=201)
async def create_rt(
    req: RTCreate,
    user: User = Depends(require_roles(UserRole.super_admin, UserRole.camat, UserRole.lurah, UserRole.rw, UserRole.rt)),
    db: AsyncSession = Depends(get_db),
):
    if req.number < 1:
        raise HTTPException(status_code=400, detail="Nomor RT harus bilangan bulat positif")
    existing = await db.execute(select(RT).where(RT.rw_id == req.rw_id, RT.number == req.number))
    rt = existing.scalar_one_or_none()
    if not rt:
        rt = RT(rw_id=req.rw_id, number=req.number)
        db.add(rt)
        await db.commit()
        await db.refresh(rt)
    return RTOut(id=rt.id, number=rt.number, rw_id=rt.rw_id, label=f"RT {rt.number}")


# --- KK CRUD ---
@router.get("/kk", response_model=list[KKOut])
async def list_kk(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    q = select(KK).options(selectinload(KK.warga_list)).where(KK.is_deleted.is_(False))
    q = apply_scope_kk(q, user)
    result = await db.execute(q)
    return [kk_to_out(k) for k in result.scalars()]


@router.get("/kk/{kk_id}", response_model=KKOut)
async def get_kk(kk_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    q = select(KK).options(selectinload(KK.warga_list)).where(KK.id == kk_id, KK.is_deleted.is_(False))
    q = apply_scope_kk(q, user)
    result = await db.execute(q)
    kk = result.scalar_one_or_none()
    if not kk:
        raise HTTPException(status_code=404, detail="KK tidak ditemukan")
    return kk_to_out(kk)


@router.post("/kk", response_model=KKOut, status_code=201)
async def create_kk(req: KKCreate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if not user.tenant_id:
        raise HTTPException(status_code=400, detail="User tidak memiliki tenant")
    location = None
    if req.latitude is not None and req.longitude is not None:
        location = WKTElement(f"POINT({req.longitude} {req.latitude})", srid=4326)
    kk = KK(tenant_id=user.tenant_id, rt_id=req.rt_id, no_kk=req.no_kk, alamat=req.alamat, location=location, catatan=req.catatan)
    db.add(kk)
    await db.flush()
    for w in req.warga:
        db.add(Warga(tenant_id=user.tenant_id, kk_id=kk.id, **w.model_dump()))
    await log_audit(db, user, "create", "kk", str(kk.id))
    await db.commit()
    result = await db.execute(select(KK).options(selectinload(KK.warga_list)).where(KK.id == kk.id))
    return kk_to_out(result.scalar_one())


@router.patch("/kk/{kk_id}", response_model=KKOut)
async def update_kk(kk_id: uuid.UUID, req: KKUpdate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    q = select(KK).options(selectinload(KK.warga_list)).where(KK.id == kk_id, KK.is_deleted.is_(False))
    q = apply_scope_kk(q, user)
    result = await db.execute(q)
    kk = result.scalar_one_or_none()
    if not kk:
        raise HTTPException(status_code=404, detail="KK tidak ditemukan")
    for field in ("rt_id", "no_kk", "alamat", "catatan"):
        val = getattr(req, field)
        if val is not None:
            setattr(kk, field, val)
    patch_data = req.model_dump(exclude_unset=True)
    if "latitude" in patch_data or "longitude" in patch_data:
        if req.latitude is not None and req.longitude is not None:
            kk.location = WKTElement(f"POINT({req.longitude} {req.latitude})", srid=4326)
        else:
            kk.location = None
    await log_audit(db, user, "update", "kk", str(kk.id))
    await db.commit()
    await db.refresh(kk)
    return kk_to_out(kk)


@router.delete("/kk/{kk_id}", status_code=204)
async def delete_kk(kk_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    q = select(KK).where(KK.id == kk_id, KK.is_deleted.is_(False))
    q = apply_scope_kk(q, user)
    result = await db.execute(q)
    kk = result.scalar_one_or_none()
    if not kk:
        raise HTTPException(status_code=404, detail="KK tidak ditemukan")
    kk.is_deleted = True
    await log_audit(db, user, "delete", "kk", str(kk.id))
    await db.commit()


# --- Warga CRUD ---
@router.post("/kk/{kk_id}/warga", response_model=WargaOut, status_code=201)
async def add_warga(kk_id: uuid.UUID, req: WargaIn, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    q = select(KK).where(KK.id == kk_id, KK.is_deleted.is_(False))
    q = apply_scope_kk(q, user)
    result = await db.execute(q)
    kk = result.scalar_one_or_none()
    if not kk:
        raise HTTPException(status_code=404, detail="KK tidak ditemukan")
    w = Warga(tenant_id=kk.tenant_id, kk_id=kk_id, **req.model_dump())
    db.add(w)
    await db.commit()
    await db.refresh(w)
    return WargaOut.model_validate(w)


@router.patch("/warga/{warga_id}", response_model=WargaOut)
async def update_warga(warga_id: uuid.UUID, req: WargaIn, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Warga).where(Warga.id == warga_id, Warga.is_deleted.is_(False)))
    w = result.scalar_one_or_none()
    if not w:
        raise HTTPException(status_code=404, detail="Warga tidak ditemukan")
    for k, v in req.model_dump().items():
        setattr(w, k, v)
    await db.commit()
    await db.refresh(w)
    return WargaOut.model_validate(w)


@router.delete("/warga/{warga_id}", status_code=204)
async def delete_warga(warga_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Warga).where(Warga.id == warga_id))
    w = result.scalar_one_or_none()
    if not w:
        raise HTTPException(status_code=404, detail="Warga tidak ditemukan")
    w.is_deleted = True
    await db.commit()


# --- Import & OCR ---
async def _get_draft_for_user(
    draft_id: uuid.UUID,
    user: User,
    db: AsyncSession,
    *,
    allow_committed: bool = False,
) -> OcrDraft:
    result = await db.execute(
        select(OcrDraft).where(OcrDraft.id == draft_id, OcrDraft.tenant_id == user.tenant_id)
    )
    draft = result.scalar_one_or_none()
    if not draft or (draft.committed and not allow_committed):
        raise HTTPException(status_code=404, detail="Draft tidak ditemukan")
    return draft


def _draft_image_path(draft: OcrDraft) -> Path:
    return UPLOAD_DIR / draft.filename


async def _ocr_file_for_tenant(file_path: Path, tenant_id: uuid.UUID, db: AsyncSession):
    tpl_result = await db.execute(
        select(OcrTemplate).where(OcrTemplate.tenant_id == tenant_id, OcrTemplate.is_active.is_(True))
    )
    template = tpl_result.scalar_one_or_none()
    if template and template.regions:
        return await asyncio.to_thread(extract_kk_fields_templated, file_path, template.regions)
    return await asyncio.to_thread(extract_kk_fields, file_path)


async def process_ocr_job(job_id: uuid.UUID, file_path: Path, tenant_id: uuid.UUID):
    from app.database import SessionLocal

    async with SessionLocal() as db:
        result = await db.execute(select(OcrJob).where(OcrJob.id == job_id))
        job = result.scalar_one()
        job.status = JobStatus.processing
        await db.commit()
        try:
            fields, confidence, warga_drafts = await _ocr_file_for_tenant(file_path, tenant_id, db)
            draft = OcrDraft(
                tenant_id=tenant_id,
                job_id=job_id,
                filename=job.filename,
                fields=fields,
                confidence=confidence,
                warga_drafts=warga_drafts,
            )
            db.add(draft)
            job.status = JobStatus.done
        except Exception as exc:
            job.status = JobStatus.failed
            job.error = str(exc)
        await db.commit()


async def _save_and_queue_upload(
    upload_file: UploadFile,
    user: User,
    db: AsyncSession,
    background_tasks: BackgroundTasks,
) -> dict:
    ext = Path(upload_file.filename or "photo.jpg").suffix or ".jpg"
    fname = f"{uuid.uuid4()}{ext}"
    dest = UPLOAD_DIR / fname
    content = normalize_image_bytes(await upload_file.read(), ext)
    dest.write_bytes(content)
    job = OcrJob(tenant_id=user.tenant_id, user_id=user.id, filename=fname, status=JobStatus.pending)
    db.add(job)
    await db.flush()
    background_tasks.add_task(process_ocr_job, job.id, dest, user.tenant_id)
    return {"job_id": str(job.id), "filename": fname}


@router.post("/import/auto-align")
async def auto_align_kk_photo(
    file: UploadFile = File(...),
    aspect_ratio: float = Form(1.3753),
    user: User = Depends(get_current_user),
):
    if not user.tenant_id:
        raise HTTPException(status_code=400, detail="Tenant required")
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="File kosong")
    try:
        aligned = await asyncio.to_thread(auto_align_kk, content, aspect_ratio)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Gagal auto-match: {exc}") from exc
    return Response(content=aligned, media_type="image/jpeg")


@router.post("/import/upload")
async def upload_kk_photo(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not user.tenant_id:
        raise HTTPException(status_code=400, detail="Tenant required")
    result = await _save_and_queue_upload(file, user, db, background_tasks)
    await db.commit()
    return result


@router.post("/import/upload/batch")
async def upload_kk_photos_batch(
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not user.tenant_id:
        raise HTTPException(status_code=400, detail="Tenant required")
    if not files:
        raise HTTPException(status_code=400, detail="Pilih minimal satu file")
    jobs = []
    for upload_file in files:
        jobs.append(await _save_and_queue_upload(upload_file, user, db, background_tasks))
    await db.commit()
    return {"uploaded": len(jobs), "jobs": jobs}


@router.post("/import/gdrive")
async def import_gdrive(
    req: GDriveImportRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    tenant_id = req.tenant_id or user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=400, detail="Tenant required")

    db_oauth = await _load_db_oauth(db)
    if not is_drive_configured(db_oauth):
        raise HTTPException(status_code=400, detail="Google OAuth belum dikonfigurasi di server (env GOOGLE_*)")

    folder_id = req.folder_id
    if not folder_id and req.folder_url:
        try:
            folder_id = extract_folder_id(req.folder_url)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not folder_id:
        raise HTTPException(status_code=400, detail="folder_id atau folder_url wajib diisi")

    access_token = await get_drive_access_token(user, db, db_oauth)
    images = await list_folder_images(folder_id, access_token)
    if not images:
        raise HTTPException(status_code=404, detail="Tidak ada gambar di folder")

    jobs = []
    for img in images:
        fname = f"{uuid.uuid4()}_{img['name']}"
        dest = UPLOAD_DIR / fname
        await download_file(img["id"], dest, access_token)
        job = OcrJob(tenant_id=tenant_id, user_id=user.id, filename=fname, status=JobStatus.pending)
        db.add(job)
        await db.flush()
        jobs.append({"job_id": str(job.id), "filename": fname})
        background_tasks.add_task(process_ocr_job, job.id, dest, tenant_id)
    await db.commit()
    return {"imported": len(jobs), "jobs": jobs}


@router.get("/import/gdrive/status", response_model=GDriveStatusOut)
async def gdrive_status(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    db_oauth = await _load_db_oauth(db)
    return GDriveStatusOut(
        configured=is_drive_configured(db_oauth),
        connected=bool(user.google_drive_refresh_token),
        email=user.google_drive_email,
    )


@router.get("/import/gdrive/connect")
async def gdrive_connect(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    db_oauth = await _load_db_oauth(db)
    oauth = resolve_oauth_config(db_oauth)
    if not is_drive_configured(db_oauth):
        raise HTTPException(status_code=400, detail="Google OAuth belum dikonfigurasi di server (env GOOGLE_*)")
    state = generate_state()
    _gdrive_oauth_states[state] = str(user.id)
    params = {
        "client_id": oauth["client_id"],
        "redirect_uri": oauth["drive_redirect_uri"],
        "response_type": "code",
        "scope": DRIVE_SCOPE,
        "state": state,
        "access_type": "offline",
        "prompt": "consent",
    }
    return {"url": f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}"}


@router.get("/import/gdrive/callback")
async def gdrive_callback(code: str, state: str, db: AsyncSession = Depends(get_db)):
    user_id = _gdrive_oauth_states.pop(state, None)
    if not user_id:
        raise HTTPException(status_code=400, detail="Invalid state")
    db_oauth = await _load_db_oauth(db)
    oauth = resolve_oauth_config(db_oauth)
    if not oauth["client_id"] or not oauth["client_secret"]:
        raise HTTPException(status_code=400, detail="OAuth not configured")

    async with httpx.AsyncClient() as client:
        token_resp = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": oauth["client_id"],
                "client_secret": oauth["client_secret"],
                "redirect_uri": oauth["drive_redirect_uri"],
                "grant_type": "authorization_code",
            },
        )
        if token_resp.status_code != 200:
            return RedirectResponse(url=f"https://{settings.app.domain}/import?gdrive=error")
        tokens = token_resp.json()
        userinfo = await client.get(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
        )
        info = userinfo.json() if userinfo.status_code == 200 else {}

    from datetime import datetime, timedelta, timezone

    result = await db.execute(select(User).where(User.id == uuid.UUID(user_id)))
    user = result.scalar_one_or_none()
    if not user:
        return RedirectResponse(url=f"https://{settings.app.domain}/import?gdrive=error")

    user.google_drive_refresh_token = tokens.get("refresh_token") or user.google_drive_refresh_token
    user.google_drive_access_token = tokens["access_token"]
    user.google_drive_token_expiry = datetime.now(timezone.utc) + timedelta(seconds=tokens.get("expires_in", 3600))
    user.google_drive_email = info.get("email")
    await db.commit()
    return RedirectResponse(url=f"https://{settings.app.domain}/import?gdrive=connected")


@router.get("/import/gdrive/folders", response_model=GDriveFolderListOut)
async def gdrive_list_folders(
    parent_id: str = "root",
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    db_oauth = await _load_db_oauth(db)
    if not is_drive_configured(db_oauth):
        raise HTTPException(status_code=400, detail="Google OAuth belum dikonfigurasi di server")
    access_token = await get_drive_access_token(user, db, db_oauth)
    parent = parent_id or "root"
    if parent == "root":
        parent_name = "Drive Saya"
    else:
        meta = await get_file_metadata(parent, access_token)
        if meta.get("mimeType") != "application/vnd.google-apps.folder":
            raise HTTPException(status_code=400, detail="Bukan folder Google Drive")
        parent_name = meta.get("name", parent)
    folders = await list_folders(parent, access_token)
    return GDriveFolderListOut(
        parent_id=parent,
        parent_name=parent_name,
        folders=folders,
    )


@router.delete("/import/gdrive/disconnect", status_code=204)
async def gdrive_disconnect(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user.google_drive_refresh_token = None
    user.google_drive_access_token = None
    user.google_drive_token_expiry = None
    user.google_drive_email = None
    await db.commit()


@router.get("/import/jobs", response_model=list[ImportStatus])
async def list_import_jobs(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    q = select(OcrJob).where(OcrJob.tenant_id == user.tenant_id).order_by(OcrJob.created_at.desc()).limit(50)
    result = await db.execute(q)
    return [ImportStatus(job_id=j.id, status=j.status, filename=j.filename, error=j.error) for j in result.scalars()]


@router.delete("/import/jobs", status_code=204)
async def clear_import_jobs(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    await db.execute(
        update(OcrDraft)
        .where(OcrDraft.tenant_id == user.tenant_id, OcrDraft.job_id.isnot(None))
        .values(job_id=None)
    )
    await db.execute(delete(OcrJob).where(OcrJob.tenant_id == user.tenant_id))
    await log_audit(db, user, "clear", "ocr_jobs", None)
    await db.commit()


@router.get("/import/drafts", response_model=list[OcrDraftOut])
async def list_drafts(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    q = select(OcrDraft).where(OcrDraft.tenant_id == user.tenant_id, OcrDraft.committed.is_(False))
    result = await db.execute(q)
    return [OcrDraftOut.model_validate(d) for d in result.scalars()]


@router.get("/import/drafts/{draft_id}", response_model=OcrDraftOut)
async def get_draft(draft_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    draft = await _get_draft_for_user(draft_id, user, db, allow_committed=True)
    return OcrDraftOut.model_validate(draft)


@router.get("/import/drafts/{draft_id}/image")
async def get_draft_image(draft_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    draft = await _get_draft_for_user(draft_id, user, db)
    path = _draft_image_path(draft)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="File foto tidak ditemukan")
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        media_type = "application/pdf"
    elif suffix in {".png"}:
        media_type = "image/png"
    elif suffix in {".webp"}:
        media_type = "image/webp"
    else:
        media_type = "image/jpeg"
    return FileResponse(path, media_type=media_type, filename=draft.filename)


@router.post("/import/drafts/{draft_id}/re-ocr", response_model=OcrDraftOut)
async def rerun_draft_ocr(
    draft_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not user.tenant_id:
        raise HTTPException(status_code=400, detail="Tenant required")
    draft = await _get_draft_for_user(draft_id, user, db)
    path = _draft_image_path(draft)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="File foto tidak ditemukan")
    try:
        fields, confidence, warga_drafts = await _ocr_file_for_tenant(path, user.tenant_id, db)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"OCR gagal: {exc}") from exc
    draft.fields = fields
    draft.confidence = confidence
    draft.warga_drafts = warga_drafts
    await log_audit(db, user, "re-ocr", "ocr_draft", str(draft_id))
    await db.commit()
    await db.refresh(draft)
    return OcrDraftOut.model_validate(draft)


@router.post("/import/drafts/{draft_id}/realign", response_model=OcrDraftOut)
async def realign_draft(
    draft_id: uuid.UUID,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not user.tenant_id:
        raise HTTPException(status_code=400, detail="Tenant required")
    draft = await _get_draft_for_user(draft_id, user, db)
    content = normalize_image_bytes(await file.read(), ".jpg")
    if not content:
        raise HTTPException(status_code=400, detail="File kosong")

    path = _draft_image_path(draft)
    jpg_path = path.with_suffix(".jpg")
    if jpg_path != path and path.exists():
        path.unlink()
    jpg_path.write_bytes(content)
    draft.filename = jpg_path.name

    try:
        fields, confidence, warga_drafts = await _ocr_file_for_tenant(jpg_path, user.tenant_id, db)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"OCR gagal setelah kalibrasi: {exc}") from exc

    draft.fields = fields
    draft.confidence = confidence
    draft.warga_drafts = warga_drafts
    await log_audit(db, user, "realign", "ocr_draft", str(draft_id))
    await db.commit()
    await db.refresh(draft)
    return OcrDraftOut.model_validate(draft)


@router.delete("/import/drafts/{draft_id}", status_code=204)
async def delete_draft(
    draft_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(OcrDraft).where(OcrDraft.id == draft_id, OcrDraft.tenant_id == user.tenant_id)
    )
    draft = result.scalar_one_or_none()
    if not draft or draft.committed:
        raise HTTPException(status_code=404, detail="Draft tidak ditemukan")
    job_id = draft.job_id
    await db.delete(draft)
    if job_id:
        job_result = await db.execute(
            select(OcrJob).where(OcrJob.id == job_id, OcrJob.tenant_id == user.tenant_id)
        )
        job = job_result.scalar_one_or_none()
        if job:
            await db.delete(job)
    await log_audit(db, user, "delete", "ocr_draft", str(draft_id))
    await db.commit()


@router.post("/import/drafts/{draft_id}/commit", response_model=KKOut)
async def commit_draft(draft_id: uuid.UUID, req: OcrCommitRequest, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(OcrDraft).where(OcrDraft.id == draft_id, OcrDraft.tenant_id == user.tenant_id))
    draft = result.scalar_one_or_none()
    if not draft or draft.committed:
        raise HTTPException(status_code=404, detail="Draft tidak ditemukan atau sudah di-commit")
    location = None
    if req.latitude is not None and req.longitude is not None:
        location = WKTElement(f"POINT({req.longitude} {req.latitude})", srid=4326)
    kk = KK(tenant_id=user.tenant_id, rt_id=req.rt_id, no_kk=req.no_kk, alamat=req.alamat, location=location)
    db.add(kk)
    await db.flush()
    for w in req.warga:
        db.add(Warga(tenant_id=user.tenant_id, kk_id=kk.id, **w.model_dump()))
    db.add(KKDocument(tenant_id=user.tenant_id, kk_id=kk.id, filename=draft.filename, source="ocr"))
    draft.committed = True
    await db.commit()
    result = await db.execute(select(KK).options(selectinload(KK.warga_list)).where(KK.id == kk.id))
    return kk_to_out(result.scalar_one())


@router.get("/geo/kk")
async def geo_kk(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if user.role == UserRole.super_admin:
        q = text("""
            SELECT k.id, k.no_kk, k.alamat,
                   ST_Y(k.location::geometry) as lat,
                   ST_X(k.location::geometry) as lng
            FROM kk k
            WHERE k.is_deleted = false AND k.location IS NOT NULL
        """)
        result = await db.execute(q)
    else:
        q = text("""
            SELECT k.id, k.no_kk, k.alamat,
                   ST_Y(k.location::geometry) as lat,
                   ST_X(k.location::geometry) as lng
            FROM kk k
            WHERE k.is_deleted = false AND k.location IS NOT NULL
            AND k.tenant_id = :tenant_id
        """)
        result = await db.execute(q, {"tenant_id": str(user.tenant_id)})
    return [{"id": str(r.id), "no_kk": r.no_kk, "alamat": r.alamat, "lat": r.lat, "lng": r.lng} for r in result]
