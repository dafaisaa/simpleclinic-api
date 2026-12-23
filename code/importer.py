import os
import sys
import csv

sys.path.append(os.path.abspath(os.path.join(__file__, *[os.pardir] * 3)))
os.environ['DJANGO_SETTINGS_MODULE'] = 'simpleclinic.settings'

import django
django.setup()

from django.contrib.auth.models import User
from core.models import Polyclinic, PatientQueue, MedicalRecord, ConsultationNote

print("Memulai proses import data E-Klinik...")

# 1. Import Data User (Dokter & Pasien)
with open('./csv_data/user-data.csv', newline='', encoding='utf-8') as csvfile:
    reader = csv.DictReader(csvfile)
    for num, row in enumerate(reader):
        if not User.objects.filter(username=row['username']).exists():
            User.objects.create_user(
                id=num + 2,
                username=row['username'],
                password=row['password'],
                email=row['email'],
                first_name=row['first_name'],
                last_name=row['last_name']
            )

# 2. Import Data Poliklinik
with open('./csv_data/polyclinic-data.csv', newline='', encoding='utf-8') as csvfile:
    reader = csv.DictReader(csvfile)
    for num, row in enumerate(reader):
        if not Polyclinic.objects.filter(pk=num + 1).exists():
            Polyclinic.objects.create(
                id=num + 1,
                name=row['name'],
                description=row['description'],
                price=int(row['price']),
                doctor=User.objects.get(pk=int(row['doctor']))
            )

# 3. Import Data Antrean Pasien
with open('./csv_data/queue-data.csv', newline='', encoding='utf-8') as csvfile:
    reader = csv.DictReader(csvfile)
    for num, row in enumerate(reader):
        if not PatientQueue.objects.filter(pk=num + 1).exists():
            PatientQueue.objects.create(
                id=num + 1,
                polyclinic_id=Polyclinic.objects.get(pk=int(row['polyclinic_id'])),
                user_id=User.objects.get(pk=int(row['user_id'])),
                roles=row['roles']
            )

# 4. Buat Contoh Rekam Medis & Catatan Konsultasi Otomatis
if not MedicalRecord.objects.exists():
    rec1 = MedicalRecord.objects.create(
        name="Pemeriksaan Demam & Flu",
        description="Pasien mengalami demam 38C, diberikan resep Paracetamol 500mg.",
        polyclinic_id=Polyclinic.objects.get(pk=1)
    )
    rec2 = MedicalRecord.objects.create(
        name="Scaling Karang Gigi",
        description="Pembersihan karang gigi rahang atas dan bawah.",
        polyclinic_id=Polyclinic.objects.get(pk=2)
    )
    ConsultationNote.objects.create(
        record_id=rec1,
        patient_id=PatientQueue.objects.get(pk=1),
        comment="Sudah minum obat, demam mulai turun dokter."
    )

print("Import data E-Klinik selesai dengan sukses!")

# 5. Sinkronkan Sequence Auto-Increment PostgreSQL
from django.core.management.color import no_style
from django.db import connection

sequence_sql = connection.ops.sequence_reset_sql(
    no_style(), 
    [User, Polyclinic, PatientQueue, MedicalRecord, ConsultationNote]
)
with connection.cursor() as cursor:
    for sql in sequence_sql:
        cursor.execute(sql)

print("Sequence ID PostgreSQL berhasil disinkronkan!")