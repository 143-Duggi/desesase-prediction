from django.shortcuts import render,redirect,reverse
from . import forms,models
from django.db.models import Sum
from django.contrib.auth.models import Group
from django.http import HttpResponseRedirect, JsonResponse, HttpResponseForbidden
from django.contrib.auth.decorators import login_required,user_passes_test
from django.contrib import messages
from datetime import datetime,timedelta,date
from django.conf import settings
from django.db.models import Q
from django.utils import timezone
import json
from datetime import datetime
import random
import numpy as np
import joblib
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.csrf import csrf_protect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.forms import AuthenticationForm
import base64
import qrcode
import pyotp
import io as _io
import os
import math
import warnings
import pandas as pd
import lime.lime_tabular
import matplotlib.pyplot as plt
import tensorflow as tf
import cv2
from .logging_service import HybridLogger
from .medical_assistant import get_medical_assistant
from .predictive_analytics import build_predictive_analytics_snapshot
from .prescription_service import get_prescription_support_service
from .analytics import build_admin_doctor_performance_snapshot, build_doctor_performance_snapshot, record_doctor_performance
from .reporting import generate_medical_report
from sklearn.exceptions import InconsistentVersionWarning

# Initialize the hybrid logger
logger = HybridLogger()

HELP_FAQS = [
    {
        'question': 'How do I book an appointment?',
        'answer': 'Open your dashboard, go to Appointments, choose a doctor, and submit the appointment request form.',
    },
    {
        'question': 'How do I upload or access reports?',
        'answer': 'Patients can open the dashboard and use the Smart Report section to download their medical summary and reports.',
    },
    {
        'question': 'How can I contact support quickly?',
        'answer': 'Use the Help page to chat with the support bot, check FAQs, or raise a support ticket for the admin team.',
    },
    {
        'question': 'What happens when I press SOS?',
        'answer': 'The system stores your emergency alert, location, time, and assigned doctor details so the admin can respond immediately.',
    },
]

CHATBOT_RESPONSES = {
    'book appointment': 'To book an appointment, go to Appointments in your dashboard and choose your doctor.',
    'upload reports': 'Reports can be accessed from the patient dashboard. You can also raise a ticket if a report is missing.',
    'download report': 'Use the Download Smart Report button in the patient dashboard to generate your latest medical summary.',
    'prescription': 'Prescriptions are available in the Prescriptions section of the patient dashboard.',
    'doctor': 'Doctors can manage appointments, view assigned patients, and respond to emergency escalations from their dashboard.',
    'emergency': 'Press the SOS button to create an emergency alert with live status tracking and contact details.',
    'ticket': 'Open the Help page and submit the Raise Support Ticket form. Admin can mark tickets as open, in progress, or closed.',
}

DEMO_HOSPITALS = [
    {'name': 'City Care Hospital', 'latitude': 13.0827, 'longitude': 80.2707},
    {'name': 'Apollo Community Emergency Center', 'latitude': 12.9716, 'longitude': 77.5946},
    {'name': 'Lifeline Multi Speciality Hospital', 'latitude': 17.3850, 'longitude': 78.4867},
    {'name': 'Sunrise Trauma Centre', 'latitude': 28.6139, 'longitude': 77.2090},
]

# Create your views here.
def home_view(request):
    if request.user.is_authenticated:
        return HttpResponseRedirect('afterlogin')
    return render(request,'hospital/index.html')


#for showing signup/login button for admin(by sumit)
def adminclick_view(request):
    if request.user.is_authenticated:
        return HttpResponseRedirect('afterlogin')
    return render(request,'hospital/adminclick.html')


#for showing signup/login button for doctor(by sumit)
def doctorclick_view(request):
    if request.user.is_authenticated:
        return HttpResponseRedirect('afterlogin')
    return render(request,'hospital/doctorclick.html')


#for showing signup/login button for patient(by sumit)
def patientclick_view(request):
    if request.user.is_authenticated:
        return HttpResponseRedirect('afterlogin')
    return render(request,'hospital/patientclick.html')




def admin_signup_view(request):
    form = forms.AdminSigupForm()
    if request.method == 'POST':
        form = forms.AdminSigupForm(request.POST)
        if form.is_valid():
            user = form.save()
            user.set_password(user.password)
            user.is_staff = True
            user.is_active = False  # Require 2FA to activate
            user.save()
            my_admin_group = Group.objects.get_or_create(name='ADMIN')
            my_admin_group[0].user_set.add(user)
            request.session['pending_2fa_user_id'] = user.id
            request.session['post_2fa_redirect'] = 'adminlogin'
            return redirect('setup-2fa')
    return render(request, 'hospital/adminsignup.html', {'form': form})




def doctor_signup_view(request):
    userForm = forms.DoctorUserForm()
    doctorForm = forms.DoctorForm()
    mydict = {'userForm': userForm, 'doctorForm': doctorForm}
    
    if request.method == 'POST':
        userForm = forms.DoctorUserForm(request.POST)
        doctorForm = forms.DoctorForm(request.POST, request.FILES)
        if userForm.is_valid() and doctorForm.is_valid():
            user = userForm.save()
            user.set_password(user.password)
            user.is_active = False  # Require 2FA to activate
            user.save()
            
            doctor = doctorForm.save(commit=False)
            doctor.user = user
            doctor.save()
            
            my_doctor_group = Group.objects.get_or_create(name='DOCTOR')
            my_doctor_group[0].user_set.add(user)
            request.session['pending_2fa_user_id'] = user.id
            request.session['post_2fa_redirect'] = 'doctorlogin'
            return redirect('setup-2fa')
            
    return render(request, 'hospital/doctorsignup.html', context=mydict)


def patient_signup_view(request):
    userForm=forms.PatientUserForm()
    patientForm=forms.PatientForm()
    mydict={'userForm':userForm,'patientForm':patientForm}
    if request.method=='POST':
        userForm=forms.PatientUserForm(request.POST)
        patientForm=forms.PatientForm(request.POST,request.FILES)
        if userForm.is_valid() and patientForm.is_valid():
            user=userForm.save()
            user.set_password(user.password)
            user.is_active = False  # Require 2FA to activate
            user.save()
            patient=patientForm.save(commit=False)
            patient.user=user
            patient.assignedDoctorId=request.POST.get('assignedDoctorId')
            patient=patient.save()
            my_patient_group = Group.objects.get_or_create(name='PATIENT')
            my_patient_group[0].user_set.add(user)
            request.session['pending_2fa_user_id'] = user.id
            request.session['post_2fa_redirect'] = 'patientlogin'
            return redirect('setup-2fa')
    return render(request,'hospital/patientsignup.html',context=mydict)

from .models import UserOTP

def _get_totp_for(user):
    otp, _ = UserOTP.objects.get_or_create(user=user, defaults={'secret': pyotp.random_base32(), 'enabled': False})
    if not otp.secret:
        otp.secret = pyotp.random_base32()
        otp.enabled = False
        otp.save()
    return otp

def setup_2fa(request):
    # Determine user: if in signup flow, user id stored in session
    from django.contrib.auth.models import User as DjangoUser
    user = request.user if request.user.is_authenticated else None
    if user is None:
        uid = request.session.get('pending_2fa_user_id')
        if not uid:
            return redirect('/')
        try:
            user = DjangoUser.objects.get(id=uid)
        except DjangoUser.DoesNotExist:
            return redirect('/')

    otp = _get_totp_for(user)
    totp = pyotp.TOTP(otp.secret)
    uri = totp.provisioning_uri(name=user.username, issuer_name='HospitalManagement')
    # Generate QR (250x250)
    img = qrcode.make(uri)
    img = img.resize((250, 250))
    buf = _io.BytesIO()
    img.save(buf, format='PNG')
    qr_b64 = base64.b64encode(buf.getvalue()).decode('ascii')

    if request.method == 'POST':
        code = request.POST.get('otp', '')
        if totp.verify(code):
            otp.enabled = True
            otp.save()
            # Activate account now that 2FA is confirmed
            if not user.is_active:
                user.is_active = True
                user.save()
            request.session.pop('pending_2fa_user_id', None)
            next_view = request.session.pop('post_2fa_redirect', None)
            return render(request, 'hospital/2fa_success.html', {'next': next_view or 'afterlogin'})
        else:
            return render(request, 'hospital/setup_2fa.html', {'qr_b64': qr_b64, 'error': 'Invalid code. Try again.'})

    return render(request, 'hospital/setup_2fa.html', {'qr_b64': qr_b64})

def _otp_valid(user, code: str) -> bool:
    try:
        rec = UserOTP.objects.get(user=user, enabled=True)
    except UserOTP.DoesNotExist:
        return False
    totp = pyotp.TOTP(rec.secret)
    return totp.verify(code)


def _clear_logout_success_messages(request):
    stored_messages = list(messages.get_messages(request))
    for message in stored_messages:
        if "successfully logged out" not in str(message).lower():
            messages.add_message(request, message.level, str(message))

def login_with_2fa(request, role: str):
    template_map = {
        'admin': 'hospital/adminlogin.html',
        'doctor': 'hospital/doctorlogin.html',
        'patient': 'hospital/patientlogin.html',
    }
    tmpl = template_map.get(role, 'hospital/adminlogin.html')
    if role == 'patient':
        _clear_logout_success_messages(request)
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        otp_code = request.POST.get('otp')
        if form.is_valid():
            user = form.get_user()
            if _otp_valid(user, otp_code or ''):
                login(request, user)
                
                # Log successful login
                logger.log_activity(
                    user=user,
                    log_type='USER_ACTION',
                    action_category='AUTHENTICATION',
                    action_description='User login successful',
                    request=request,
                    metadata={
                        'role': role,
                        'login_time': datetime.now().isoformat(),
                        'user_agent': request.META.get('HTTP_USER_AGENT', 'Unknown'),
                        'success': True
                    }
                )
                
                return redirect('afterlogin')
            else:
                # Log failed OTP attempt
                user_obj = form.get_user() if form.is_valid() else None
                logger.log_activity(
                    user=user_obj,
                    log_type='SECURITY_EVENT',
                    action_category='AUTHENTICATION',
                    action_description='Login failed - Invalid OTP',
                    request=request,
                    metadata={
                        'role': role,
                        'reason': 'Invalid OTP',
                        'username': request.POST.get('username', ''),
                        'attempt_time': datetime.now().isoformat()
                    }
                )
                
                return render(request, tmpl, {'form': form, 'error': 'Invalid or missing OTP', 'require_otp': True})
        else:
            # Log failed login attempt
            logger.log_activity(
                user=None,
                log_type='SECURITY_EVENT',
                action_category='AUTHENTICATION',
                action_description='Login failed - Invalid credentials',
                request=request,
                metadata={
                    'role': role,
                    'reason': 'Invalid credentials',
                    'username': request.POST.get('username', ''),
                    'attempt_time': datetime.now().isoformat()
                }
            )
            
            return render(request, tmpl, {'form': form, 'error': 'Invalid username or password', 'require_otp': True})
    else:
        form = AuthenticationForm()
        return render(request, tmpl, {'form': form, 'require_otp': True})
    return render(request,'hospital/patientsignup.html',context=mydict)






#-----------for checking user is doctor , patient or admin(by sumit)
def is_admin(user):
    # Treat Django superusers/staff as admins as well as members of ADMIN group
    return bool(user and (user.is_superuser or user.is_staff or user.groups.filter(name='ADMIN').exists()))
def is_doctor(user):
    return user.groups.filter(name='DOCTOR').exists()
def is_patient(user):
    return user.groups.filter(name='PATIENT').exists()


def common_logout_view(request):
    """
    Common logout view for all user types (admin, doctor, patient)
    Logs the logout activity and redirects to home page
    """
    if request.user.is_authenticated:
        user = request.user
        username = user.username
        
        # Determine user type for logging
        user_type = "Unknown"
        if is_admin(user):
            user_type = "Admin"
        elif is_doctor(user):
            user_type = "Doctor"
        elif is_patient(user):
            user_type = "Patient"
        
        # Log the logout activity
        try:
            logger.log_activity(
                user=user,
                log_type=f"{user_type.upper()}_LOGOUT",
                action_category="LOGOUT",
                action_description=f"{user_type} user '{username}' logged out successfully",
                request=request
            )
        except Exception as e:
            # Continue with logout even if logging fails
            print(f"Warning: Failed to log logout activity: {e}")
        
        # Perform logout
        logout(request)
        
    # Redirect to home page
    return redirect('/')


def _get_role_home(user):
    if not user.is_authenticated:
        return '/'
    if is_admin(user):
        return '/admin-dashboard'
    if is_doctor(user):
        return '/doctor-dashboard'
    if is_patient(user):
        return '/patient-dashboard'
    return '/'


