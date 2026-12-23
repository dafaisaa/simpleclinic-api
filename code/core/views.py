from django.shortcuts import render, redirect
from django.http import HttpResponse, JsonResponse
from django.core import serializers
from django.contrib.auth.models import User
from django.db.models import Max, Min, Avg, Count, Case, When, IntegerField
from .models import Polyclinic, PatientQueue, MedicalRecord, ConsultationNote
from datetime import datetime, timedelta
from django.utils import timezone
from django.contrib.auth import authenticate, login, logout
from django.shortcuts import render, redirect

# --- HALAMAN DASHBOARD VISUAL (HTML) ---
def core(request):
    return render(request, "core/home.html")

def statistik(request):
    context = {
        'total_users': User.objects.count(),
        'total_polyclinics': Polyclinic.objects.count(),
        'total_records': MedicalRecord.objects.count(),
        'total_notes': ConsultationNote.objects.count(),
    }
    return render(request, "core/statistik.html", context)

def statistik_from_api(request):
    return render(request, "core/statistik_from_api.html")

# --- BAGIAN 1: QUERY DASAR ORM (CRUD) ---
def insert_user(request):
    user, created = User.objects.get_or_create(
        username="pasien_baru",
        defaults={
            "email": "pasienbaru@kliniksehat.com",
            "first_name": "Bambang",
            "last_name": "Pamungkas"
        }
    )
    if created:
        user.set_password("password123")
        user.save()

    return JsonResponse({
        "message": "Pasien berhasil ditambahkan" if created else "Pasien sudah terdaftar",
        "id": user.id,
        "username": user.username,
        "email": user.email
    })

def insert_polyclinic(request):
    doctor = User.objects.filter(username__startswith="dr_").first() or User.objects.first()
    poli, created = Polyclinic.objects.get_or_create(
        name="Poli Jantung",
        defaults={
            "description": "Layanan pemeriksaan EKG dan konsultasi kardiologi",
            "price": 250000,
            "doctor": doctor
        }
    )
    return JsonResponse({
        "message": "Poliklinik berhasil ditambahkan" if created else "Poliklinik sudah ada",
        "id": poli.id,
        "name": poli.name,
        "price": poli.price,
        "doctor": doctor.username
    })

def user_list(request):
    users = User.objects.all().values("id", "username", "email", "first_name", "last_name")
    return JsonResponse(list(users), safe=False)

def user_detail(request, pk):
    try:
        user = User.objects.get(pk=pk)
        return JsonResponse({
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "fullname": f"{user.first_name} {user.last_name}"
        })
    except User.DoesNotExist:
        return JsonResponse({"error": "User tidak ditemukan"}, status=404)

def search_user(request):
    q = request.GET.get("q", "")
    users = User.objects.filter(username__icontains=q).values("id", "username", "email")
    return JsonResponse(list(users), safe=False)

# --- BAGIAN 2: QUERY RELASIONAL ORM ---
def allPolyclinics(request):
    all_poli = Polyclinic.objects.select_related('doctor').all()
    result = []
    for poli in all_poli:
        record = {
            'id': poli.id,
            'name': poli.name,
            'description': poli.description,
            'price': poli.price,
            'doctor': {
                'id': poli.doctor.id,
                'username': poli.doctor.username,
                'email': poli.doctor.email,
                'fullname': f"{poli.doctor.first_name} {poli.doctor.last_name}"
            }
        }
        result.append(record)
    return JsonResponse(result, safe=False)

def doctorPolyclinics(request):
    doctor = User.objects.filter(pk=2).first() or User.objects.first()
    polyclinics = Polyclinic.objects.filter(doctor=doctor.id)
    poli_data = []
    for poli in polyclinics:
        poli_data.append({
            'id': poli.id,
            'name': poli.name,
            'description': poli.description,
            'price': poli.price
        })
    result = {
        'id': doctor.id,
        'username': doctor.username,
        'email': doctor.email,
        'fullname': f"{doctor.first_name} {doctor.last_name}",
        'polyclinics': poli_data
    }
    return JsonResponse(result, safe=False)

# --- BAGIAN 3: AGREGASI & STATISTIK ORM (UNTUK PROFILING SILK) ---
def polyclinicStat(request):
    polyclinics = Polyclinic.objects.all()
    stats = polyclinics.aggregate(
        max_price=Max('price'),
        min_price=Min('price'),
        avg_price=Avg('price')
    )
    cheapest = Polyclinic.objects.filter(price=stats['min_price'])
    expensive = Polyclinic.objects.filter(price=stats['max_price'])

    popular = (
        Polyclinic.objects
        .annotate(patient_count=Count('patientqueue'))
        .order_by('-patient_count')[:5]
    )
    unpopular = (
        Polyclinic.objects
        .annotate(patient_count=Count('patientqueue'))
        .order_by('patient_count')[:5]
    )

    result = {
        'polyclinic_count': polyclinics.count(),
        'stats': stats,
        'cheapest': serializers.serialize('python', cheapest),
        'expensive': serializers.serialize('python', expensive),
        'popular': serializers.serialize('python', popular),
        'unpopular': serializers.serialize('python', unpopular),
    }
    return JsonResponse(result, safe=False)

