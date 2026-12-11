from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('restaurants/', include('restaurants.urls')),
    path('dishes/', include('dishes.urls')),
    path('tagging/', include('tagging.urls')),
    path('reviews/', include('reviews.urls')),
    path('', include('reports.urls')),
]