def _build_user_profile_context(user):
    context = {
        'role_home': _get_role_home(user),
        'user_role': 'Guest',
        'patient_profile': None,
        'doctor_profile': None,
        'patient': None,
        'doctor': None,
        'base_template': 'hospital/homebase.html',
        'supportticketcount': 0,
        'emergencyalertcount': 0,
    }
    if not user.is_authenticated:
        return context

    if is_patient(user):
        context['user_role'] = 'Patient'
        context['patient_profile'] = models.Patient.objects.filter(user=user).first()
        context['patient'] = context['patient_profile']
        context['base_template'] = 'hospital/patient_base.html'
        context['supportticketcount'] = models.SupportTicket.objects.filter(user=user, status__in=['Open', 'In Progress']).count()
        context['emergencyalertcount'] = models.EmergencyAlert.objects.filter(user=user).exclude(status='Resolved').count()
    elif is_doctor(user):
        context['user_role'] = 'Doctor'
        context['doctor_profile'] = models.Doctor.objects.filter(user=user).first()
        context['doctor'] = context['doctor_profile']
        context['base_template'] = 'hospital/doctor_base.html'
        context['supportticketcount'] = models.SupportTicket.objects.filter(user=user, status__in=['Open', 'In Progress']).count()
        context['emergencyalertcount'] = models.EmergencyAlert.objects.filter(assigned_doctor__user=user).exclude(status='Resolved').count()
    elif is_admin(user):
        context['user_role'] = 'Admin'
        context['base_template'] = 'hospital/admin_base.html'
        context['supportticketcount'] = models.SupportTicket.objects.filter(status='Open').count()
        context['emergencyalertcount'] = models.EmergencyAlert.objects.exclude(status='Resolved').count()
    return context


def _resolve_nearest_hospital(latitude, longitude):
    if latitude in (None, '') or longitude in (None, ''):
        return ('Nearest hospital will appear after location capture', None)

    latitude = float(latitude)
    longitude = float(longitude)

    def haversine(lat1, lon1, lat2, lon2):
        radius_km = 6371.0
        d_lat = math.radians(lat2 - lat1)
        d_lon = math.radians(lon2 - lon1)
        a = (
            math.sin(d_lat / 2) ** 2
            + math.cos(math.radians(lat1))
            * math.cos(math.radians(lat2))
            * math.sin(d_lon / 2) ** 2
        )
        return radius_km * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    nearest = None
    nearest_distance = None
    for hospital in DEMO_HOSPITALS:
        distance = haversine(latitude, longitude, hospital['latitude'], hospital['longitude'])
        if nearest_distance is None or distance < nearest_distance:
            nearest = hospital
            nearest_distance = distance

    return nearest['name'], round(nearest_distance, 2)


#---------AFTER ENTERING CREDENTIALS WE CHECK WHETHER USERNAME AND PASSWORD IS OF ADMIN,DOCTOR OR PATIENT
def afterlogin_view(request):
    # Ensure we always return an HttpResponse and handle superusers/staff
    user = request.user
    if not user.is_authenticated:
        # If somehow accessed without auth, send to login/home
        return redirect('adminlogin')

    if is_admin(user):
        return redirect('admin-dashboard')

    if is_doctor(user):
        accountapproval = models.Doctor.objects.filter(user_id=user.id, status=True).exists()
        if accountapproval:
            return redirect('doctor-dashboard')
        else:
            return render(request, 'hospital/doctor_wait_for_approval.html')

    if is_patient(user):
        accountapproval = models.Patient.objects.filter(user_id=user.id, status=True).exists()
        if accountapproval:
            return redirect('patient-dashboard')
        else:
            return render(request, 'hospital/patient_wait_for_approval.html')

    # Fallback: user is authenticated but has no recognized role
    # Redirect admins to Django admin if applicable; otherwise go home
    if user.is_superuser or user.is_staff:
        return redirect('admin-dashboard')
    return redirect('/')








#---------------------------------------------------------------------------------
#------------------------ ADMIN RELATED VIEWS START ------------------------------
#---------------------------------------------------------------------------------

DEFAULT_BED_COUNT = 20


def _ensure_default_beds():
    if models.Bed.objects.exists():
        return
    beds = [
        models.Bed(
            bed_number=f"BED-{index:03d}",
            ward_name='General Ward',
        )
        for index in range(1, DEFAULT_BED_COUNT + 1)
    ]
    models.Bed.objects.bulk_create(beds)


def _get_patient_current_bed(patient):
    return models.Bed.objects.filter(current_patient=patient, status='BOOKED').first()


def _attach_completion_state(appointments):
    appointment_ids = [appointment.id for appointment in appointments]
    performance_map = {
        record.appointment_id: record
        for record in models.DoctorPerformanceRecord.objects.filter(appointment_id__in=appointment_ids)
    }
    for appointment in appointments:
        appointment.performance_record = performance_map.get(appointment.id)
    return appointments


def help_center_view(request):
    tickets = models.SupportTicket.objects.none()
    ticket_form = forms.SupportTicketForm()
    profile_context = _build_user_profile_context(request.user)

    if request.user.is_authenticated:
        tickets = models.SupportTicket.objects.filter(user=request.user)
        if request.method == 'POST':
            ticket_form = forms.SupportTicketForm(request.POST)
            if ticket_form.is_valid():
                ticket = ticket_form.save(commit=False)
                ticket.user = request.user
                ticket.save()
                messages.success(request, 'Support ticket raised successfully. Our team can now track it.')
                return redirect('help-center')

    context = {
        'faqs': HELP_FAQS,
        'ticket_form': ticket_form,
        'tickets': tickets,
        'open_ticket_count': tickets.filter(status='Open').count() if request.user.is_authenticated else 0,
    }
    context.update(profile_context)
    return render(request, 'hospital/help_center.html', context)


