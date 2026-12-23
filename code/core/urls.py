from django.urls import path
from . import views

urlpatterns = [
    # Halaman HTML Visual
    path('', views.core, name='home'),
    path('core/', views.core, name='core'),
    path('antrean/', views.daftar_antrean, name='daftar_antrean'),
    path('statistik/', views.statistik, name='statistik'),
    path('statistik-api/', views.statistik_from_api, name='statistik_api'),

    # Endpoint Query Dasar (CRUD)
    path('insert-user/', views.insert_user, name='insert_user'),
    path('insert-polyclinic/', views.insert_polyclinic, name='insert_polyclinic'),
    path('users/', views.user_list, name='user_list'),
    path('users/<int:pk>/', views.user_detail, name='user_detail'),
    path('search-user/', views.search_user, name='search_user'),

    # Endpoint Query Relasional
    path('all-polyclinics/', views.allPolyclinics, name='all_polyclinics'),
    path('doctor-polyclinics/', views.doctorPolyclinics, name='doctor_polyclinics'),

    # Endpoint Statistik & Agregasi
    path('polyclinic-stat/', views.polyclinicStat, name='polyclinic_stat'),
    path('user-stats/', views.userStatistics, name='user_stats'),
]