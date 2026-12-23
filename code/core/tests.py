import json
from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import Client, TestCase

from .models import ConsultationNote, MedicalRecord, PatientQueue, Polyclinic


class SimpleClinicAPITestCase(TestCase):
    def setUp(self):
        # Bersihkan cache throttling sebelum setiap skenario tes dijalankan
        cache.clear()
        self.client = Client()

        # Buat akun dokter dan pasien awal untuk testing
        self.doctor = User.objects.create_user(
            username="dr_tester",
            email="dr@clinic.com",
            password="password123",
            first_name="Andi",
            last_name="Wijaya",
        )
        self.patient = User.objects.create_user(
            username="pasien_tester",
            email="pasien@clinic.com",
            password="password123",
            first_name="Rina",
            last_name="Sari",
        )

        # Buat 3 poliklinik dengan tarif berbeda untuk menguji filter, sort, & pagination
        self.poli_umum = Polyclinic.objects.create(
            name="Poli Umum",
            description="Pemeriksaan kesehatan umum",
            price=50000,
            doctor=self.doctor,
        )
        self.poli_gigi = Polyclinic.objects.create(
            name="Poli Gigi",
            description="Perawatan dan pemeriksaan gigi",
            price=120000,
            doctor=self.doctor,
        )
        self.poli_mata = Polyclinic.objects.create(
            name="Poli Mata",
            description="Pemeriksaan kesehatan mata",
            price=180000,
            doctor=self.doctor,
        )

    def _get_token(self, username="pasien_tester", password="password123"):
        res = self.client.post(
            "/api/v1/auth/login",
            data=json.dumps({"username": username, "password": password}),
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 200)
        return res.json()["access_token"]

    # 1. Uji Register, Login JWT, & Proteksi Endpoint (/auth/me)
    def test_auth_register_login_and_me(self):
        # Register akun baru
        reg_res = self.client.post(
            "/api/v1/auth/register",
            data=json.dumps({
                "username": "pasien_baru_test",
                "email": "baru@clinic.com",
                "password": "secret123",
                "first_name": "Budi",
                "last_name": "Santoso",
            }),
            content_type="application/json",
        )
        self.assertEqual(reg_res.status_code, 201)
        token = reg_res.json()["access_token"]

        # Akses /auth/me TANPA token harus ditolak (401)
        unauth_res = self.client.get("/api/v1/auth/me")
        self.assertEqual(unauth_res.status_code, 401)

        # Akses /auth/me DENGAN Bearer Token harus berhasil (200)
        me_res = self.client.get(
            "/api/v1/auth/me",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )
        self.assertEqual(me_res.status_code, 200)
        self.assertEqual(me_res.json()["username"], "pasien_baru_test")

    # 2. Uji CRUD Poliklinik (POST, GET, PUT, DELETE) dengan JWT
    def test_polyclinic_crud_with_jwt(self):
        token = self._get_token("dr_tester", "password123")
        auth_header = {"HTTP_AUTHORIZATION": f"Bearer {token}"}

        # CREATE (POST)
        create_res = self.client.post(
            "/api/v1/polyclinics",
            data=json.dumps({
                "name": "Poli Jantung",
                "description": "Spesialis jantung dan pembuluh darah",
                "price": 250000,
                "doctor_id": self.doctor.id,
            }),
            content_type="application/json",
            **auth_header,
        )
        self.assertEqual(create_res.status_code, 201)
        poli_id = create_res.json()["id"]

        # READ DETAIL (GET)
        get_res = self.client.get(f"/api/v1/polyclinics/{poli_id}")
        self.assertEqual(get_res.status_code, 200)
        self.assertEqual(get_res.json()["name"], "Poli Jantung")

        # UPDATE (PUT)
        put_res = self.client.put(
            f"/api/v1/polyclinics/{poli_id}",
            data=json.dumps({"price": 275000}),
            content_type="application/json",
            **auth_header,
        )
        self.assertEqual(put_res.status_code, 200)
        self.assertEqual(put_res.json()["price"], 275000)

        # DELETE
        del_res = self.client.delete(f"/api/v1/polyclinics/{poli_id}", **auth_header)
        self.assertEqual(del_res.status_code, 200)
        self.assertFalse(Polyclinic.objects.filter(pk=poli_id).exists())

    # 3. Uji Pagination, Filtering, & Sorting pada Poliklinik
    def test_polyclinic_pagination_filtering_sorting(self):
        # Filter min_price=100000, urutkan harga termahal (-price), per_page=1
        res = self.client.get("/api/v1/polyclinics?min_price=100000&sort=-price&page=1&per_page=1")
        self.assertEqual(res.status_code, 200)
        body = res.json()

        self.assertEqual(body["total"], 2)        # Poli Mata (180k) & Poli Gigi (120k)
        self.assertEqual(body["total_pages"], 2)
        self.assertEqual(len(body["items"]), 1)
        self.assertEqual(body["items"][0]["name"], "Poli Mata")

        # Filter search keyword
        search_res = self.client.get("/api/v1/polyclinics?search=gigi")
        self.assertEqual(search_res.status_code, 200)
        self.assertEqual(search_res.json()["total"], 1)
        self.assertEqual(search_res.json()["items"][0]["name"], "Poli Gigi")

    # 4. Uji Prioritas Antrean (VIP -> Reguler -> BPJS) & Filter Role
    def test_queue_priority_sorting_and_filtering(self):
        # Sengaja buat urutan masuk: BPJS dulu, lalu Reguler, terakhir VIP
        PatientQueue.objects.create(polyclinic_id=self.poli_umum, user_id=self.patient, roles="bpj")
        PatientQueue.objects.create(polyclinic_id=self.poli_umum, user_id=self.patient, roles="reg")
        PatientQueue.objects.create(polyclinic_id=self.poli_umum, user_id=self.patient, roles="vip")

        res = self.client.get(f"/api/v1/queues?polyclinic_id={self.poli_umum.id}&sort=priority")
        self.assertEqual(res.status_code, 200)
        roles_order = [item["roles"] for item in res.json()["items"]]
        self.assertEqual(roles_order, ["vip", "reg", "bpj"])

        # Uji filter hanya VIP
        vip_res = self.client.get("/api/v1/queues?roles=vip")
        self.assertEqual(vip_res.status_code, 200)
        self.assertEqual(vip_res.json()["total"], 1)

    # 5. Uji Ambil Antrean + Auto Rekam Medis & Cancel Antrean
    def test_create_and_cancel_queue_with_keluhan(self):
        token = self._get_token()
        auth_header = {"HTTP_AUTHORIZATION": f"Bearer {token}"}

        res = self.client.post(
            "/api/v1/queues",
            data=json.dumps({
                "polyclinic_id": self.poli_gigi.id,
                "roles": "vip",
                "keluhan": "Gigi geraham terasa ngilu sejak kemarin",
            }),
            content_type="application/json",
            **auth_header,
        )
        self.assertEqual(res.status_code, 201)
        queue_id = res.json()["id"]

        # Pastikan MedicalRecord & ConsultationNote otomatis tercipta
        self.assertEqual(MedicalRecord.objects.count(), 1)
        self.assertEqual(ConsultationNote.objects.count(), 1)

        # Uji endpoint /my-queues
        my_res = self.client.get("/api/v1/my-queues", **auth_header)
        self.assertEqual(my_res.status_code, 200)
        self.assertEqual(my_res.json()["total"], 1)

        # Batalkan antrean sendiri
        del_res = self.client.delete(f"/api/v1/queues/{queue_id}", **auth_header)
        self.assertEqual(del_res.status_code, 200)

    # 6. Uji Pembuatan Medical Record & Consultation Note via API
    def test_medical_records_and_notes_api(self):
        token = self._get_token("dr_tester", "password123")
        auth_header = {"HTTP_AUTHORIZATION": f"Bearer {token}"}
        queue = PatientQueue.objects.create(
            polyclinic_id=self.poli_umum, user_id=self.patient, roles="reg"
        )

        rec_res = self.client.post(
            "/api/v1/records",
            data=json.dumps({
                "name": "Pemeriksaan Tekanan Darah",
                "description": "Tensi 120/80 mmHg normal",
                "polyclinic_id": self.poli_umum.id,
            }),
            content_type="application/json",
            **auth_header,
        )
        self.assertEqual(rec_res.status_code, 201)
        record_id = rec_res.json()["id"]

        note_res = self.client.post(
            "/api/v1/notes",
            data=json.dumps({
                "record_id": record_id,
                "patient_id": queue.id,
                "comment": "Disarankan istirahat cukup dan minum vitamin.",
            }),
            content_type="application/json",
            **auth_header,
        )
        self.assertEqual(note_res.status_code, 201)

    # 7. Uji Throttling / Rate Limiting (Maksimal 20 request/menit -> ke-21 harus 429)
    def test_polyclinics_throttling_limit(self):
        for _ in range(20):
            res = self.client.get("/api/v1/polyclinics")
            self.assertEqual(res.status_code, 200)

        # Request ke-21 harus diblokir dengan HTTP 429 Too Many Requests
        blocked_res = self.client.get("/api/v1/polyclinics")
        self.assertEqual(blocked_res.status_code, 429)