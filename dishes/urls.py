from django.urls import path
from . import views

app_name = 'dishes'

urlpatterns = [
    path('', views.dish_list, name='list'),
    path('add/', views.dish_create, name='create'),
    path('<int:pk>/', views.dish_detail, name='detail'),
    path('<int:pk>/edit/', views.dish_edit, name='edit'),
    path('<int:pk>/delete/', views.dish_delete, name='delete'),
]
