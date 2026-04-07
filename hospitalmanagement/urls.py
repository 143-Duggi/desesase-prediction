from django.contrib import admin
from django.urls import path, include
from hospital import views
from hospital.admin import admin_site


#-------------FOR ADMIN RELATED URLS
urlpatterns = [
    path('admin/', admin.site.urls),
    path('hospital-admin/', admin_site.urls),  # Custom admin with blockchain features
    path('',views.home_view,name=''),


    path('aboutus', views.aboutus_view),
    path('contactus', views.contactus_view),
    path('help-center', views.help_center_view, name='help-center'),
    path('help-chatbot', views.help_chatbot_api, name='help-chatbot'),
    path('emergency', views.emergency_center_view, name='emergency-center'),
    path('trigger-emergency', views.trigger_emergency, name='trigger-emergency'),
    path('api/emergency/status', views.emergency_status_api, name='emergency-status-api'),
    path('api/emergency/vitals-check', views.emergency_vitals_check_api, name='emergency-vitals-check-api'),


    path('adminclick', views.adminclick_view, name='adminclick'),
    path('doctorclick', views.doctorclick_view, name='doctorclick'),
    path('patientclick', views.patientclick_view, name='patientclick'),

    path('adminsignup', views.admin_signup_view),
    path('doctorsignup', views.doctor_signup_view,name='doctorsignup'),
    path('patientsignup', views.patient_signup_view),
    
    path('adminlogin', lambda request: views.login_with_2fa(request, 'admin'), name='adminlogin'),
    path('doctorlogin', lambda request: views.login_with_2fa(request, 'doctor'), name='doctorlogin'),
    path('patientlogin', lambda request: views.login_with_2fa(request, 'patient'), name='patientlogin'),
    path('setup-2fa', views.setup_2fa, name='setup-2fa'),


    path('afterlogin', views.afterlogin_view,name='afterlogin'),
    path('logout/', views.common_logout_view, name='logout'),


    path('admin-dashboard', views.admin_dashboard_view,name='admin-dashboard'),
    path('admin-predictive-analytics', views.admin_predictive_analytics_view, name='admin-predictive-analytics'),
    path('admin-doctor-performance', views.admin_doctor_performance_view, name='admin-doctor-performance'),
    path('admin-help-emergency', views.admin_help_emergency_view, name='admin-help-emergency'),

    path('admin-doctor', views.admin_doctor_view,name='admin-doctor'),
    path('admin-view-doctor', views.admin_view_doctor_view,name='admin-view-doctor'),
    path('delete-doctor-from-hospital/<int:pk>', views.delete_doctor_from_hospital_view,name='delete-doctor-from-hospital'),
    path('update-doctor/<int:pk>', views.update_doctor_view,name='update-doctor'),
    path('admin-add-doctor', views.admin_add_doctor_view,name='admin-add-doctor'),
    path('admin-approve-doctor', views.admin_approve_doctor_view,name='admin-approve-doctor'),
    path('approve-doctor/<int:pk>', views.approve_doctor_view,name='approve-doctor'),
    path('reject-doctor/<int:pk>', views.reject_doctor_view,name='reject-doctor'),
    path('admin-view-doctor-specialisation',views.admin_view_doctor_specialisation_view,name='admin-view-doctor-specialisation'),


    path('admin-patient', views.admin_patient_view,name='admin-patient'),
    path('admin-view-patient', views.admin_view_patient_view,name='admin-view-patient'),
    path('delete-patient-from-hospital/<int:pk>', views.delete_patient_from_hospital_view,name='delete-patient-from-hospital'),
    path('update-patient/<int:pk>', views.update_patient_view,name='update-patient'),
    path('admin-add-patient', views.admin_add_patient_view,name='admin-add-patient'),
    path('admin-book-bed', views.admin_book_bed_view,name='admin-book-bed'),
    path('admin-book-bed/', views.admin_book_bed_view),
    path('admin-approve-patient', views.admin_approve_patient_view,name='admin-approve-patient'),
    path('approve-patient/<int:pk>', views.approve_patient_view,name='approve-patient'),
    path('reject-patient/<int:pk>', views.reject_patient_view,name='reject-patient'),
    path('admin-discharge-patient', views.admin_discharge_patient_view,name='admin-discharge-patient'),
    path('discharge-patient/<int:pk>', views.discharge_patient_view,name='discharge-patient'),
    path('download-pdf/<int:pk>', views.download_pdf_view,name='download-pdf'),


    path('admin-appointment', views.admin_appointment_view,name='admin-appointment'),
    path('admin-view-appointment', views.admin_view_appointment_view,name='admin-view-appointment'),
    path('admin-add-appointment', views.admin_add_appointment_view,name='admin-add-appointment'),
    path('admin-approve-appointment', views.admin_approve_appointment_view,name='admin-approve-appointment'),
    path('approve-appointment/<int:pk>', views.approve_appointment_view,name='approve-appointment'),
    path('reject-appointment/<int:pk>', views.reject_appointment_view,name='reject-appointment'),
    
    # Blockchain and verification endpoints
    path('admin-blockchain', views.admin_blockchain_view, name='admin-blockchain'),
    path('admin-verify', views.admin_verify_view, name='admin-verify'),
    path('admin-retry-batch/<int:batch_id>/', views.admin_retry_batch_view, name='admin-retry-batch'),
    
    path('predict-disease', views.predict_disease_view, name='predict-disease'),
    path('api/vitals', views.get_vitals, name='get-vitals'),
    path('api/predict', views.make_prediction, name='make-prediction'),
    path('api/medical-assistant', views.medical_assistant_api, name='medical-assistant-api'),
    path('api/predictive-analytics', views.predictive_analytics_api, name='predictive-analytics-api'),
    path('api/explain/shap', views.explain_with_shap, name='explain-with-shap'),
    path('api/explain/lime', views.explain_with_lime, name='explain-with-lime'),
    path('medical-image-classification', views.medical_image_classification_view, name='medical-image-classification'),
    path('api/classify-medical-image', views.classify_medical_image_api, name='classify-medical-image-api'),
    path('bmi-calculator', views.bmi_calculator_view, name='bmi-calculator'),
]


