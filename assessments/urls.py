
from django.urls import path
from . import views


urlpatterns = [
    path('start-test/', views.start_test, name='start_test'),

    path(
        'test/<int:attempt_id>/',
        views.take_test,
        name='take_test'
    ),

    path(
        'submit/<int:attempt_id>/',
        views.submit_test,
        name='submit_test'
    ),

    path(
        'result/<int:attempt_id>/',
        views.view_result,
        name='view_result'
    ),
]