def userStatistics(request):
    non_admin_users = User.objects.filter(is_staff=False, is_superuser=False)
    total_non_admin_users = non_admin_users.count()

    doctors_with_poli = User.objects.filter(polyclinic__isnull=False).distinct()
    total_doctors_with_poli = doctors_with_poli.count()

    users_without_poli = non_admin_users.exclude(
        id__in=doctors_with_poli.values_list('id', flat=True)
    )
    total_users_without_poli = users_without_poli.count()

    avg_queues_per_patient = (
        PatientQueue.objects.values('user_id')
        .annotate(total=Count('polyclinic_id'))
        .aggregate(avg_poli=Avg('total'))['avg_poli'] or 0
    )

    top_patient = (
        PatientQueue.objects.values('user_id')
        .annotate(total=Count('polyclinic_id'))
        .order_by('-total')
        .first()
    )

    top_patient_data = {}
    if top_patient:
        top_user_instance = User.objects.get(id=top_patient['user_id'])
        top_patient_data = {
            "id": top_user_instance.id,
            "username": top_user_instance.username,
            "email": top_user_instance.email,
            "total_visits": top_patient['total']
        }

    users_no_visits = non_admin_users.exclude(
        id__in=PatientQueue.objects.values_list('user_id', flat=True)
    )

    result = {
        "total_non_admin_users": total_non_admin_users,
        "total_doctors_with_polyclinic": total_doctors_with_poli,
        "total_regular_patients": total_users_without_poli,
        "average_visits_per_patient": avg_queues_per_patient,
        "top_patient": top_patient_data,
        "users_without_visits": list(users_no_visits.values('id', 'username', 'email')),
    }
    return JsonResponse(result, safe=False)

