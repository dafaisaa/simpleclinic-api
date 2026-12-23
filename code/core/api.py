import jwt
from datetime import datetime, timedelta, timezone
from typing import Any, List, Optional

from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.db.models import Case, IntegerField, Q, When
from django.shortcuts import get_object_or_404

from ninja import NinjaAPI, Query, Schema
from ninja.errors import HttpError
from ninja.pagination import PaginationBase, paginate
from ninja.security import HttpBearer

from .models import ConsultationNote, MedicalRecord, PatientQueue, Polyclinic
from .schemas import (
    ConsultationNoteIn,
    ConsultationNoteOut,
    LoginIn,
    MedicalRecordIn,
    MedicalRecordOut,
    MessageOut,
    PolyclinicIn,
    PolyclinicOut,
    PolyclinicUpdateIn,
    QueueIn,
    QueueOut,
    RegisterIn,
    TokenOut,
    UserOut,
)
from .throttling import check_rate_limit

JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = 60


# ==========================================
# 1. AUTHENTICATION (JWT BEARER TOKEN)
# ==========================================
def create_access_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "user_id": user.id,
        "username": user.username,
        "iat": now,
        "exp": now + timedelta(minutes=JWT_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=JWT_ALGORITHM)


class JWTAuth(HttpBearer):
    def authenticate(self, request, token: str):
        try:
            payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[JWT_ALGORITHM])
            user = User.objects.get(id=payload["user_id"])
            return user
        except jwt.ExpiredSignatureError:
            raise HttpError(401, "Token sudah kedaluwarsa. Silakan login kembali.")
        except (jwt.InvalidTokenError, User.DoesNotExist):
            raise HttpError(401, "Token tidak valid.")


jwt_auth = JWTAuth()


# ==========================================
# 2. CUSTOM PAGINATION
# ==========================================
class CustomPagination(PaginationBase):
    class Input(Schema):
        page: int = 1
        per_page: int = 5

    class Output(Schema):
        items: List[Any]
        total: int
        page: int
        per_page: int
        total_pages: int

    def paginate_queryset(self, queryset, pagination: Input, **params):
        page = max(1, pagination.page)
        per_page = max(1, min(pagination.per_page, 50))
        total = queryset.count()
        start = (page - 1) * per_page
        end = start + per_page
        total_pages = (total + per_page - 1) // per_page if total > 0 else 1
        return {
            "items": queryset[start:end],
            "total": total,
            "page": page,
            "per_page": per_page,
            "total_pages": total_pages,
        }


# ==========================================
# 3. INISIALISASI NINJA API (DOCS OTOMATIS)
# ==========================================
api = NinjaAPI(
    title="SimpleClinic REST API",
    version="1.0.0",
    description="Backend REST API Sistem Manajemen Poliklinik, Antrean Prioritas, & Rekam Medis (UAS Pemrograman Sisi Server).",
    urls_namespace="simpleclinic_api_v1",
)


# ==========================================
# 4. ENDPOINT AUTH (REGISTER, LOGIN, ME)
# ==========================================
@api.post("/auth/register", response={201: TokenOut}, tags=["Authentication"])
def auth_register(request, data: RegisterIn):
    check_rate_limit(request, scope="auth_register", limit=10, period=60)
    if User.objects.filter(username=data.username).exists():
        raise HttpError(400, f"Username '{data.username}' sudah digunakan.")

    user = User.objects.create_user(
        username=data.username,
        email=data.email,
        password=data.password,
        first_name=data.first_name or "",
        last_name=data.last_name or "",
    )
    token = create_access_token(user)
    return 201, {"access_token": token, "token_type": "Bearer", "user": user}


@api.post("/auth/login", response=TokenOut, tags=["Authentication"])
def auth_login(request, data: LoginIn):
    check_rate_limit(request, scope="auth_login", limit=10, period=60)
    user = authenticate(username=data.username, password=data.password)
    if not user:
        raise HttpError(401, "Username atau password salah.")

    token = create_access_token(user)
    return {"access_token": token, "token_type": "Bearer", "user": user}


