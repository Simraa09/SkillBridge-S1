from django.urls import path
from . import views


urlpatterns = [
    path('start-test/', views.start_test, name='start_test'),
]