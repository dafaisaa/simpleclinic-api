from django.contrib import admin
from .models import Polyclinic, PatientQueue, MedicalRecord, ConsultationNote

admin.site.register(Polyclinic)
admin.site.register(PatientQueue)
admin.site.register(MedicalRecord)
admin.site.register(ConsultationNote)