@api.get("/auth/me", response=UserOut, auth=jwt_auth, tags=["Authentication"])
def auth_me(request):
    return request.auth


# ==========================================
# 5. ENDPOINT POLYCLINICS (CRUD + PAGINATION + FILTER + SORT + THROTTLE)
# ==========================================
@api.get("/polyclinics", response=List[PolyclinicOut], tags=["Polyclinics"])
@paginate(CustomPagination)
def list_polyclinics(
    request,
    search: Optional[str] = Query(None, description="Cari nama atau deskripsi poliklinik"),
    min_price: Optional[int] = Query(None, description="Filter tarif minimum"),
    max_price: Optional[int] = Query(None, description="Filter tarif maksimum"),
    doctor_id: Optional[int] = Query(None, description="Filter berdasarkan ID dokter"),
    sort: Optional[str] = Query("id", description="Urutkan: id, -id, name, -name, price, -price"),
):
    check_rate_limit(request, scope="polyclinics_list", limit=20, period=60)
    qs = Polyclinic.objects.select_related("doctor").all()

    if search:
        qs = qs.filter(Q(name__icontains=search) | Q(description__icontains=search))
    if min_price is not None:
        qs = qs.filter(price__gte=min_price)
    if max_price is not None:
        qs = qs.filter(price__lte=max_price)
    if doctor_id is not None:
        qs = qs.filter(doctor_id=doctor_id)

    allowed_sorts = {"id", "-id", "name", "-name", "price", "-price"}
    if sort in allowed_sorts:
        qs = qs.order_by(sort)
    else:
        qs = qs.order_by("id")

    return qs


@api.get("/polyclinics/{poli_id}", response=PolyclinicOut, tags=["Polyclinics"])
def get_polyclinic(request, poli_id: int):
    check_rate_limit(request, scope="polyclinics_detail", limit=30, period=60)
    return get_object_or_404(Polyclinic.objects.select_related("doctor"), pk=poli_id)


@api.post("/polyclinics", response={201: PolyclinicOut}, auth=jwt_auth, tags=["Polyclinics"])
def create_polyclinic(request, data: PolyclinicIn):
    doctor = get_object_or_404(User, pk=data.doctor_id) if data.doctor_id else request.auth
    poli = Polyclinic.objects.create(
        name=data.name,
        description=data.description or "-",
        price=data.price,
        doctor=doctor,
    )
    return 201, poli


@api.put("/polyclinics/{poli_id}", response=PolyclinicOut, auth=jwt_auth, tags=["Polyclinics"])
def update_polyclinic(request, poli_id: int, data: PolyclinicUpdateIn):
    poli = get_object_or_404(Polyclinic, pk=poli_id)
    if data.name is not None:
        poli.name = data.name
    if data.description is not None:
        poli.description = data.description
    if data.price is not None:
        poli.price = data.price
    if data.doctor_id is not None:
        poli.doctor = get_object_or_404(User, pk=data.doctor_id)
    poli.save()
    return poli


@api.delete("/polyclinics/{poli_id}", response=MessageOut, auth=jwt_auth, tags=["Polyclinics"])
def delete_polyclinic(request, poli_id: int):
    poli = get_object_or_404(Polyclinic, pk=poli_id)
    try:
        poli.delete()
    except Exception:
        raise HttpError(400, "Poliklinik tidak dapat dihapus karena masih memiliki antrean atau rekam medis terkait.")
    return {"message": f"Poliklinik '{poli.name}' berhasil dihapus."}


