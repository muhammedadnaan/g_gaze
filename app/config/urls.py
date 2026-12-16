from classroom.accounts import account
from django.urls import path
from django.contrib.auth import views as auth
from classroom import views
urlpatterns=[
    path('subject/<int:pk>/rename/',views.rename_subject,name='rename_subject'),
    path('class/<uuid:room_id>/edit/',views.edit_class,name='edit_class'),
    path('class/<uuid:room_id>/cancel/',views.cancel_class,name='cancel_class'),
    path('class-report/<uuid:room_id>/approve/<int:student_id>/',views.approve,name='approve'),path('subject/<int:pk>/delete/',views.delete_subject,name='delete_subject'),path('class-report/<uuid:room_id>/',views.session_report,name='session_report'),path('mail/<int:pk>/retry/',views.retry_email,name='retry_email'),path('meet/<uuid:room_id>/verify-face/',views.verify_student,name='verify_student'),path('',views.dashboard,name='dashboard'),path('login/',auth.LoginView.as_view(),name='login'),path('logout/',auth.LogoutView.as_view(),name='logout'),path('recover/',account,{'role':'reset'},name='recover'),path('register/<str:role>/',account,name='register'),path('semester/<int:number>/',views.semester,name='semester'),path('subject/<int:pk>/',views.subject,name='subject'),path('reports/<int:number>/',views.reports,name='reports'),path('reports/<int:number>/subject/<int:subject_id>/',views.reports,name='subject_reports'),path('meet/<uuid:room_id>/',views.meeting,name='meeting'),path('meet/<uuid:room_id>/state/',views.room_state,name='room_state'),path('meet/<uuid:room_id>/request/',views.request_join,name='request_join'),path('meet/<uuid:room_id>/decision/<int:student_id>/',views.decide,name='decide'),path('meet/<uuid:room_id>/<str:action>/',views.lifecycle,name='lifecycle')]