def help_chatbot_api(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Invalid request method'}, status=405)

    try:
        payload = json.loads(request.body or '{}')
    except json.JSONDecodeError:
        return JsonResponse({'reply': 'Please type your issue in plain text so I can help.'}, status=400)

    query = (payload.get('message') or '').strip().lower()
    if not query:
        return JsonResponse({'reply': 'Type your issue and I will try to match it with support guidance.'})

    for keyword, response in CHATBOT_RESPONSES.items():
        if keyword in query:
            return JsonResponse({'reply': response})

    return JsonResponse({
        'reply': 'I could not find an exact match. Please raise a ticket from the Help page and include your issue details.'
    })


def emergency_center_view(request):
    profile_context = _build_user_profile_context(request.user)
    contacts = models.EmergencyContact.objects.filter(user=request.user) if request.user.is_authenticated else []
    alerts = models.EmergencyAlert.objects.filter(user=request.user)[:5] if request.user.is_authenticated else []
    contact_form = forms.EmergencyContactForm()
    active_alert = alerts[0] if alerts else None

    if request.method == 'POST':
        if not request.user.is_authenticated:
            messages.warning(request, 'Please log in to save emergency contacts or trigger SOS.')
            return redirect('patientlogin')

        action = request.POST.get('action')
        if action == 'save_contact':
            contact_form = forms.EmergencyContactForm(request.POST)
            if contact_form.is_valid():
                contact = contact_form.save(commit=False)
                contact.user = request.user
                if contact.is_primary:
                    models.EmergencyContact.objects.filter(user=request.user).update(is_primary=False)
                contact.save()
                messages.success(request, 'Emergency contact saved successfully.')
                return redirect('emergency-center')

    context = {
        'contacts': contacts,
        'contact_form': contact_form,
        'recent_alerts': alerts,
        'active_alert': active_alert,
        'ambulance_number': '108',
        'hospital_number': '+91 44 4000 1234',
        'family_help_text': 'Save a primary family contact so the SOS module can attach it automatically.',
    }
    context.update(profile_context)
    return render(request, 'hospital/emergency_center.html', context)


@login_required(login_url='patientlogin')
def trigger_emergency(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Invalid request method'}, status=405)

    latitude = request.POST.get('latitude') or None
    longitude = request.POST.get('longitude') or None
    location_label = request.POST.get('location') or 'Auto-detected'
    trigger_source = request.POST.get('trigger_source') or 'Manual SOS'
    nearest_hospital, distance_km = _resolve_nearest_hospital(latitude, longitude)
    primary_contact = models.EmergencyContact.objects.filter(user=request.user, is_primary=True).first()
    patient = models.Patient.objects.filter(user=request.user).first()
    assigned_doctor = None
    if patient and patient.assignedDoctorId:
        assigned_doctor = models.Doctor.objects.filter(user_id=patient.assignedDoctorId).first()

    alert = models.EmergencyAlert.objects.create(
        user=request.user,
        assigned_doctor=assigned_doctor,
        location=location_label,
        latitude=float(latitude) if latitude not in (None, '') else None,
        longitude=float(longitude) if longitude not in (None, '') else None,
        nearest_hospital=nearest_hospital or '',
        distance_km=distance_km,
        emergency_contact_name=primary_contact.name if primary_contact else '',
        emergency_contact_phone=primary_contact.phone if primary_contact else '',
        trigger_source=trigger_source,
        status='Pending',
        notes='Emergency alert created. Admin has been notified.',
    )

    return JsonResponse({
        'status': 'Alert Sent',
        'alert_id': alert.id,
        'nearest_hospital': alert.nearest_hospital,
        'distance_km': float(alert.distance_km) if alert.distance_km is not None else None,
        'assigned_doctor': assigned_doctor.get_name if assigned_doctor else 'Will be assigned shortly',
    })


@login_required(login_url='patientlogin')
def emergency_status_api(request):
    latest_alert = models.EmergencyAlert.objects.filter(user=request.user).first()
    if not latest_alert:
        return JsonResponse({'active': False, 'message': 'No emergency alerts found.'})

    return JsonResponse({
        'active': latest_alert.status != 'Resolved',
        'status': latest_alert.status,
        'notes': latest_alert.notes,
        'created_at': latest_alert.created_at.strftime('%d %b %Y, %I:%M %p'),
        'nearest_hospital': latest_alert.nearest_hospital,
    })


@login_required(login_url='patientlogin')
@csrf_protect
def emergency_vitals_check_api(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Invalid request method'}, status=405)

    try:
        payload = json.loads(request.body or '{}')
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON payload'}, status=400)

    heart_rate = payload.get('heart_rate')
    spo2 = payload.get('spo2')
    systolic = payload.get('systolic')
    diastolic = payload.get('diastolic')

    reasons = []
    try:
        if heart_rate is not None and float(heart_rate) > 120:
            reasons.append('Heart rate is critically high')
        if spo2 is not None and float(spo2) < 92:
            reasons.append('SpO2 is critically low')
        if systolic is not None and float(systolic) > 180:
            reasons.append('Systolic pressure is critically high')
        if diastolic is not None and float(diastolic) > 120:
            reasons.append('Diastolic pressure is critically high')
    except (TypeError, ValueError):
        return JsonResponse({'error': 'Vitals must be numeric values.'}, status=400)

    if not reasons:
        return JsonResponse({'alert_triggered': False, 'message': 'Vitals are not in the emergency threshold range.'})

    nearest_hospital, distance_km = _resolve_nearest_hospital(payload.get('latitude'), payload.get('longitude'))
    patient = models.Patient.objects.filter(user=request.user).first()
    assigned_doctor = None
    if patient and patient.assignedDoctorId:
        assigned_doctor = models.Doctor.objects.filter(user_id=patient.assignedDoctorId).first()

    alert = models.EmergencyAlert.objects.create(
        user=request.user,
        assigned_doctor=assigned_doctor,
        location=payload.get('location') or 'AI-monitored vitals',
        latitude=float(payload['latitude']) if payload.get('latitude') not in (None, '') else None,
        longitude=float(payload['longitude']) if payload.get('longitude') not in (None, '') else None,
        nearest_hospital=nearest_hospital or '',
        distance_km=distance_km,
        trigger_source='AI Vital Monitor',
        status='Pending',
        notes=' | '.join(reasons),
        vitals_snapshot={
            'heart_rate': heart_rate,
            'spo2': spo2,
            'systolic': systolic,
            'diastolic': diastolic,
            'reasons': reasons,
        },
    )

    return JsonResponse({
        'alert_triggered': True,
        'alert_id': alert.id,
        'message': 'Emergency alert triggered due to abnormal vitals.',
        'reasons': reasons,
    })


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_help_emergency_view(request):
    tickets = models.SupportTicket.objects.select_related('user')
    alerts = models.EmergencyAlert.objects.select_related('user', 'assigned_doctor', 'assigned_doctor__user')

    if request.method == 'POST':
        if 'ticket_id' in request.POST:
            ticket = models.SupportTicket.objects.filter(id=request.POST.get('ticket_id')).first()
            new_status = request.POST.get('status')
            if ticket and new_status in dict(models.SupportTicket.STATUS_CHOICES):
                ticket.status = new_status
                ticket.save(update_fields=['status', 'updated_at'])
                messages.success(request, 'Ticket status updated.')
                return redirect('admin-help-emergency')

        if 'alert_id' in request.POST:
            alert = models.EmergencyAlert.objects.filter(id=request.POST.get('alert_id')).first()
            form = forms.EmergencyStatusUpdateForm(request.POST, instance=alert)
            if alert and form.is_valid():
                form.save()
                messages.success(request, 'Emergency live status updated.')
                return redirect('admin-help-emergency')

    context = {
        'tickets': tickets,
        'alerts': alerts,
        'open_ticket_count': tickets.filter(status='Open').count(),
        'closed_ticket_count': tickets.filter(status='Closed').count(),
        'active_alert_count': alerts.exclude(status='Resolved').count(),
        'resolved_alert_count': alerts.filter(status='Resolved').count(),
        'alert_status_form': forms.EmergencyStatusUpdateForm(),
    }
    return render(request, 'hospital/admin_help_emergency.html', context)


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_dashboard_view(request):
    #for both table in admin dashboard
    doctors=models.Doctor.objects.all().order_by('-id')
    patients=models.Patient.objects.all().order_by('-id')
    #for three cards
    doctorcount=models.Doctor.objects.all().filter(status=True).count()
    pendingdoctorcount=models.Doctor.objects.all().filter(status=False).count()

    patientcount=models.Patient.objects.all().filter(status=True).count()
    pendingpatientcount=models.Patient.objects.all().filter(status=False).count()

    appointmentcount=models.Appointment.objects.all().filter(status=True).count()
    pendingappointmentcount=models.Appointment.objects.all().filter(status=False).count()
    mydict={
    'doctors':doctors,
    'patients':patients,
    'doctorcount':doctorcount,
    'pendingdoctorcount':pendingdoctorcount,
    'patientcount':patientcount,
    'pendingpatientcount':pendingpatientcount,
    'appointmentcount':appointmentcount,
    'pendingappointmentcount':pendingappointmentcount,
    'supportticketcount': models.SupportTicket.objects.filter(status='Open').count(),
    'emergencyalertcount': models.EmergencyAlert.objects.exclude(status='Resolved').count(),
    'analytics': build_predictive_analytics_snapshot(),
    }
    return render(request,'hospital/admin_dashboard.html',context=mydict)


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_predictive_analytics_view(request):
    analytics = build_predictive_analytics_snapshot()
    return render(request, 'hospital/admin_predictive_analytics.html', {'analytics': analytics})


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_doctor_performance_view(request):
    doctor_performance = build_admin_doctor_performance_snapshot()
    return render(request, 'hospital/admin_doctor_performance.html', {'doctor_performance': doctor_performance})


# this view for sidebar click on admin page
@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_doctor_view(request):
    return render(request,'hospital/admin_doctor.html')



@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_view_doctor_view(request):
    doctors=models.Doctor.objects.all().filter(status=True)
    return render(request,'hospital/admin_view_doctor.html',{'doctors':doctors})



@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def delete_doctor_from_hospital_view(request,pk):
    doctor=models.Doctor.objects.get(id=pk)
    user=models.User.objects.get(id=doctor.user_id)
    user.delete()
    doctor.delete()
    return redirect('admin-view-doctor')



@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def update_doctor_view(request,pk):
    doctor=models.Doctor.objects.get(id=pk)
    user=models.User.objects.get(id=doctor.user_id)

    userForm=forms.DoctorUserForm(instance=user)
    doctorForm=forms.DoctorForm(request.FILES,instance=doctor)
    mydict={'userForm':userForm,'doctorForm':doctorForm}
    if request.method=='POST':
        userForm=forms.DoctorUserForm(request.POST,instance=user)
        doctorForm=forms.DoctorForm(request.POST,request.FILES,instance=doctor)
        if userForm.is_valid() and doctorForm.is_valid():
            user=userForm.save()
            user.set_password(user.password)
            user.save()
            doctor=doctorForm.save(commit=False)
            doctor.status=True
            doctor.save()
            return redirect('admin-view-doctor')
    return render(request,'hospital/admin_update_doctor.html',context=mydict)




@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_add_doctor_view(request):
    userForm=forms.DoctorUserForm()
    doctorForm=forms.DoctorForm()
    mydict={'userForm':userForm,'doctorForm':doctorForm}
    if request.method=='POST':
        userForm=forms.DoctorUserForm(request.POST)
        doctorForm=forms.DoctorForm(request.POST, request.FILES)
        if userForm.is_valid() and doctorForm.is_valid():
            user=userForm.save()
            user.set_password(user.password)
            user.save()

            doctor=doctorForm.save(commit=False)
            doctor.user=user
            doctor.status=True
            doctor.save()

            my_doctor_group = Group.objects.get_or_create(name='DOCTOR')
            my_doctor_group[0].user_set.add(user)

        return HttpResponseRedirect('admin-view-doctor')
    return render(request,'hospital/admin_add_doctor.html',context=mydict)




@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_approve_doctor_view(request):
    #those whose approval are needed
    doctors=models.Doctor.objects.all().filter(status=False)
    return render(request,'hospital/admin_approve_doctor.html',{'doctors':doctors})


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def approve_doctor_view(request,pk):
    doctor=models.Doctor.objects.get(id=pk)
    doctor.status=True
    doctor.save()
    
    # Log doctor approval
    logger.log_activity(
        user=request.user,
        log_type='ADMIN_ACTION',
        action_category='DOCTOR_MANAGEMENT',
        action_description='Doctor approved',
        request=request,
        target_model='Doctor',
        target_id=doctor.id,
        metadata={
            'doctor_name': f"{doctor.user.first_name} {doctor.user.last_name}",
            'doctor_username': doctor.user.username,
            'department': doctor.department,
            'approved_at': datetime.now().isoformat()
        }
    )
    
    return redirect(reverse('admin-approve-doctor'))


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def reject_doctor_view(request,pk):
    doctor=models.Doctor.objects.get(id=pk)
    user=models.User.objects.get(id=doctor.user_id)
    
    # Log doctor rejection before deletion
    logger.log_activity(
        user=request.user,
        log_type='ADMIN_ACTION',
        action_category='DOCTOR_MANAGEMENT',
        action_description='Doctor rejected',
        request=request,
        target_model='Doctor',
        target_id=doctor.id,
        metadata={
            'doctor_name': f"{doctor.user.first_name} {doctor.user.last_name}",
            'doctor_username': doctor.user.username,
            'department': doctor.department,
            'rejected_at': datetime.now().isoformat()
        }
    )
    
    user.delete()
    doctor.delete()
    return redirect('admin-approve-doctor')



@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_view_doctor_specialisation_view(request):
    doctors=models.Doctor.objects.all().filter(status=True)
    return render(request,'hospital/admin_view_doctor_specialisation.html',{'doctors':doctors})



@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_patient_view(request):
    return render(request,'hospital/admin_patient.html')


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_book_bed_view(request):
    _ensure_default_beds()
    booking_form = forms.AdminBedBookingForm()

    if request.method == 'POST':
        booking_form = forms.AdminBedBookingForm(request.POST)
        if booking_form.is_valid():
            patient = booking_form.cleaned_data['patient']
            selected_bed = booking_form.cleaned_data['bed']
            requested_days = booking_form.cleaned_data['requested_days']
            current_bed = _get_patient_current_bed(patient)

            if current_bed:
                messages.warning(request, f'{patient.get_name} already has {current_bed.bed_number} booked.')
            else:
                selected_bed = models.Bed.objects.filter(id=selected_bed.id, status='AVAILABLE').first()
                if not selected_bed:
                    messages.warning(request, 'That bed was just booked by someone else. Please choose another available bed.')
                else:
                    selected_bed.status = 'BOOKED'
                    selected_bed.current_patient = patient
                    selected_bed.booked_from = date.today()
                    selected_bed.booked_until = date.today() + timedelta(days=requested_days)
                    selected_bed.requested_days = requested_days
                    selected_bed.save(update_fields=['status', 'current_patient', 'booked_from', 'booked_until', 'requested_days'])

                    patient.status = True
                    patient.admitDate = date.today()
                    patient.save(update_fields=['status', 'admitDate'])
                    messages.success(request, f'{selected_bed.bed_number} has been booked for {patient.get_name} for {requested_days} day(s).')
                    return redirect('admin-book-bed')

    booked_beds = models.Bed.objects.filter(status='BOOKED').select_related('current_patient__user').order_by('bed_number')
    context = {
        'booking_form': booking_form,
        'available_beds_count': models.Bed.objects.filter(status='AVAILABLE').count(),
        'booked_beds': booked_beds,
    }
    return render(request, 'hospital/admin_book_bed.html', context)



@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_view_patient_view(request):
    patients=models.Patient.objects.all().filter(status=True)
    return render(request,'hospital/admin_view_patient.html',{'patients':patients})



@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def delete_patient_from_hospital_view(request,pk):
    patient=models.Patient.objects.get(id=pk)
    user=models.User.objects.get(id=patient.user_id)
    user.delete()
    patient.delete()
    return redirect('admin-view-patient')



@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def update_patient_view(request,pk):
    patient=models.Patient.objects.get(id=pk)
    user=models.User.objects.get(id=patient.user_id)

    userForm=forms.PatientUserForm(instance=user)
    patientForm=forms.PatientForm(request.FILES,instance=patient)
    mydict={'userForm':userForm,'patientForm':patientForm}
    if request.method=='POST':
        userForm=forms.PatientUserForm(request.POST,instance=user)
        patientForm=forms.PatientForm(request.POST,request.FILES,instance=patient)
        if userForm.is_valid() and patientForm.is_valid():
            user=userForm.save()
            user.set_password(user.password)
            user.save()
            patient=patientForm.save(commit=False)
            patient.status=True
            patient.assignedDoctorId=request.POST.get('assignedDoctorId')
            patient.save()
            return redirect('admin-view-patient')
    return render(request,'hospital/admin_update_patient.html',context=mydict)





@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_add_patient_view(request):
    userForm=forms.PatientUserForm()
    patientForm=forms.PatientForm()
    mydict={'userForm':userForm,'patientForm':patientForm}
    if request.method=='POST':
        userForm=forms.PatientUserForm(request.POST)
        patientForm=forms.PatientForm(request.POST,request.FILES)
        if userForm.is_valid() and patientForm.is_valid():
            user=userForm.save()
            user.set_password(user.password)
            user.save()

            patient=patientForm.save(commit=False)
            patient.user=user
            patient.status=True
            patient.assignedDoctorId=request.POST.get('assignedDoctorId')
            patient.save()

            my_patient_group = Group.objects.get_or_create(name='PATIENT')
            my_patient_group[0].user_set.add(user)

        return HttpResponseRedirect('admin-view-patient')
    return render(request,'hospital/admin_add_patient.html',context=mydict)



#------------------FOR APPROVING PATIENT BY ADMIN----------------------
@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_approve_patient_view(request):
    #those whose approval are needed
    patients=models.Patient.objects.all().filter(status=False)
    return render(request,'hospital/admin_approve_patient.html',{'patients':patients})



@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def approve_patient_view(request,pk):
    patient=models.Patient.objects.get(id=pk)
    patient.status=True
    patient.save()
    return redirect(reverse('admin-approve-patient'))



@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def reject_patient_view(request,pk):
    patient=models.Patient.objects.get(id=pk)
    user=models.User.objects.get(id=patient.user_id)
    user.delete()
    patient.delete()
    return redirect('admin-approve-patient')



#--------------------- FOR DISCHARGING PATIENT BY ADMIN START-------------------------
@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_discharge_patient_view(request):
    patients=models.Patient.objects.all().filter(status=True)
    return render(request,'hospital/admin_discharge_patient.html',{'patients':patients})



@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def discharge_patient_view(request, pk):
    try:
        patient = models.Patient.objects.get(id=pk)
        patient_bed = _get_patient_current_bed(patient)
        assignedDoctor = models.User.objects.filter(id=patient.assignedDoctorId).first()
        if not assignedDoctor:
            return HttpResponse("Assigned doctor not found", status=404)
            
        days = (date.today() - patient.admitDate)
        patientDict = {
            'patientId': pk,
            'name': patient.get_name,
            'mobile': patient.mobile,
            'address': patient.address,
            'symptoms': patient.symptoms,
            'admitDate': patient.admitDate,
            'todayDate': date.today(),
            'day': days.days,
            'assignedDoctorName': assignedDoctor.first_name,
        }
        if request.method == 'POST':
            feeDict ={
                'roomCharge':int(request.POST['roomCharge'])*int(days.days),
                'doctorFee':request.POST['doctorFee'],
                'medicineCost' : request.POST['medicineCost'],
                'OtherCharge' : request.POST['OtherCharge'],
                'total':(int(request.POST['roomCharge'])*int(days.days))+int(request.POST['doctorFee'])+int(request.POST['medicineCost'])+int(request.POST['OtherCharge'])
            }
            patientDict.update(feeDict)
            #for updating to database patientDischargeDetails (pDD)
            pDD=models.PatientDischargeDetails()
            pDD.patientId=pk
            pDD.patientName=patient.get_name
            pDD.assignedDoctorName=assignedDoctor.first_name
            pDD.address=patient.address
            pDD.mobile=patient.mobile
            pDD.symptoms=patient.symptoms
            pDD.admitDate=patient.admitDate
            pDD.releaseDate=date.today()
            pDD.daySpent=int(days.days)
            pDD.medicineCost=int(request.POST['medicineCost'])
            pDD.roomCharge=int(request.POST['roomCharge'])*int(days.days)
            pDD.doctorFee=int(request.POST['doctorFee'])
            pDD.OtherCharge=int(request.POST['OtherCharge'])
            pDD.total=(int(request.POST['roomCharge'])*int(days.days))+int(request.POST['doctorFee'])+int(request.POST['medicineCost'])+int(request.POST['OtherCharge'])
            pDD.save()
            patient.status = False
            patient.save(update_fields=['status'])
            if patient_bed:
                patient_bed.status = 'AVAILABLE'
                patient_bed.current_patient = None
                patient_bed.booked_from = None
                patient_bed.booked_until = None
                patient_bed.requested_days = 0
                patient_bed.save(update_fields=['status', 'current_patient', 'booked_from', 'booked_until', 'requested_days'])
            return render(request,'hospital/patient_final_bill.html',context=patientDict)
        return render(request,'hospital/patient_generate_bill.html',context=patientDict)
    except models.Patient.DoesNotExist:
        return HttpResponse("Patient not found", status=404)



#--------------for discharge patient bill (pdf) download and printing
import io
from xhtml2pdf import pisa
from django.template.loader import get_template
from django.template import Context
from django.http import HttpResponse


def render_to_pdf(template_src, context_dict):
    template = get_template(template_src)
    html  = template.render(context_dict)
    result = io.BytesIO()
    pdf = pisa.pisaDocument(io.BytesIO(html.encode("ISO-8859-1")), result)
    if not pdf.err:
        return HttpResponse(result.getvalue(), content_type='application/pdf')
    return



def download_pdf_view(request,pk):
    dischargeDetails=models.PatientDischargeDetails.objects.all().filter(patientId=pk).order_by('-id')[:1]
    dict={
        'patientName':dischargeDetails[0].patientName,
        'assignedDoctorName':dischargeDetails[0].assignedDoctorName,
        'address':dischargeDetails[0].address,
        'mobile':dischargeDetails[0].mobile,
        'symptoms':dischargeDetails[0].symptoms,
        'admitDate':dischargeDetails[0].admitDate,
        'releaseDate':dischargeDetails[0].releaseDate,
        'daySpent':dischargeDetails[0].daySpent,
        'medicineCost':dischargeDetails[0].medicineCost,
        'roomCharge':dischargeDetails[0].roomCharge,
        'doctorFee':dischargeDetails[0].doctorFee,
        'OtherCharge':dischargeDetails[0].OtherCharge,
        'total':dischargeDetails[0].total,
    }
    return render_to_pdf('hospital/download_bill.html',dict)


#-----------------APPOINTMENT START--------------------------------------------------------------------
@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_appointment_view(request):
    return render(request,'hospital/admin_appointment.html')



@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_view_appointment_view(request):
    appointments=models.Appointment.objects.all().filter(status=True)
    return render(request,'hospital/admin_view_appointment.html',{'appointments':appointments})



@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_add_appointment_view(request):
    appointmentForm=forms.AppointmentForm()
    mydict={'appointmentForm':appointmentForm,}
    if request.method=='POST':
        appointmentForm=forms.AppointmentForm(request.POST)
        if appointmentForm.is_valid():
            appointment=appointmentForm.save(commit=False)
            appointment.doctorId=request.POST.get('doctorId')
            appointment.patientId=request.POST.get('patientId')
            appointment.doctorName=models.User.objects.get(id=request.POST.get('doctorId')).first_name
            appointment.patientName=models.User.objects.get(id=request.POST.get('patientId')).first_name
            appointment.status=True
            appointment.save()
            logger.log_admin_action(
                user=request.user,
                action='appointment',
                description='Admin created appointment',
                request=request,
                target_model='Appointment',
                target_id=appointment.id
            )
        return HttpResponseRedirect('admin-view-appointment')
    return render(request,'hospital/admin_add_appointment.html',context=mydict)



@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_approve_appointment_view(request):
    #those whose approval are needed
    appointments=models.Appointment.objects.all().filter(status=False)
    return render(request,'hospital/admin_approve_appointment.html',{'appointments':appointments})



@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def approve_appointment_view(request,pk):
    appointment=models.Appointment.objects.get(id=pk)
    appointment.status=True
    appointment.save()
    logger.log_admin_action(
        user=request.user,
        action='approve',
        description='Approved appointment request',
        request=request,
        target_model='Appointment',
        target_id=appointment.id
    )
    return redirect(reverse('admin-approve-appointment'))



@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def reject_appointment_view(request,pk):
    appointment=models.Appointment.objects.get(id=pk)
    appointment.delete()
    return redirect('admin-approve-appointment')


@login_required(login_url='doctorlogin')
@user_passes_test(is_doctor)
def doctor_dashboard_view(request):
    #for three cards
    patientcount=models.Patient.objects.all().filter(status=True,assignedDoctorId=request.user.id).count()
    appointmentcount=models.Appointment.objects.all().filter(status=True,doctorId=request.user.id).count()
    patientdischarged=models.PatientDischargeDetails.objects.all().distinct().filter(assignedDoctorName=request.user.first_name).count()

    #for  table in doctor dashboard
    appointments=list(models.Appointment.objects.all().filter(status=True,doctorId=request.user.id).order_by('-id'))
    _attach_completion_state(appointments)
    patient_ids = [appointment.patientId for appointment in appointments if appointment.patientId]
    patient_map = {
        patient.user_id: patient
        for patient in models.Patient.objects.filter(user_id__in=patient_ids)
    }
    doctor_performance = build_doctor_performance_snapshot(request.user.id)
    appointment_rows = [(appointment, patient_map.get(appointment.patientId)) for appointment in appointments]
    mydict={
    'patientcount':patientcount,
    'appointmentcount':appointmentcount,
    'patientdischarged':patientdischarged,
    'appointments':appointment_rows,
    'supportticketcount': models.SupportTicket.objects.filter(user=request.user, status__in=['Open', 'In Progress']).count(),
    'emergencyalertcount': models.EmergencyAlert.objects.filter(
        Q(user=request.user) | Q(assigned_doctor__user=request.user)
    ).exclude(status='Resolved').distinct().count(),
    'doctor_performance':doctor_performance,
    'doctor':models.Doctor.objects.get(user_id=request.user.id), #for profile picture of doctor in sidebar
    }
    return render(request,'hospital/doctor_dashboard.html',context=mydict)



@login_required(login_url='doctorlogin')
@user_passes_test(is_doctor)
def doctor_patient_view(request):
    mydict={
    'doctor':models.Doctor.objects.get(user_id=request.user.id), #for profile picture of doctor in sidebar
    }
    return render(request,'hospital/doctor_patient.html',context=mydict)





@login_required(login_url='doctorlogin')
@user_passes_test(is_doctor)
def doctor_view_patient_view(request):
    patients=models.Patient.objects.all().filter(status=True,assignedDoctorId=request.user.id)
    doctor=models.Doctor.objects.get(user_id=request.user.id) #for profile picture of doctor in sidebar
    return render(request,'hospital/doctor_view_patient.html',{'patients':patients,'doctor':doctor})


@login_required(login_url='doctorlogin')
@user_passes_test(is_doctor)
def search_view(request):
    doctor=models.Doctor.objects.get(user_id=request.user.id) #for profile picture of doctor in sidebar
    # whatever user write in search box we get in query
    query = request.GET['query']
    patients=models.Patient.objects.all().filter(status=True,assignedDoctorId=request.user.id).filter(Q(symptoms__icontains=query)|Q(user__first_name__icontains=query))
    return render(request,'hospital/doctor_view_patient.html',{'patients':patients,'doctor':doctor})



@login_required(login_url='doctorlogin')
@user_passes_test(is_doctor)
def doctor_view_discharge_patient_view(request):
    dischargedpatients=models.PatientDischargeDetails.objects.all().distinct().filter(assignedDoctorName=request.user.first_name)
    doctor=models.Doctor.objects.get(user_id=request.user.id) #for profile picture of doctor in sidebar
    return render(request,'hospital/doctor_view_discharge_patient.html',{'dischargedpatients':dischargedpatients,'doctor':doctor})



@login_required(login_url='doctorlogin')
@user_passes_test(is_doctor)
def doctor_appointment_view(request):
    doctor=models.Doctor.objects.get(user_id=request.user.id) #for profile picture of doctor in sidebar
    return render(request,'hospital/doctor_appointment.html',{'doctor':doctor})



@login_required(login_url='doctorlogin')
@user_passes_test(is_doctor)
def doctor_view_appointment_view(request):
    doctor=models.Doctor.objects.get(user_id=request.user.id) #for profile picture of doctor in sidebar
    appointments=list(models.Appointment.objects.filter(doctorId=request.user.id).order_by('-id'))
    patient_ids = [appointment.patientId for appointment in appointments if appointment.patientId]
    patient_map = {
        patient.user_id: patient
        for patient in models.Patient.objects.filter(user_id__in=patient_ids)
    }
    appointment_rows = [(appointment, patient_map.get(appointment.patientId)) for appointment in appointments]
    return render(request,'hospital/doctor_view_appointment.html',{'appointments':appointment_rows,'doctor':doctor})


@login_required(login_url='doctorlogin')
@user_passes_test(is_doctor)
def doctor_approve_appointment_view(request, pk):
    appointment = models.Appointment.objects.filter(id=pk, doctorId=request.user.id).first()
    if not appointment:
        return HttpResponse("Appointment not found", status=404)

    appointment.status = True
    appointment.save(update_fields=['status'])
    messages.success(request, 'Appointment approved successfully.')
    return redirect('doctor-view-appointment')


@login_required(login_url='doctorlogin')
@user_passes_test(is_doctor)
def doctor_delete_appointment_view(request):
    doctor=models.Doctor.objects.get(user_id=request.user.id) #for profile picture of doctor in sidebar
    appointments=list(models.Appointment.objects.filter(status=True,doctorId=request.user.id).order_by('-id'))
    patient_ids = [appointment.patientId for appointment in appointments if appointment.patientId]
    patient_map = {
        patient.user_id: patient
        for patient in models.Patient.objects.filter(user_id__in=patient_ids)
    }
    appointment_rows = [(appointment, patient_map.get(appointment.patientId)) for appointment in appointments]
    return render(request,'hospital/doctor_delete_appointment.html',{'appointments':appointment_rows,'doctor':doctor})



@login_required(login_url='doctorlogin')
@user_passes_test(is_doctor)
def delete_appointment_view(request,pk):
    appointment=models.Appointment.objects.get(id=pk)
    appointment.delete()
    doctor=models.Doctor.objects.get(user_id=request.user.id) #for profile picture of doctor in sidebar
    appointments=list(models.Appointment.objects.filter(status=True,doctorId=request.user.id).order_by('-id'))
    patient_ids = [appointment.patientId for appointment in appointments if appointment.patientId]
    patient_map = {
        patient.user_id: patient
        for patient in models.Patient.objects.filter(user_id__in=patient_ids)
    }
    appointment_rows = [(appointment, patient_map.get(appointment.patientId)) for appointment in appointments]
    return render(request,'hospital/doctor_delete_appointment.html',{'appointments':appointment_rows,'doctor':doctor})


@login_required(login_url='doctorlogin')
@user_passes_test(is_doctor)
def complete_appointment_view(request, pk):
    doctor = models.Doctor.objects.get(user_id=request.user.id)
    appointment = models.Appointment.objects.filter(id=pk, doctorId=request.user.id, status=True).first()
    if not appointment:
        return HttpResponse("Appointment not found", status=404)

    patient = models.Patient.objects.filter(user_id=appointment.patientId).first()
    already_completed = hasattr(appointment, 'performance_record')

    if request.method == 'POST' and not already_completed:
        doctor_diagnosis = request.POST.get('doctor_diagnosis', '').strip()
        prescription = request.POST.get('prescription', '').strip()
        consultation_notes = request.POST.get('consultation_notes', '').strip()
        treatment_minutes = request.POST.get('treatment_minutes', '').strip()

        if not doctor_diagnosis:
            messages.warning(request, 'Doctor diagnosis is required to complete the appointment.')
        else:
            try:
                treatment_minutes = int(treatment_minutes)
                if treatment_minutes <= 0:
                    raise ValueError
            except (TypeError, ValueError):
                messages.warning(request, 'Treatment time must be a positive number of minutes.')
            else:
                appointment.diagnosis = doctor_diagnosis
                appointment.prescription = prescription
                appointment.consultation_notes = consultation_notes
                appointment.save(update_fields=[
                    'diagnosis',
                    'prescription',
                    'consultation_notes',
                ])
                record_doctor_performance(
                    appointment=appointment,
                    doctor=doctor,
                    patient=patient,
                    doctor_diagnosis=doctor_diagnosis,
                    treatment_minutes=treatment_minutes,
                    request=request,
                )
                messages.success(request, 'Appointment completed and doctor performance analytics updated.')
                return redirect('doctor-dashboard')

    latest_prediction = ""
    if patient and patient.user_id:
        prediction_log = models.ActivityLog.objects.filter(
            user_id=patient.user_id,
            log_type='PATIENT_ACTION',
            action_category='PREDICTION',
        ).order_by('-timestamp').first()
        if prediction_log:
            latest_prediction = (prediction_log.metadata or {}).get('predicted_disease', '')

    context = {
        'doctor': doctor,
        'appointment': appointment,
        'patient': patient,
        'latest_prediction': latest_prediction,
        'already_completed': already_completed,
    }
    return render(request, 'hospital/doctor_complete_appointment.html', context)


@login_required(login_url='doctorlogin')
@user_passes_test(is_doctor)
@csrf_protect
def smart_prescription_api(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Invalid request method', 'message': 'Use POST'}, status=405)

    try:
        payload = json.loads(request.body or '{}')
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid payload', 'message': 'Request body must be valid JSON.'}, status=400)

    query = (payload.get('query') or '').strip()
    diagnosis = (payload.get('diagnosis') or '').strip()
    selected_medicine_ids = payload.get('selected_medicines') or []
    allergies = payload.get('allergies') or []

    patient_weight_kg = payload.get('patient_weight_kg')
    try:
        patient_weight_kg = float(patient_weight_kg) if patient_weight_kg not in (None, '', []) else None
    except (TypeError, ValueError):
        patient_weight_kg = None

    if not query and not diagnosis and not selected_medicine_ids:
        return JsonResponse(
            {
                'error': 'Missing input',
                'message': 'Provide a medicine search term, diagnosis, or selected medicines for interaction checks.',
            },
            status=400,
        )

    service = get_prescription_support_service()
    result = service.build_support(
        query=query,
        diagnosis=diagnosis,
        selected_medicine_ids=selected_medicine_ids,
        patient_weight_kg=patient_weight_kg,
        allergies=allergies,
    )
    result['disclaimer'] = (
        'Decision support only. Verify final medicine choice, dosage, contraindications, '
        'and local formulary guidance before prescribing.'
    )
    return JsonResponse(result)




@login_required(login_url='patientlogin')
@user_passes_test(is_patient)
def patient_dashboard_view(request):
    _ensure_default_beds()
    patient=models.Patient.objects.get(user_id=request.user.id)
    doctor=models.Doctor.objects.get(user_id=patient.assignedDoctorId)
    current_bed = _get_patient_current_bed(patient)
    available_beds = models.Bed.objects.filter(status='AVAILABLE').order_by('bed_number')
    booking_form = forms.BedBookingForm()
    booking_message = None

    if request.method == 'POST':
        if current_bed:
            messages.warning(request, 'You already have a bed booked. Please contact the hospital desk for changes.')
            return redirect('patient-dashboard')

        booking_form = forms.BedBookingForm(request.POST)
        if booking_form.is_valid():
            selected_bed = booking_form.cleaned_data['bed']
            requested_days = booking_form.cleaned_data['requested_days']
            selected_bed = models.Bed.objects.filter(id=selected_bed.id, status='AVAILABLE').first()

            if not selected_bed:
                booking_message = "That bed was just booked by someone else. Please choose another available bed."
            else:
                selected_bed.status = 'BOOKED'
                selected_bed.current_patient = patient
                selected_bed.booked_from = date.today()
                selected_bed.booked_until = date.today() + timedelta(days=requested_days)
                selected_bed.requested_days = requested_days
                selected_bed.save()
                patient.status = True
                patient.admitDate = date.today()
                patient.save(update_fields=['status', 'admitDate'])
                messages.success(request, f'{selected_bed.bed_number} has been booked for {requested_days} day(s).')
                return redirect('patient-dashboard')

    mydict={
    'patient':patient,
    'doctorName':doctor.get_name,
    'doctorMobile':doctor.mobile,
    'doctorAddress':doctor.address,
    'symptoms':patient.symptoms,
    'doctorDepartment':doctor.department,
    'admitDate':patient.admitDate,
    'current_bed': current_bed,
    'available_beds': available_beds,
    'booking_form': booking_form,
    'booking_message': booking_message,
    'supportticketcount': models.SupportTicket.objects.filter(user=request.user, status__in=['Open', 'In Progress']).count(),
    'emergencyalertcount': models.EmergencyAlert.objects.filter(user=request.user).exclude(status='Resolved').count(),
    }
    return render(request,'hospital/patient_dashboard.html',context=mydict)


@login_required(login_url='patientlogin')
@user_passes_test(is_patient)
def download_patient_medical_report_view(request):
    patient = models.Patient.objects.get(user_id=request.user.id)
    doctor = models.Doctor.objects.get(user_id=patient.assignedDoctorId)
    current_bed = _get_patient_current_bed(patient)
    next_appointment = models.Appointment.objects.filter(
        patientId=request.user.id,
        status=True,
    ).order_by('-appointmentDate').first()
    last_discharge = models.PatientDischargeDetails.objects.filter(patientId=patient.id).order_by('-releaseDate', '-id').first()

    patient_data = {
        "patient_name": patient.get_name,
        "is_admitted": patient.status,
        "symptoms": patient.symptoms,
        "admit_date": patient.admitDate.isoformat() if patient.admitDate else "",
        "doctor_name": doctor.get_name,
        "doctor_department": doctor.department,
        "doctor_mobile": doctor.mobile,
        "doctor_address": doctor.address,
        "current_bed": current_bed.bed_number if current_bed else "",
        "bed_from": current_bed.booked_from.isoformat() if current_bed and current_bed.booked_from else "",
        "bed_until": current_bed.booked_until.isoformat() if current_bed and current_bed.booked_until else "",
        "next_appointment": next_appointment.appointmentDate.isoformat() if next_appointment else "",
        "appointment_count": models.Appointment.objects.filter(patientId=request.user.id, status=True).count(),
        "last_discharge_date": last_discharge.releaseDate.isoformat() if last_discharge else "",
        "last_stay_days": last_discharge.daySpent if last_discharge else "",
        "last_bill_total": last_discharge.total if last_discharge else "",
    }
    report = generate_medical_report(patient_data)
    context = {
        "report": report,
        "patient": patient,
        "doctor": doctor,
    }
    return render_to_pdf('hospital/patient_medical_report.html', context)


@login_required(login_url='patientlogin')
@user_passes_test(is_patient)
def download_patient_prescription_view(request, pk):
    patient = models.Patient.objects.get(user_id=request.user.id)
    appointment = models.Appointment.objects.filter(id=pk, patientId=request.user.id).first()
    if not appointment:
        return HttpResponse("Prescription not found", status=404)

    if not appointment.prescription.strip():
        return HttpResponse("Prescription not available yet", status=404)

    context = {
        'appointment': appointment,
        'patient': patient,
        'generated_on': timezone.now(),
    }
    response = render_to_pdf('hospital/download_prescription.html', context)
    if response:
        filename = f"prescription_{appointment.id}.pdf"
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response



@login_required(login_url='patientlogin')
@user_passes_test(is_patient)
def patient_appointment_view(request):
    patient=models.Patient.objects.get(user_id=request.user.id) #for profile picture of patient in sidebar
    return render(request,'hospital/patient_appointment.html',{'patient':patient})



@login_required(login_url='patientlogin')
@user_passes_test(is_patient)
def patient_book_appointment_view(request):
    appointmentForm = forms.PatientAppointmentForm()
    patient = models.Patient.objects.get(user_id=request.user.id)
    message = None
    
    if request.method == 'POST':
        appointmentForm = forms.PatientAppointmentForm(request.POST)
        if appointmentForm.is_valid():
            try:
                doctor = models.Doctor.objects.get(user_id=request.POST.get('doctorId'))
                if not doctor.status:
                    message = "Selected doctor is not available"
                    return render(request, 'hospital/patient_book_appointment.html',
                                {'appointmentForm': appointmentForm, 'patient': patient, 'message': message})
                    
                appointment = appointmentForm.save(commit=False)
                appointment.doctorId = doctor.user_id
                appointment.patientId = request.user.id
                appointment.doctorName = doctor.user.first_name
                appointment.patientName = request.user.first_name
                appointment.status = False
                appointment.save()
                logger.log_patient_action(
                    user=request.user,
                    action='appointment',
                    description='Booked appointment request',
                    request=request,
                    target_model='Appointment',
                    target_id=appointment.id
                )
                return HttpResponseRedirect('patient-view-appointment')
                
            except models.Doctor.DoesNotExist:
                message = "Invalid doctor selected"
                
    return render(request, 'hospital/patient_book_appointment.html',
                {'appointmentForm': appointmentForm, 'patient': patient, 'message': message})



def patient_view_doctor_view(request):
    doctors=models.Doctor.objects.all().filter(status=True)
    patient=models.Patient.objects.get(user_id=request.user.id) # Get patient object to display profile picture in sidebar
    return render(request,'hospital/patient_view_doctor.html',{'patient':patient,'doctors':doctors})



def search_doctor_view(request):
    patient=models.Patient.objects.get(user_id=request.user.id) # Get patient object to display profile picture in sidebar
    
    # Get the search query entered by the user in the search box
    query = request.GET['query']
    doctors=models.Doctor.objects.all().filter(status=True).filter(Q(department__icontains=query)| Q(user__first_name__icontains=query))
    return render(request,'hospital/patient_view_doctor.html',{'patient':patient,'doctors':doctors})




@login_required(login_url='patientlogin')
@user_passes_test(is_patient)
def patient_view_appointment_view(request):
    patient=models.Patient.objects.get(user_id=request.user.id) # Get patient object to display profile picture in sidebar
    appointments=models.Appointment.objects.all().filter(patientId=request.user.id).order_by('-id')
    return render(request,'hospital/patient_view_appointment.html',{'appointments':appointments,'patient':patient})


@login_required(login_url='patientlogin')
@user_passes_test(is_patient)
def patient_prescriptions_view(request):
    patient = models.Patient.objects.get(user_id=request.user.id)
    prescriptions = models.Appointment.objects.filter(
        patientId=request.user.id,
        status=True,
    ).exclude(
        prescription='',
    ).order_by('-id')
    return render(
        request,
        'hospital/patient_prescriptions.html',
        {'prescriptions': prescriptions, 'patient': patient},
    )



@login_required(login_url='patientlogin')
@user_passes_test(is_patient)
def patient_discharge_view(request):
    patient=models.Patient.objects.get(user_id=request.user.id) #for profile picture of patient in sidebar
    dischargeDetails=models.PatientDischargeDetails.objects.all().filter(patientId=patient.id).order_by('-id')[:1]
    patientDict=None
    if dischargeDetails:
        patientDict ={
        'is_discharged':True,
        'patient':patient,
        'patientId':patient.id,
        'patientName':patient.get_name,
        'assignedDoctorName':dischargeDetails[0].assignedDoctorName,
        'address':patient.address,
        'mobile':patient.mobile,
        'symptoms':patient.symptoms,
        'admitDate':patient.admitDate,
        'releaseDate':dischargeDetails[0].releaseDate,
        'daySpent':dischargeDetails[0].daySpent,
        'medicineCost':dischargeDetails[0].medicineCost,
        'roomCharge':dischargeDetails[0].roomCharge,
        'doctorFee':dischargeDetails[0].doctorFee,
        'OtherCharge':dischargeDetails[0].OtherCharge,
        'total':dischargeDetails[0].total,
        }
        print(patientDict)
    else:
        patientDict={
            'is_discharged':False,
            'patient':patient,
            'patientId':request.user.id,
        }
    return render(request,'hospital/patient_discharge.html',context=patientDict)




def aboutus_view(request):
    return render(request,'hospital/aboutus.html')

def contactus_view(request):
    sub = forms.ContactusForm()
    if request.method == 'POST':
        sub = forms.ContactusForm(request.POST)
        if sub.is_valid():
            email = sub.cleaned_data['Email']
            name=sub.cleaned_data['Name']
            message = sub.cleaned_data['Message']
            send_mail(str(name)+' || '+str(email),message,settings.EMAIL_HOST_USER, settings.EMAIL_RECEIVING_USER, fail_silently = False)
            return render(request, 'hospital/contactussuccess.html')
    return render(request, 'hospital/contactus.html', {'form':sub})

# Symptoms list (same as in Flask app)
symptoms_list = [
    "itching", "skin_rash", "nodal_skin_eruptions", "continuous_sneezing", "shivering", "chills", "joint_pain",
    "stomach_pain", "acidity", "ulcers_on_tongue", "muscle_wasting", "vomiting", "burning_micturition",
    "spotting_urination", "fatigue", "weight_gain", "anxiety", "cold_hands_and_feets", "mood_swings",
    "weight_loss", "restlessness", "lethargy", "patches_in_throat", "irregular_sugar_level", "cough",
    "high_fever", "sunken_eyes", "breathlessness", "sweating", "dehydration", "indigestion", "headache",
    "yellowish_skin", "dark_urine", "nausea", "loss_of_appetite", "pain_behind_the_eyes", "back_pain",
    "constipation", "abdominal_pain", "diarrhoea", "mild_fever", "yellow_urine", "yellowing_of_eyes",
    "acute_liver_failure", "fluid_overload", "swelling_of_stomach", "swelled_lymph_nodes", "malaise",
    "blurred_and_distorted_vision", "phlegm", "throat_irritation", "redness_of_eyes", "sinus_pressure",
    "runny_nose", "congestion", "chest_pain", "weakness_in_limbs", "fast_heart_rate",
    "pain_during_bowel_movements", "pain_in_anal_region", "bloody_stool", "irritation_in_anus", "neck_pain",
    "dizziness", "cramps", "bruising", "obesity", "swollen_legs", "swollen_blood_vessels",
    "puffy_face_and_eyes", "enlarged_thyroid", "brittle_nails", "swollen_extremeties", "excessive_hunger",
    "extra_marital_contacts", "drying_and_tingling_lips", "slurred_speech", "knee_pain", "hip_joint_pain",
    "muscle_weakness", "stiff_neck", "swelling_joints", "movement_stiffness", "spinning_movements",
    "loss_of_balance", "unsteadiness", "weakness_of_one_body_side", "loss_of_smell", "bladder_discomfort",
    "foul_smell_of_urine", "continuous_feel_of_urine", "passage_of_gases", "internal_itching",
    "toxic_look_(typhos)", "depression", "irritability", "muscle_pain", "altered_sensorium",
    "red_spots_over_body", "belly_pain", "abnormal_menstruation", "dischromic_patches",
    "watering_from_eyes", "increased_appetite", "polyuria", "family_history", "mucoid_sputum",
    "rusty_sputum", "lack_of_concentration", "visual_disturbances", "receiving_blood_transfusion",
    "receiving_unsterile_injections", "coma", "stomach_bleeding", "distention_of_abdomen",
    "history_of_alcohol_consumption", "fluid_overload", "blood_in_sputum", "prominent_veins_on_calf",
    "palpitations", "painful_walking", "pus_filled_pimples", "blackheads", "scurring", "skin_peeling",
    "silver_like_dusting", "small_dents_in_nails", "inflammatory_nails", "blister",
    "red_sore_around_nose", "yellow_crust_ooze"
]
def generate_health_data():
    """Generate simulated health data"""
    return {
        "temperature": round(random.uniform(97, 99), 1),  # Converting to Fahrenheit
        "humidity": round(random.uniform(30, 50), 1),
        "pulse": random.randint(60, 100),
        "timestamp": datetime.now().isoformat()
    }

@ensure_csrf_cookie
def predict_disease_view(request):
    return render(request, 'hospital/predict_disease.html', {'symptoms_list': symptoms_list})

@csrf_protect
def make_prediction(request):
    """API endpoint for disease prediction"""
    if request.method == 'POST':
        try:
            # Parse the JSON data from request
            data = json.loads(request.body)
            selected_symptoms = data.get('symptoms', [])
            
            # Create a zero vector for all symptoms
            symptom_vector = np.zeros(len(symptoms_list))
            
            # Set 1 for each selected symptom
            for symptom in selected_symptoms:
                if symptom in symptoms_list:
                    index = symptoms_list.index(symptom)
                    symptom_vector[index] = 1
            
            # Load model and make prediction
            model = joblib.load('disease_prediction_model.joblib')
            prediction = model.predict([symptom_vector])[0]
            probability = model.predict_proba([symptom_vector]).max()
            
            return JsonResponse({
                'disease': prediction,
                'confidence': float(probability),
                'timestamp': datetime.now().isoformat()
            })
            
        except Exception as e:
            return JsonResponse({
                'error': 'Prediction failed',
                'message': str(e)
            }, status=500)
    
    return JsonResponse({
        'error': 'Invalid request method',
        'message': 'This endpoint only accepts POST requests'
    }, status=405)

def get_vitals(request):
    """Generate and return simulated vital signs data"""
    try:
        # Generate realistic vital signs data
        vitals_data = {
            "temperature": round(random.uniform(97.0, 99.0), 1),  # Normal body temperature range in Fahrenheit
            "humidity": round(random.uniform(30, 50), 1),  # Normal room humidity range
            "pulse": round(random.uniform(60, 100), 0),  # Normal heart rate range
            "timestamp": datetime.now().isoformat()
        }
        
        return JsonResponse(vitals_data)
    except Exception as e:
        return JsonResponse({
            'error': 'Failed to generate vital signs',
            'message': str(e)
        }, status=500)

# Make sure this is added alongside your existing views
@ensure_csrf_cookie
def predict_disease_view(request):
    return render(request, 'hospital/predict_disease.html', {'symptoms_list': symptoms_list})

@csrf_protect
def make_prediction(request):
    if request.method == 'POST':
        try:
            # Parse the JSON data from request
            data = json.loads(request.body)
            selected_symptoms = data.get('symptoms', [])
            
            feature_names = _get_feature_names()
            symptom_vector = _vectorize_symptoms(selected_symptoms)
            x_df = pd.DataFrame([symptom_vector], columns=feature_names)
            model = _get_model()
            prediction = model.predict(x_df)[0]
            probability = model.predict_proba(x_df).max()

            if request.user.is_authenticated and is_patient(request.user):
                logger.log_activity(
                    user=request.user,
                    log_type='PATIENT_ACTION',
                    action_category='PREDICTION',
                    action_description='Disease prediction generated for patient performance comparison',
                    request=request,
                    target_model='Patient',
                    target_id=models.Patient.objects.filter(user_id=request.user.id).values_list('id', flat=True).first(),
                    metadata={
                        'predicted_disease': str(prediction),
                        'confidence': float(probability),
                        'symptoms': selected_symptoms,
                    }
                )
            
            return JsonResponse({
                'disease': prediction,
                'confidence': float(probability),
                'timestamp': datetime.now().isoformat()
            })
            
        except Exception as e:
            return JsonResponse({
                'error': 'Prediction failed',
                'message': str(e)
            }, status=500)
    
    return JsonResponse({
        'error': 'Invalid request method',
        'message': 'This endpoint only accepts POST requests'
    }, status=405)

# ===================== ML Explainability Helpers & APIs (SHAP / LIME) =====================

# Cache model and background data to avoid reloading on every request
_CACHED_MODEL = None
_CACHED_BG_X = None
_CACHED_FEATURE_NAMES = None

def _project_path(filename: str) -> str:
    """Resolve a file path relative to project base directory with fallbacks."""
    candidates = []
    try:
        # Typical Django setting
        base = getattr(settings, 'BASE_DIR', None)
        if base:
            candidates.append(os.path.join(base, filename))
    except Exception:
        pass
    # Workspace root fallback (manage.py location)
    candidates.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', filename)))
    # CWD fallback
    candidates.append(filename)
    for p in candidates:
        if os.path.exists(p):
            return p
    # Return last candidate even if missing; callers will handle errors
    return candidates[-1]


def _get_model():
    global _CACHED_MODEL
    if _CACHED_MODEL is not None:
        return _CACHED_MODEL
    model_path = _project_path('disease_prediction_model.joblib')
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore', category=InconsistentVersionWarning)
        _CACHED_MODEL = joblib.load(model_path)
    return _CACHED_MODEL


def _dedupe(seq):
    seen = set()
    out = []
    for x in seq:
        if x not in seen:
            out.append(x)
            seen.add(x)
    return out


def _get_feature_names():
    """Canonical feature names/order expected by the model/explainers.

    Preference order:
    1) model.feature_names_in_ (from scikit-learn if trained on DataFrame)
    2) deduped symptoms_list (preserve original order, remove duplicates)
    """
    global _CACHED_FEATURE_NAMES
    if _CACHED_FEATURE_NAMES is not None:
        return _CACHED_FEATURE_NAMES
    try:
        model = _get_model()
        if hasattr(model, 'feature_names_in_') and getattr(model, 'feature_names_in_') is not None:
            _CACHED_FEATURE_NAMES = [str(n) for n in list(model.feature_names_in_)]
            return _CACHED_FEATURE_NAMES
    except Exception:
        pass
    _CACHED_FEATURE_NAMES = _dedupe(list(symptoms_list))
    return _CACHED_FEATURE_NAMES


def _load_training_background(max_samples: int = 200):
    """Load Training.csv and return background feature matrix aligned to symptoms_list order."""
    global _CACHED_BG_X
    if _CACHED_BG_X is not None:
        return _CACHED_BG_X

    csv_path = _project_path('Training.csv')
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"Training data not found at {csv_path}")

    df = pd.read_csv(csv_path)
    feature_names = _get_feature_names()
    # Identify feature columns present in CSV intersecting with canonical feature names
    present_cols = [c for c in feature_names if c in df.columns]
    # Build X with available columns
    X = df[present_cols].copy()
    # Cast to numeric and fill na
    X = X.apply(pd.to_numeric, errors='coerce').fillna(0.0)
    # Add any missing features as zeros
    for s in feature_names:
        if s not in X.columns:
            X[s] = 0.0
    # Reorder strictly to canonical feature order
    X = X[feature_names]

    # Sample for performance
    if len(X) > max_samples:
        X = X.sample(n=max_samples, random_state=42)
    _CACHED_BG_X = X.values
    return _CACHED_BG_X


def _vectorize_symptoms(selected_symptoms):
    """Create feature vector of length len(symptoms_list) from selected symptom names."""
    feature_names = _get_feature_names()
    idx_map = {name: i for i, name in enumerate(feature_names)}
    vec = np.zeros(len(feature_names), dtype=float)
    for s in selected_symptoms:
        i = idx_map.get(s)
        if i is not None:
            vec[i] = 1.0
    return vec


@csrf_protect
def explain_with_shap(request):
    """Return SHAP explanation for a prediction.

    Request JSON schema:
    { "symptoms": ["headache", ...], "top_k": 10 }
    Response JSON includes predicted disease, confidence, and top feature contributions.
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Invalid request method', 'message': 'Use POST'}, status=405)

    try:
        payload = json.loads(request.body or '{}')
        selected = payload.get('symptoms', [])
        top_k = int(payload.get('top_k', 10))

        # Build instance vector and run prediction with DataFrame for column alignment
        x = _vectorize_symptoms(selected)
        model = _get_model()
        feature_names = _get_feature_names()
        x_df = pd.DataFrame([x], columns=feature_names)
        proba = model.predict_proba(x_df)[0]
        pred_idx = int(np.argmax(proba))
        pred_name = str(getattr(model, 'classes_', [])[pred_idx]) if hasattr(model, 'classes_') else None

        # Prepare background and SHAP explainer
        try:
            import shap  # Lazy import
        except Exception as ie:
            return JsonResponse({'error': 'SHAP not available', 'message': str(ie)}, status=500)

        bg = _load_training_background()
        # Build DataFrame background for SHAP to preserve feature names
        bg_df = pd.DataFrame(bg, columns=feature_names)
        # Use model directly and request probability output for clearer attributions
        explainer = shap.Explainer(model, bg_df, model_output='probability')
        explanation = explainer(x_df)

        # Extract SHAP values for the predicted class
        values = np.array(explanation.values)
        base_values = np.array(explanation.base_values)

        # values shape expected: (1, n_features, n_classes)
        if values.ndim == 3:
            shap_vals = values[0, :, pred_idx]
            base_val = float(base_values[0, pred_idx]) if base_values.ndim == 2 else float(base_values[pred_idx])
        elif values.ndim == 2:  # sometimes (1, n_features)
            shap_vals = values[0, :]
            base_val = float(base_values[0]) if base_values.ndim >= 1 else float(base_values)
        else:
            shap_vals = values
            base_val = float(base_values) if np.size(base_values) == 1 else float(np.ravel(base_values)[0])

        # Package top-k contributions
        feats = []
        feature_names = _get_feature_names()
        for idx, sv in enumerate(shap_vals):
            v = float(sv)
            present = float(x[idx]) >= 0.5
            feats.append({
                'feature': feature_names[idx],
                'value': float(x[idx]),
                'shap_value': v,
                'impact': v,
                'magnitude': abs(v),
                'present': present,
                'direction': 'supports' if v >= 0 else 'against'
            })
        feats_sorted = sorted(feats, key=lambda d: abs(d['shap_value']), reverse=True)
        feats_top = feats_sorted[:max(1, top_k)]

        return JsonResponse({
            'disease': pred_name,
            'confidence': float(proba[pred_idx]),
            'explanation': {
                'method': 'shap',
                'base_value': base_val,
                'top_features': feats_top,
            },
            'timestamp': datetime.now().isoformat()
        })

    except FileNotFoundError as fnf:
        return JsonResponse({'error': 'Training data missing', 'message': str(fnf)}, status=500)
    except Exception as e:
        return JsonResponse({'error': 'SHAP explanation failed', 'message': str(e)}, status=500)


@csrf_protect
def explain_with_lime(request):
    """Return LIME explanation for a prediction.

    Request JSON schema:
    { "symptoms": ["headache", ...], "top_k": 10 }
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Invalid request method', 'message': 'Use POST'}, status=405)

    try:
        payload = json.loads(request.body or '{}')
        selected = payload.get('symptoms', [])
        top_k = int(payload.get('top_k', 10))

        x = _vectorize_symptoms(selected)
        model = _get_model()
        feature_names = _get_feature_names()
        x_df = pd.DataFrame([x], columns=feature_names)
        proba = model.predict_proba(x_df)[0]
        pred_idx = int(np.argmax(proba))
        pred_name = str(getattr(model, 'classes_', [])[pred_idx]) if hasattr(model, 'classes_') else None

        try:
            from lime.lime_tabular import LimeTabularExplainer  # Lazy import
        except Exception as ie:
            return JsonResponse({'error': 'LIME not available', 'message': str(ie)}, status=500)

        bg = _load_training_background()
        feature_names = _get_feature_names()
        class_names = [str(c) for c in getattr(model, 'classes_', [])] or None
        explainer = LimeTabularExplainer(
            bg,
            feature_names=feature_names,
            class_names=class_names,
            mode='classification',
            discretize_continuous=False,
        )
        # Wrap model.predict_proba to accept numpy arrays and convert to DataFrame with correct columns
        def model_proba_np(arr: np.ndarray):
            df = pd.DataFrame(arr, columns=feature_names)
            return model.predict_proba(df)
        exp = explainer.explain_instance(x, model_proba_np, num_features=max(1, top_k))

        # Extract contributions for predicted class
        try:
            local_map = exp.as_map()[pred_idx]
            contributions = [
                {
                    'feature': feature_names[idx],
                    'value': float(x[idx]),
                    'weight': float(weight)
                }
                for idx, weight in local_map
            ]
        except Exception:
            # Fallback to string list if indexed map isn't available
            contributions = [
                {'feature_clause': str(f), 'weight': float(w)}
                for f, w in exp.as_list()
            ]

        return JsonResponse({
            'disease': pred_name,
            'confidence': float(proba[pred_idx]),
            'explanation': {
                'method': 'lime',
                'top_features': contributions,
            },
            'timestamp': datetime.now().isoformat()
        })

    except FileNotFoundError as fnf:
        return JsonResponse({'error': 'Training data missing', 'message': str(fnf)}, status=500)
    except Exception as e:
        return JsonResponse({'error': 'LIME explanation failed', 'message': str(e)}, status=500)


# ===================== Medical Image Classification =====================

MODEL_CACHE = {}

def _get_model_path(filename):
    return os.path.join(settings.BASE_DIR, filename)


def _load_model(filename):
    if filename not in MODEL_CACHE:
        model_path = _get_model_path(filename)
        # These legacy .h5 models were saved with older Sequential configs that
        # serialize input_shape on the first layer. Loading still works, but
        # recent Keras versions emit a deprecation warning every time.
        with warnings.catch_warnings():
            warnings.filterwarnings(
                'ignore',
                message=r".*Do not pass an `input_shape`/`input_dim` argument to a layer.*",
                category=UserWarning,
            )
            try:
                MODEL_CACHE[filename] = tf.keras.models.load_model(model_path, compile=False)
            except Exception as e:
                # Retry with custom_objects if legacy H5 model uses serialized Softmax activation
                if 'Softmax' in str(e):
                    MODEL_CACHE[filename] = tf.keras.models.load_model(
                        model_path,
                        compile=False,
                        custom_objects={
                            'Softmax': tf.keras.layers.Softmax,
                            'softmax': tf.keras.activations.softmax,
                        }
                    )
                else:
                    raise
    return MODEL_CACHE[filename]


def _preprocess_medical_image(img, target_size=(52, 52)):
    """Normalize image data for model input and ensure RGB shape."""
    if img is None:
        raise ValueError('No image data provided for classification')

    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2RGB)
    elif img.ndim == 3 and img.shape[2] == 4:
        img = cv2.cvtColor(img, cv2.COLOR_BGRA2RGB)
    elif img.ndim == 3 and img.shape[2] == 3:
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    else:
        raise ValueError(f'Unsupported image shape: {img.shape}')

    img = cv2.resize(img, target_size, interpolation=cv2.INTER_AREA)
    img = img.astype('float32') / 255.0
    return img


@ensure_csrf_cookie
def medical_image_classification_view(request):
    """Render the medical image classification page"""
    return render(request, 'hospital/medical_image_classification.html')


def classify_medical_image(img):
    """Main classification function that determines image category and provides specific analysis"""
    im = _preprocess_medical_image(img)
    
    # Load the main classification model
    model = _load_model("all-in-one.h5")
    result = model.predict(np.expand_dims(im, axis=0))
    a = int(np.argmax(result, axis=1)[0])
    
    if a == 0:
        return "Provide the medical Imaging of the mentioned categories", ""
    elif a == 1:
        return bone_net(im)
    elif a == 2:
        return brain_net(im)
    elif a == 3:
        return eye_net(im)
    elif a == 4:
        return kidney_net(im)
    elif a == 5:
        return chest_net(im)
    elif a == 6:
        return skin_net(im)
    
    return "Classification failed", "Please try again with a clearer image"


def bone_net(img):
    """Bone fracture detection"""
    lt = ["Normal", 'Fractured']
    model = _load_model("fracture.h5")
    result = model.predict(np.array([img]))
    ans = np.argmax(result)
    
    if ans == 0:
        a = "Normal"
        b = "There is no bone fracture detected"
    else:
        a = "Fractured"
        b = "There is bone fracture.\nConsult doctor immediately\nApply ice: Apply ice to the affected area to reduce swelling and pain. Wrap the ice in a cloth or towel and apply it to the area for 15-20 minutes at a time, several times a day."
    
    return a, b


def brain_net(img):
    """Brain tumor detection"""
    lt = ['pituitary', 'notumor', 'meningioma', 'glioma']
    model = _load_model("brain.h5")
    result = model.predict(np.array([img]))
    ans = np.argmax(result)
    
    if ans == 3:
        b = "Glioma: Can range from low-grade (mild) to high-grade (severe)."
        c = "\n\nAvoid activities that could cause head injury, such as contact sports.\nTake steps to manage seizures, which can be a common symptom of gliomas.\nAvoid exposure to radiation, as this can increase the risk of developing a glioma.\nTake steps to reduce stress, which can exacerbate symptoms and affect overall health.\nWork with a healthcare provider to manage any other underlying medical conditions that could impact treatment."
    elif ans == 2:
        b = "Meningioma: Most are low-grade."
        c = "\n\nAvoid activities that could cause head injury, such as contact sports.\nWork with a healthcare provider to manage any underlying medical conditions, such as high blood pressure, that could impact treatment.\nBe aware of potential symptoms, such as headaches or changes in vision, and seek medical attention promptly if they occur.\nTake steps to reduce stress, which can exacerbate symptoms and affect overall health.\nFollow a healthy lifestyle, including a balanced diet, regular exercise, and adequate sleep."
    elif ans == 1:
        b = "No tumor: N/A \n\n Enjoy the Life"
        c = "No Tumor has been detected \n Follow the precautions be healthy"
    else:  # ans == 0
        b = "Pituitary: Can be either benign or malignant."
        c = "\n\n Work with a healthcare provider to manage any underlying medical conditions, such as diabetes, that could impact treatment.\nBe aware of potential symptoms, such as headaches or changes in vision, and seek medical attention promptly if they occur.\nFollow a healthy lifestyle, including a balanced diet, regular exercise, and adequate sleep.\nTake steps to manage any hormonal imbalances that may result from the tumor.\nAvoid exposure to radiation, as this can increase the risk of developing pituitary tumors"
    
    return b, c


def chest_net(img):
    """Chest X-ray pneumonia detection"""
    lt = ['PNEUMONIA', 'NORMAL']
    model = _load_model("chest.h5")
    result = model.predict(np.array([img]))
    ans = np.argmax(result)
    
    if ans == 0:
        d = "Might be you are affected by pneumonia"
        e = "Vaccination is the best protection against pneumonia."
    else:
        d = "Normal"
        e = "Practice good hygiene by washing your hands frequently and avoiding touching your face"
    
    return d, e


def eye_net(img):
    """Eye disease detection"""
    lt = ['glaucoma', 'normal', 'diabetic_retinopathy', 'cataract']
    model = _load_model("eye.h5")
    result = model.predict(np.array([img]))
    ans = np.argmax(result)
    
    if ans == 3:
        f = "You are affected by Cataract"
        g = 'Protect your eyes from harmful UV rays with sunglasses or a hat.'
    elif ans == 2:
        f = "Diabetic Retinopathy"
        g = 'Control your blood sugar levels to prevent diabetic retinopathy.'
    elif ans == 1:
        f = "Normal condition"
        g = 'You are in normal condition, maintain same'
    else:  # ans == 0
        f = 'Glaucoma detected'
        g = "Follow your doctor's instructions for taking glaucoma medications."
    
    return f, g


def kidney_net(img):
    """Kidney disease detection"""
    lt = ['Cyst', 'Tumor', 'Stone', 'Normal']
    model = _load_model("kidney.h5")
    result = model.predict(np.array([img]))
    ans = np.argmax(result)
    
    if ans == 0:
        h = "Cyst"
        i = "Avoid drinking alcohol, as it can irritate the kidneys and cause cysts to form.\nMaintain a healthy weight to reduce the risk of developing cysts."
    elif ans == 1:
        h = "Tumor"
        i = "Quit smoking to reduce the risk of kidney tumors.\nMaintain a healthy diet, rich in fruits and vegetables, to prevent the development of tumors.\nStay physically active to reduce the risk of developing tumors."
    elif ans == 2:
        h = "Stone"
        i = "Drink plenty of water to prevent the formation of kidney stones.\nLimit your intake of salt and animal protein to reduce the risk of developing stones.\nEat a diet rich in fruits and vegetables to prevent the formation of stones."
    else:  # ans == 3
        h = "Normal"
        i = "You are in normal condition\nBe safe"
    
    return h, i


def skin_net(img):
    """Skin lesion classification"""
    lt = ['pigmented benign keratosis', 'melanoma', 'vascular lesion', 'actinic keratosis', 
          'squamous cell carcinoma', 'basal cell carcinoma', 'seborrheic keratosis', 
          'dermatofibroma', 'nevus']
    model = _load_model("skin.h5")
    result = model.predict(np.array([img]))
    ans = np.argmax(result)
    
    conditions = {
        0: ("Pigmented benign keratosis", "Protect your eyes from excessive exposure to sunlight or other sources of UV radiation.\nAvoid rubbing or scratching the affected area to prevent irritation or injury."),
        1: ("Melanoma", "Regular eye exams with a qualified healthcare professional can help detect early signs of melanoma in the eye.\nWearing UV-protective eyewear and avoiding prolonged exposure to sunlight can help reduce the risk of developing melanoma in the eye."),
        2: ("Vascular lesion", "Vascular lesions in the eye can be fragile and prone to bleeding, so it is important to avoid any activities that can increase intraocular pressure, such as heavy lifting or straining."),
        3: ("Actinic keratosis", "Protect your eyes from UV radiation by wearing UV-blocking sunglasses or a hat with a brim.\nAvoid prolonged exposure to sunlight, especially during peak hours when the sun's rays are strongest."),
        4: ("Squamous cell carcinoma", "Avoid smoking and limit alcohol consumption as they increase the risk of developing squamous cell carcinoma in the eye."),
        5: ("Basal cell carcinoma", "Wear protective eyewear.\nMonitor your skin for any changes or abnormalities."),
        6: ("Seborrheic keratosis", "Seborrheic keratosis near the eye should be examined by a healthcare professional to rule out the possibility of malignant growth.\nAvoid rubbing or scratching the affected area around the eye to prevent irritation or injury."),
        7: ("Dermatofibroma", "Avoid scratching or picking at the dermatofibroma to prevent infection and further irritation.\nProtect the dermatofibroma from direct sunlight or excessive heat exposure to prevent discoloration or changes in texture."),
        8: ("Nevus", "Regularly monitor the nevus and report any changes to your healthcare provider.\nProtect your eyes from excessive sun exposure by wearing sunglasses and a hat with a brim.")
    }
    
    l, m = conditions.get(ans, ("Unknown condition", "Please consult with a healthcare professional."))
    return l, m


@csrf_protect
def classify_medical_image_api(request):
    """API endpoint for medical image classification"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Invalid request method'}, status=405)
    
    try:
        data = json.loads(request.body)
        image_base64 = data.get('image_base64')
        image_data = data.get('image_data', [])
        width = int(data.get('width', 52))
        height = int(data.get('height', 52))

        img_rgb = None

        if image_base64:
            header, encoded = image_base64.split(',', 1) if ',' in image_base64 else (None, image_base64)
            decoded = base64.b64decode(encoded)
            img_array = np.frombuffer(decoded, dtype=np.uint8)
            img = cv2.imdecode(img_array, cv2.IMREAD_UNCHANGED)
            if img is None:
                raise ValueError('Unable to decode image from base64 data')
            if img.ndim == 2:
                img_rgb = cv2.cvtColor(img, cv2.COLOR_GRAY2RGB)
            elif img.ndim == 3 and img.shape[2] == 4:
                img_rgb = cv2.cvtColor(img, cv2.COLOR_BGRA2RGB)
            elif img.ndim == 3 and img.shape[2] == 3:
                img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            else:
                raise ValueError(f'Unsupported decoded image shape: {img.shape}')
        elif image_data:
            pixels = np.array(image_data, dtype=np.uint8)
            expected_rgba = width * height * 4
            expected_rgb = width * height * 3

            if pixels.size == expected_rgba:
                img_array = pixels.reshape((height, width, 4))
                img_rgb = img_array[:, :, :3]
            elif pixels.size == expected_rgb:
                img_rgb = pixels.reshape((height, width, 3))
            elif pixels.size == width * height:
                img_gray = pixels.reshape((height, width))
                img_rgb = cv2.cvtColor(img_gray, cv2.COLOR_GRAY2RGB)
            else:
                raise ValueError(f'Invalid image payload size: {pixels.size}, expected {expected_rgb} or {expected_rgba}')
        else:
            raise ValueError('No image payload received')

        classification, recommendations = classify_medical_image(img_rgb)
        
        # Log medical image classification
        logger.log_activity(
            user=request.user if request.user.is_authenticated else None,
            log_type='SYSTEM_ACTION',
            action_category='MEDICAL_ANALYSIS',
            action_description='Medical image classification',
            request=request,
            metadata={
                'classification_result': classification,
                'image_dimensions': f"{width}x{height}",
                'classification_time': datetime.now().isoformat(),
                'has_recommendations': len(recommendations) > 0,
                'user_authenticated': request.user.is_authenticated
            }
        )
        
        return JsonResponse({
            'classification': classification,
            'medical_info': classification,
            'recommendations': recommendations,
            'timestamp': datetime.now().isoformat()
        })
        
    except Exception as e:
        import traceback
        tb = traceback.format_exc()
        print('Medical image classification exception:')
        print(tb)
        return JsonResponse({
            'error': 'Classification failed',
            'message': str(e),
            'traceback': tb
        }, status=500)


@csrf_protect
def medical_assistant_api(request):
    """Structured AI medical assistant endpoint backed by local RAG context."""
    if request.method != 'POST':
        return JsonResponse({
            'error': 'Invalid request method',
            'message': 'This endpoint only accepts POST requests'
        }, status=405)

    try:
        payload = json.loads(request.body or '{}')
        symptoms = payload.get('symptoms', []) or []
        patient_name = payload.get('patient_name', '').strip()
        predicted_disease = payload.get('predicted_disease', '').strip()
        confidence = float(payload.get('confidence', 0.0) or 0.0)
        vitals = payload.get('vitals', {}) or {}
        question = payload.get('question', '').strip()

        if not predicted_disease:
            return JsonResponse({
                'error': 'Missing prediction context',
                'message': 'predicted_disease is required'
            }, status=400)

        assistant = get_medical_assistant()
        response_payload = assistant.build_case_response(
            patient_name=patient_name,
            symptoms=symptoms,
            predicted_disease=predicted_disease,
            confidence=confidence,
            vitals=vitals,
            question=question,
        )

        if request.user.is_authenticated:
            logger.log_activity(
                user=request.user,
                log_type='PATIENT_ACTION',
                action_category='PREDICTION',
                action_description='Used AI medical assistant',
                request=request,
                metadata={
                    'predicted_disease': predicted_disease,
                    'symptom_count': len(symptoms),
                    'has_followup_question': bool(question),
                }
            )

        return JsonResponse({
            **response_payload,
            'timestamp': datetime.now().isoformat()
        })

    except Exception as e:
        return JsonResponse({
            'error': 'Assistant request failed',
            'message': str(e)
        }, status=500)


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def predictive_analytics_api(request):
    try:
        analytics = build_predictive_analytics_snapshot()
        return JsonResponse(analytics)
    except Exception as e:
        return JsonResponse({
            'error': 'Predictive analytics failed',
            'message': str(e)
        }, status=500)


# ========================
# BLOCKCHAIN ADMIN VIEWS
# ========================

@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_blockchain_view(request):
    """Admin view for blockchain configuration and management"""
    from .models import BlockchainConfig
    from .blockchain_service import BlockchainService
    
    # Get current blockchain configuration
    config = BlockchainConfig.objects.filter(is_active=True).first()
    
    # Initialize context
    context = {
        'config': config,
        'is_connected': False,
        'network_info': {},
        'error': None
    }
    
    # Test blockchain connection if config exists
    if config:
        try:
            service = BlockchainService()
            network_info = service.get_network_info()
            context.update({
                'is_connected': True,
                'network_info': network_info
            })
        except Exception as e:
            context['error'] = str(e)
    
    # Handle POST request for configuration updates
    if request.method == 'POST':
        try:
            from .forms import BlockchainConfigForm
            form = BlockchainConfigForm(request.POST, instance=config)
            if form.is_valid():
                # Deactivate other configs
                BlockchainConfig.objects.all().update(is_active=False)
                
                new_config = form.save(commit=False)
                new_config.is_active = True
                
                # Encrypt private key if provided
                private_key = request.POST.get('private_key')
                if private_key:
                    encrypted_key = BlockchainService.encrypt_private_key(private_key)
                    new_config.private_key_encrypted = encrypted_key
                
                new_config.save()
                
                # Log the configuration change
                from .logging_service import HybridLogger
                HybridLogger.log_activity(
                    user=request.user,
                    log_type='ADMIN_ACTION',
                    action_category='UPDATE',
                    action_description='Updated blockchain configuration',
                    request=request
                )
                
                return redirect('admin-blockchain')
                
        except Exception as e:
            context['error'] = f"Configuration failed: {str(e)}"
    
    return render(request, 'hospital/admin_blockchain.html', context)


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_verify_view(request):
    """Admin view for log verification and blockchain monitoring"""
    from .models import ActivityLog, LogBatch, BlockchainConfig
    from .logging_service import HybridLogger
    
    # Get recent activity logs
    recent_logs = ActivityLog.objects.all().order_by('-timestamp')[:50]
    
    # Get recent log batches
    recent_batches = LogBatch.objects.all().order_by('-created_at')[:20]
    
    # Get blockchain configuration
    config = BlockchainConfig.objects.filter(is_active=True).first()
    
    # Calculate statistics
    total_logs = ActivityLog.objects.count()
    total_batches = LogBatch.objects.count()
    verified_batches = LogBatch.objects.exclude(blockchain_tx_hash__isnull=True).count()
    pending_logs = ActivityLog.objects.filter(merkle_root__isnull=True).count()
    
    # Test batch verification
    verification_results = []
    if request.GET.get('verify_recent'):
        try:
            for batch in recent_batches[:5]:  # Verify last 5 batches
                is_valid = HybridLogger.verify_batch_integrity(batch)
                verification_results.append({
                    'batch': batch,
                    'is_valid': is_valid
                })
        except Exception as e:
            verification_results = [{'error': str(e)}]
    
    context = {
        'recent_logs': recent_logs,
        'recent_batches': recent_batches,
        'config': config,
        'total_logs': total_logs,
        'total_batches': total_batches,
        'verified_batches': verified_batches,
        'pending_logs': pending_logs,
        'verification_results': verification_results,
        'verification_percentage': round((verified_batches / total_batches * 100) if total_batches > 0 else 0, 2)
    }
    
    # Log access to verification dashboard
    HybridLogger.log_activity(
        user=request.user,
        log_type='ADMIN_ACTION',
        action_category='VIEW',
        action_description='Accessed log verification dashboard',
        request=request
    )
    
    return render(request, 'hospital/admin_verify.html', context)


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_retry_batch_view(request, batch_id):
    """Retry blockchain submission for a specific batch"""
    from .models import LogBatch
    from .blockchain_service import BlockchainService, InsufficientFundsError, NetworkError, ContractError
    from django.contrib import messages
    from django.shortcuts import redirect
    
    try:
        batch = LogBatch.objects.get(batch_id=batch_id)
        
        # Check if batch is in a retryable state
        if batch.verification_status not in ['INSUFFICIENT_FUNDS', 'NETWORK_ERROR', 'CONTRACT_ERROR', 'FAILED']:
            messages.warning(request, f"Batch {batch_id} is not in a retryable state (status: {batch.verification_status})")
            return redirect('admin-verify')
        
        # Attempt to retry blockchain submission
        try:
            service = BlockchainService()
            tx_hash = service.submit_log_hash(batch.merkle_root)
            
            batch.blockchain_tx_hash = tx_hash
            batch.verification_status = 'CONFIRMED'
            batch.error_message = None
            batch.save()
            
            # Log successful retry
            HybridLogger.log_activity(
                user=request.user,
                log_type='ADMIN_ACTION',
                action_category='UPDATE',
                action_description=f'Successfully retried blockchain submission for batch {batch_id}',
                request=request,
                target_model='LogBatch',
                target_id=batch_id
            )
            
            messages.success(request, f'✅ Batch {batch_id} successfully submitted to blockchain! Transaction: {tx_hash[:20]}...')
            
        except InsufficientFundsError as e:
            batch.verification_status = 'INSUFFICIENT_FUNDS'
            batch.error_message = str(e)
            batch.save()
            
            messages.error(request, f'💰 Insufficient MATIC funds for batch {batch_id}. Need {e.required/10**18:.6f} MATIC, have {e.balance/10**18:.6f} MATIC. Get free testnet MATIC at https://faucet.polygon.technology/')
            
        except NetworkError as e:
            batch.verification_status = 'NETWORK_ERROR'
            batch.error_message = str(e)
            batch.save()
            
            messages.error(request, f'🌐 Network error for batch {batch_id}: {str(e)}')
            
        except ContractError as e:
            batch.verification_status = 'CONTRACT_ERROR'
            batch.error_message = str(e)
            batch.save()
            
            messages.error(request, f'📄 Contract error for batch {batch_id}: {str(e)}')
            
        except Exception as e:
            batch.verification_status = 'FAILED'
            batch.error_message = str(e)
            batch.save()
            
            messages.error(request, f'❌ Failed to retry batch {batch_id}: {str(e)}')
    
    except LogBatch.DoesNotExist:
        messages.error(request, f'Batch {batch_id} not found.')
    
    return redirect('admin-verify')


def bmi_calculator_view(request):
    """BMI Calculator view"""
    bmi = None
    category = None
    height = request.POST.get('height', '')
    weight = request.POST.get('weight', '')
    if request.method == 'POST':
        try:
            height_m = float(height) / 100  # Convert cm to meters
            weight_kg = float(weight)
            
            if height_m > 0 and weight_kg > 0:
                bmi = round(weight_kg / (height_m ** 2), 2)
                
                if bmi < 18.5:
                    category = "Underweight"
                elif 18.5 <= bmi < 25:
                    category = "Normal weight"
                elif 25 <= bmi < 30:
                    category = "Overweight"
                else:
                    category = "Obese"
        except (ValueError, TypeError):
            pass
    
    return render(request, 'hospital/bmi_calculator.html', {
        'bmi': bmi,
        'category': category,
        'height': height,
        'weight': weight,
    })


# ========================
# BLOCKCHAIN ADMIN VIEWS
# ========================
