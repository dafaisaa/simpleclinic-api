from datetime import datetime
from typing import Optional
from ninja import Schema


# --- AUTH & USER SCHEMAS ---
class RegisterIn(Schema):
    username: str
    email: str
    password: str
    first_name: Optional[str] = ""
    last_name: Optional[str] = ""


class LoginIn(Schema):
    username: str
    password: str


class UserOut(Schema):
    id: int
    username: str
    email: str
    first_name: str
    last_name: str


class TokenOut(Schema):
    access_token: str
    token_type: str = "Bearer"
    user: UserOut


# --- POLYCLINIC SCHEMAS ---
class PolyclinicIn(Schema):
    name: str
    description: Optional[str] = "-"
    price: int = 50000
    doctor_id: Optional[int] = None


class PolyclinicUpdateIn(Schema):
    name: Optional[str] = None
    description: Optional[str] = None
    price: Optional[int] = None
    doctor_id: Optional[int] = None


class PolyclinicOut(Schema):
    id: int
    name: str
    description: str
    price: int
    doctor_id: int
    doctor_name: str

    @staticmethod
    def resolve_doctor_name(obj):
        full = f"{obj.doctor.first_name} {obj.doctor.last_name}".strip()
        return full if full else obj.doctor.username


# --- PATIENT QUEUE SCHEMAS ---
class QueueIn(Schema):
    polyclinic_id: int
    roles: str = "reg"
    keluhan: Optional[str] = None


class QueueOut(Schema):
    id: int
    polyclinic_id: int
    polyclinic_name: str
    user_id: int
    patient_name: str
    roles: str
    role_display: str
    created_at: datetime

    @staticmethod
    def resolve_polyclinic_id(obj):
        return obj.polyclinic_id_id

    @staticmethod
    def resolve_polyclinic_name(obj):
        return obj.polyclinic_id.name

    @staticmethod
    def resolve_user_id(obj):
        return obj.user_id_id

    @staticmethod
    def resolve_patient_name(obj):
        full = f"{obj.user_id.first_name} {obj.user_id.last_name}".strip()
        return full if full else obj.user_id.username

    @staticmethod
    def resolve_role_display(obj):
        return obj.get_roles_display()


# --- MEDICAL RECORD & CONSULTATION NOTE SCHEMAS ---
class MedicalRecordIn(Schema):
    name: str
    description: Optional[str] = "-"
    polyclinic_id: int
    video_url: Optional[str] = None


class MedicalRecordOut(Schema):
    id: int
    name: str
    description: str
    polyclinic_id: int
    polyclinic_name: str
    created_at: datetime

    @staticmethod
    def resolve_polyclinic_id(obj):
        return obj.polyclinic_id_id

    @staticmethod
    def resolve_polyclinic_name(obj):
        return obj.polyclinic_id.name


class ConsultationNoteIn(Schema):
    record_id: int
    patient_id: int
    comment: str


class ConsultationNoteOut(Schema):
    id: int
    record_id: int
    patient_id: int
    patient_username: str
    comment: str
    created_at: datetime

    @staticmethod
    def resolve_record_id(obj):
        return obj.record_id_id

    @staticmethod
    def resolve_patient_id(obj):
        return obj.patient_id_id

    @staticmethod
    def resolve_patient_username(obj):
        return obj.patient_id.user_id.username


class MessageOut(Schema):
    message: str