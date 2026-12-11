from django.urls import path
from . import views

app_name = 'tagging'

urlpatterns = [
    path('upload/', views.upload_dataset, name='upload'),
    path('clear/', views.clear_dataset, name='clear'),
    path('process/', views.run_ai_tagging, name='process'),
    path('results/', views.tagging_results, name='results'),
]
