from django.contrib.auth.models import User
from core.models import PatientQueue, Polyclinic

# 1. Buat akun Superuser jika belum ada
if not User.objects.filter(username="admin").exists():
    User.objects.create_superuser("admin", "admin@simpleclinic.com", "admin12345")

# 2. Buat akun Dokter & Pasien uji
dr_andi, created = User.objects.get_or_create(
    username="dr_andi",
    defaults={"email": "andi@clinic.com", "first_name": "Dr. Andi", "last_name": "Pratama"},
)
if created:
    dr_andi.set_password("12345")
    dr_andi.save()

dr_siti, created = User.objects.get_or_create(
    username="dr_siti",
    defaults={"email": "siti@clinic.com", "first_name": "Dr. Siti", "last_name": "Rahma"},
)
if created:
    dr_siti.set_password("12345")
    dr_siti.save()

pasien_rina, created = User.objects.get_or_create(
    username="pasien_rina",
    defaults={"email": "rina@gmail.com", "first_name": "Rina", "last_name": "Wati"},
)
if created:
    pasien_rina.set_password("12345")
    pasien_rina.save()

# 3. Buat 4 Poliklinik awal
polyclinics_data = [
    ("Poli Umum", "Layanan pemeriksaan kesehatan umum", 50000, dr_andi),
    ("Poli Gigi", "Layanan pemeriksaan kesehatan gigi pembersihan karang dan tambal gigi", 120000, dr_siti),
    ("Poli Anak", "Layanan pemeriksaan kesehatan anak dan imunisasi", 100000, dr_siti),
    ("Poli Mata", "Layanan pemeriksaan refraksi mata dan kacamata medis", 150000, dr_andi),
]
for name, desc, price, doc in polyclinics_data:
    Polyclinic.objects.get_or_create(
        name=name,
        defaults={"description": desc, "price": price, "doctor": doc},
    )

# 4. Buat contoh antrean jika masih kosong (untuk bukti priority sorting VIP > Reguler > BPJS)
if PatientQueue.objects.count() == 0:
    poli_umum = Polyclinic.objects.get(name="Poli Umum")
    PatientQueue.objects.create(polyclinic_id=poli_umum, user_id=pasien_rina, roles="bpj")
    PatientQueue.objects.create(polyclinic_id=poli_umum, user_id=dr_siti, roles="reg")
    PatientQueue.objects.create(polyclinic_id=poli_umum, user_id=dr_andi, roles="vip")

print("Seed data SimpleClinic selesai!")