# --- HALAMAN PORTAL PASIEN: AMBIL ANTREAN & PERIKSA ---
# --- HALAMAN PORTAL PASIEN: LOGIN, AMBIL ANTREAN, & ESTIMASI JAM PANGGIL ---
# --- HALAMAN PORTAL PASIEN: LOGIN, AMBIL ANTREAN, & ESTIMASI JAM REAL-TIME (WIB) ---
def daftar_antrean(request):
    pesan_sukses = None
    pesan_error = None
    tiket_terbaru = None

    if request.method == "POST":
        action = request.POST.get("action")

        # 1. AKSI LOGOUT PASIEN
        if action == "logout":
            logout(request)
            return redirect("daftar_antrean")

        # 2. AKSI LOGIN PASIEN LAMA
        elif action == "login":
            uname = request.POST.get("username", "").strip()
            pwd = request.POST.get("password", "").strip()
            user = authenticate(request, username=uname, password=pwd)
            if user is not None:
                login(request, user)
                return redirect("daftar_antrean")
            else:
                pesan_error = "Username atau password salah. Gunakan akun CSV (contoh: pasien_rina / 12345) atau daftar akun baru."

        # 3. AKSI REGISTRASI AKUN PASIEN BARU
        elif action == "register":
            uname = request.POST.get("username", "").strip()
            fullname = request.POST.get("fullname", "").strip()
            email = request.POST.get("email", "").strip()
            pwd = request.POST.get("password", "").strip()

            if User.objects.filter(username=uname).exists():
                pesan_error = f"Username '{uname}' sudah terdaftar. Silakan gunakan tab Login."
            elif uname and pwd:
                pecah = fullname.split(" ", 1)
                first_name = pecah[0] if pecah else uname
                last_name = pecah[1] if len(pecah) > 1 else ""
                user_baru = User.objects.create_user(
                    username=uname,
                    email=email or f"{uname}@pasien.com",
                    password=pwd,
                    first_name=first_name,
                    last_name=last_name,
                )
                login(request, user_baru)
                return redirect("daftar_antrean")

        # 4. AKSI AMBIL ANTREAN (KHUSUS PASIEN YANG SUDAH LOGIN)
        elif action == "ambil_antrean" and request.user.is_authenticated:
            poli_id = request.POST.get("polyclinic_id")
            kategori_role = request.POST.get("roles", "reg")
            keluhan = request.POST.get("keluhan", "").strip()

            if poli_id:
                poli_obj = Polyclinic.objects.get(pk=int(poli_id))
                antrean_baru = PatientQueue.objects.create(
                    polyclinic_id=poli_obj,
                    user_id=request.user,
                    roles=kategori_role
                )

                if keluhan:
                    rekam = MedicalRecord.objects.create(
                        name=f"Pemeriksaan - {request.user.first_name or request.user.username}",
                        description=f"Keluhan awal pasien di {poli_obj.name}",
                        polyclinic_id=poli_obj
                    )
                    ConsultationNote.objects.create(
                        record_id=rekam,
                        patient_id=antrean_baru,
                        comment=keluhan
                    )

                pesan_sukses = f"Berhasil mengambil antrean di {poli_obj.name}!"
                request.session["last_ticket_id"] = antrean_baru.id
                return redirect("daftar_antrean")

    # Hitung Estimasi Jam Panggil Real-Time (WIB) berdasarkan waktu daftar (created_at)
    # Setiap pasien membutuhkan durasi periksa 15 menit.
    # Jika poli sedang kosong saat pasien mendaftar, pasien dipanggil 5 menit setelah mendaftar.
    # Jika poli masih melayani pasien sebelumnya, jadwal panggil otomatis mengantre +15 menit dari pasien sebelumnya.
    # Urutkan antrean per Poliklinik berdasarkan PRIORITAS ROLE (1: VIP, 2: Reguler, 3: BPJS), lalu berdasarkan waktu daftar (id)
    all_queues = (
        PatientQueue.objects
        .select_related("polyclinic_id", "user_id", "polyclinic_id__doctor")
        .annotate(
            priority_rank=Case(
                When(roles="vip", then=1),
                When(roles="reg", then=2),
                When(roles="bpj", then=3),
                default=4,
                output_field=IntegerField(),
            )
        )
        .order_by("polyclinic_id", "priority_rank", "id")
    )

    poli_counter = {}
    poli_last_finish = {}
    queue_with_eta = []
    last_ticket_id = request.session.pop("last_ticket_id", None)

    for q in all_queues:
        pid = q.polyclinic_id.id
        poli_counter[pid] = poli_counter.get(pid, 0) + 1
        urutan = poli_counter[pid]

        waktu_daftar = timezone.localtime(q.created_at)
        # Jeda persiapan: VIP hanya 2 menit (Fast-Track), Reguler/BPJS 5 menit
        jeda_awal = 2 if q.roles == "vip" else 5
        # Durasi periksa: VIP lebih leluasa (20 menit), Reguler/BPJS 15 menit
        durasi_periksa = 20 if q.roles == "vip" else 15

        if pid not in poli_last_finish or waktu_daftar > poli_last_finish[pid]:
            eta_dt = waktu_daftar + timedelta(minutes=jeda_awal)
        else:
            eta_dt = poli_last_finish[pid]

        poli_last_finish[pid] = eta_dt + timedelta(minutes=durasi_periksa)
        eta_time_str = eta_dt.strftime("%H:%M WIB")

        # Hitung tarif sesuai kategori layanan (Role)
        tarif_dasar = q.polyclinic_id.price
        if q.roles == "bpj":
            biaya_str = "Rp 0 (Ditanggung BPJS)"
        elif q.roles == "vip":
            biaya_str = f"Rp {tarif_dasar + 50000:,}".replace(",", ".") + " (Fast-Track VIP)"
        else:
            biaya_str = f"Rp {tarif_dasar:,}".replace(",", ".") + " (Mandiri)"

        item_data = {
            "id": q.id,
            "nomor_tiket": f"Q-{q.id}",
            "user_first_name": q.user_id.first_name or q.user_id.username,
            "username": q.user_id.username,
            "poli_name": q.polyclinic_id.name,
            "poliklinik": q.polyclinic_id.name,
            "doctor_name": f"{q.polyclinic_id.doctor.first_name} {q.polyclinic_id.doctor.last_name}",
            "dokter": f"{q.polyclinic_id.doctor.first_name} {q.polyclinic_id.doctor.last_name}",
            "roles": q.roles,
            "kategori": f"{q.get_roles_display()} • {biaya_str}",
            "biaya_str": biaya_str,
            "urutan_poli": urutan,
            "waktu_daftar": waktu_daftar.strftime("%H:%M WIB"),
            "estimasi_jam": eta_time_str,
            "is_mine": request.user.is_authenticated and q.user_id.id == request.user.id
        }
        queue_with_eta.append(item_data)

        if last_ticket_id and q.id == last_ticket_id:
            tiket_terbaru = item_data

    # Urutkan tampilan tabel monitor berdasarkan Urutan Panggilan Prioritas
    queue_with_eta.sort(key=lambda x: (x["poli_name"], x["urutan_poli"]))
    my_queues = [item for item in queue_with_eta if item["is_mine"]]

    context = {
        "polyclinics": Polyclinic.objects.select_related("doctor").all(),
        "queues": queue_with_eta,
        "my_queues": my_queues,
        "pesan_sukses": pesan_sukses,
        "pesan_error": pesan_error,
        "tiket_terbaru": tiket_terbaru,
    }
    return render(request, "core/antrean.html", context)