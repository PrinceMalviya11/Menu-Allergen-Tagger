from django.urls import path
from . import views

app_name = 'reports'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('reports/', views.final_report, name='final_report'),
    path('reports/download-tags/', views.download_tags_csv, name='download_tags'),
]