# ==========================================
# 6. ENDPOINT PATIENT QUEUES (PRIORITAS + FILTER + SORT + PAGINATION)
# ==========================================
@api.get("/queues", response=List[QueueOut], tags=["Patient Queues"])
@paginate(CustomPagination)
def list_queues(
    request,
    polyclinic_id: Optional[int] = Query(None, description="Filter berdasarkan ID poliklinik"),
    roles: Optional[str] = Query(None, description="Filter kategori layanan: vip, reg, bpj"),
    sort: Optional[str] = Query("priority", description="Urutkan: priority, id, -id, created_at, -created_at"),
):
    check_rate_limit(request, scope="queues_list", limit=20, period=60)
    qs = PatientQueue.objects.select_related("polyclinic_id", "user_id").annotate(
        priority_rank=Case(
            When(roles="vip", then=1),
            When(roles="reg", then=2),
            When(roles="bpj", then=3),
            default=4,
            output_field=IntegerField(),
        )
    )

    if polyclinic_id is not None:
        qs = qs.filter(polyclinic_id_id=polyclinic_id)
    if roles in {"vip", "reg", "bpj"}:
        qs = qs.filter(roles=roles)

    if sort == "priority":
        qs = qs.order_by("polyclinic_id_id", "priority_rank", "id")
    elif sort in {"id", "-id", "created_at", "-created_at"}:
        qs = qs.order_by(sort)
    else:
        qs = qs.order_by("id")

    return qs


@api.get("/my-queues", response=List[QueueOut], auth=jwt_auth, tags=["Patient Queues"])
@paginate(CustomPagination)
def my_queues(request):
    return PatientQueue.objects.select_related("polyclinic_id", "user_id").filter(user_id=request.auth).order_by("-id")


@api.post("/queues", response={201: QueueOut}, auth=jwt_auth, tags=["Patient Queues"])
def create_queue(request, data: QueueIn):
    if data.roles not in {"vip", "reg", "bpj"}:
        raise HttpError(400, "Kategori roles harus salah satu dari: 'vip', 'reg', atau 'bpj'.")

    poli = get_object_or_404(Polyclinic, pk=data.polyclinic_id)
    queue = PatientQueue.objects.create(
        polyclinic_id=poli,
        user_id=request.auth,
        roles=data.roles,
    )

    if data.keluhan:
        record = MedicalRecord.objects.create(
            name=f"Pemeriksaan - {request.auth.first_name or request.auth.username}",
            description=f"Keluhan awal via REST API pada {poli.name}",
            polyclinic_id=poli,
        )
        ConsultationNote.objects.create(
            record_id=record,
            patient_id=queue,
            comment=data.keluhan,
        )

    return 201, queue


@api.delete("/queues/{queue_id}", response=MessageOut, auth=jwt_auth, tags=["Patient Queues"])
def cancel_queue(request, queue_id: int):
    queue = get_object_or_404(PatientQueue, pk=queue_id)
    if queue.user_id != request.auth and not request.auth.is_staff:
        raise HttpError(403, "Anda tidak memiliki izin membatalkan antrean pasien lain.")
    queue.delete()
    return {"message": f"Antrean #Q-{queue_id} berhasil dibatalkan."}


# ==========================================
# 7. ENDPOINT MEDICAL RECORDS & CONSULTATION NOTES
# ==========================================
@api.get("/records", response=List[MedicalRecordOut], auth=jwt_auth, tags=["Medical Records"])
@paginate(CustomPagination)
def list_records(request, polyclinic_id: Optional[int] = Query(None)):
    qs = MedicalRecord.objects.select_related("polyclinic_id").order_by("-id")
    if polyclinic_id is not None:
        qs = qs.filter(polyclinic_id_id=polyclinic_id)
    return qs


@api.post("/records", response={201: MedicalRecordOut}, auth=jwt_auth, tags=["Medical Records"])
def create_record(request, data: MedicalRecordIn):
    poli = get_object_or_404(Polyclinic, pk=data.polyclinic_id)
    record = MedicalRecord.objects.create(
        name=data.name,
        description=data.description or "-",
        polyclinic_id=poli,
        video_url=data.video_url,
    )
    return 201, record


@api.post("/notes", response={201: ConsultationNoteOut}, auth=jwt_auth, tags=["Medical Records"])
def create_note(request, data: ConsultationNoteIn):
    record = get_object_or_404(MedicalRecord, pk=data.record_id)
    patient = get_object_or_404(PatientQueue, pk=data.patient_id)
    note = ConsultationNote.objects.create(
        record_id=record,
        patient_id=patient,
        comment=data.comment,
    )
    return 201, note