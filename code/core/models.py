from django.db import models
from django.contrib.auth.models import User

class Polyclinic(models.Model):
    name = models.CharField("Nama Poliklinik", max_length=100)
    description = models.TextField("Deskripsi Layanan", default='-')
    price = models.IntegerField("Tarif Konsultasi", default=50000)
    image = models.ImageField("Foto Poli", blank=True, null=True)
    doctor = models.ForeignKey(User, verbose_name="Dokter Penanggung Jawab", on_delete=models.RESTRICT)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Poliklinik"
        verbose_name_plural = "Daftar Poliklinik"

    def __str__(self) -> str:
        return f"{self.name} (Rp {self.price})"

PATIENT_STATUS = [('reg', "Pasien Reguler"), ('bpj', "Pasien BPJS"), ('vip', "Pasien VIP")]

class PatientQueue(models.Model):
    polyclinic_id = models.ForeignKey(Polyclinic, verbose_name="Poliklinik", on_delete=models.RESTRICT)
    user_id = models.ForeignKey(User, verbose_name="Pasien", on_delete=models.RESTRICT)
    roles = models.CharField("Kategori Pasien", max_length=3, choices=PATIENT_STATUS, default='reg')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Antrean Pasien"
        verbose_name_plural = "Antrean Pasien"

    def __str__(self) -> str:
        return f"{self.polyclinic_id.name} - {self.user_id.username}"

class MedicalRecord(models.Model):
    name = models.CharField("Judul Rekam Medis / Tindakan", max_length=200)
    description = models.TextField("Catatan Diagnosis & Resep", default='-')
    video_url = models.CharField("Tautan Video Edukasi/Rontgen", max_length=200, null=True, blank=True)
    file_attachment = models.FileField("Lampiran Hasil Lab", null=True, blank=True)
    polyclinic_id = models.ForeignKey(Polyclinic, verbose_name="Poliklinik", on_delete=models.RESTRICT)
    parent_id = models.ForeignKey("self", verbose_name="Riwayat Sebelumnya", on_delete=models.RESTRICT, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Rekam Medis"
        verbose_name_plural = "Rekam Medis"

    def __str__(self) -> str:
        return f"[{self.polyclinic_id.name}] {self.name}"

class ConsultationNote(models.Model):
    record_id = models.ForeignKey(MedicalRecord, verbose_name="Rekam Medis", on_delete=models.CASCADE)
    patient_id = models.ForeignKey(PatientQueue, verbose_name="Pasien", on_delete=models.CASCADE)
    comment = models.TextField("Catatan / Keluhan Pasien")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Catatan Konsultasi"
        verbose_name_plural = "Catatan Konsultasi"

    def __str__(self) -> str:
        return f"Keluhan: {self.record_id.name} - {self.patient_id.user_id.username}"