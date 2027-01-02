from django.urls import path
from . import views

urlpatterns = [
    # Student
    path('skills/', views.skill_selection, name='skill_selection'),
    path('skills/<int:domain_id>/tests/', views.domain_tests, name='domain_tests'),
    path('my-attempts/', views.my_attempts, name='my_attempts'),

    # Admin dashboard
    path('admin-dashboard/', views.admin_dashboard, name='admin_dashboard'),

    # Domains
    path('admin-dashboard/domains/', views.domain_list, name='domain_list'),
    path('admin-dashboard/domains/add/', views.domain_create, name='domain_create'),
    path('admin-dashboard/domains/<int:domain_id>/edit/', views.domain_edit, name='domain_edit'),
    path('admin-dashboard/domains/<int:domain_id>/toggle-status/', views.domain_toggle_status, name='domain_toggle_status'),

    # Questions
    path('admin-dashboard/questions/', views.question_list, name='question_list'),
    path('admin-dashboard/questions/bulk-upload/', views.question_bulk_upload, name='question_bulk_upload'),
    path('admin-dashboard/questions/add/', views.question_create, name='question_create'),
    path('admin-dashboard/questions/<int:question_id>/edit/', views.question_edit, name='question_edit'),
    path('admin-dashboard/questions/<int:question_id>/toggle-status/', views.question_toggle_status, name='question_toggle_status'),
    path('admin-dashboard/questions/<int:question_id>/delete/', views.question_delete, name='question_delete'),

    # Tests
    path('admin-dashboard/tests/', views.test_list, name='test_list'),
    path('admin-dashboard/tests/question-bank-counts/', views.question_bank_counts, name='question_bank_counts'),
    path('admin-dashboard/tests/add/', views.test_create, name='test_create'),
    path('admin-dashboard/tests/<int:test_id>/edit/', views.test_edit, name='test_edit'),
    path('admin-dashboard/tests/<int:test_id>/toggle-active/', views.test_toggle_active, name='test_toggle_active'),
    path('admin-dashboard/tests/<int:test_id>/toggle-visibility/', views.test_toggle_visibility, name='test_toggle_visibility'),

    # Students and attempts
    path('admin-dashboard/students/', views.student_list, name='student_list'),
    path('admin-dashboard/attempts/', views.attempt_list, name='attempt_list'),
    path('admin-dashboard/attempts/<int:attempt_id>/', views.attempt_detail, name='attempt_detail'),
]