#---------FOR DOCTOR RELATED URLS-------------------------------------
urlpatterns +=[
    path('doctor-dashboard', views.doctor_dashboard_view,name='doctor-dashboard'),
    path('search', views.search_view,name='search'),

    path('doctor-patient', views.doctor_patient_view,name='doctor-patient'),
    path('doctor-view-patient', views.doctor_view_patient_view,name='doctor-view-patient'),
    path('doctor-view-discharge-patient',views.doctor_view_discharge_patient_view,name='doctor-view-discharge-patient'),

    path('doctor-appointment', views.doctor_appointment_view,name='doctor-appointment'),
    path('doctor-view-appointment', views.doctor_view_appointment_view,name='doctor-view-appointment'),
    path('doctor-approve-appointment/<int:pk>', views.doctor_approve_appointment_view, name='doctor-approve-appointment'),
    path('doctor-complete-appointment/<int:pk>', views.complete_appointment_view, name='doctor-complete-appointment'),
    path('api/doctor/smart-prescription', views.smart_prescription_api, name='smart-prescription-api'),
    path('doctor-delete-appointment',views.doctor_delete_appointment_view,name='doctor-delete-appointment'),
    path('delete-appointment/<int:pk>', views.delete_appointment_view,name='delete-appointment'),
]




#---------FOR PATIENT RELATED URLS-------------------------------------
urlpatterns +=[

    path('patient-dashboard', views.patient_dashboard_view,name='patient-dashboard'),
    path('patient-download-report', views.download_patient_medical_report_view, name='patient-download-report'),
    path('patient-download-prescription/<int:pk>', views.download_patient_prescription_view, name='patient-download-prescription'),
    path('patient-appointment', views.patient_appointment_view,name='patient-appointment'),
    path('patient-book-appointment', views.patient_book_appointment_view,name='patient-book-appointment'),
    path('patient-view-appointment', views.patient_view_appointment_view,name='patient-view-appointment'),
    path('patient-prescriptions', views.patient_prescriptions_view, name='patient-prescriptions'),
    path('patient-view-doctor', views.patient_view_doctor_view,name='patient-view-doctor'),
    path('searchdoctor', views.search_doctor_view,name='searchdoctor'),
    path('patient-discharge', views.patient_discharge_view,name='patient-discharge'),

]

