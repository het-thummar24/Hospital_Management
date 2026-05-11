from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.contrib import messages
from django.utils.dateparse import parse_date, parse_time
from datetime import date
from .forms import (
    BaseUserForm, PatientForm, DoctorUserForm, DoctorForm,
    AdminSigupForm, PatientAppointmentForm, DoctorScheduleForm,
    ContactusForm
)
from .models import Doctor, Patient, Appointment, AdminApproval
from django.utils import timezone


DEPARTMENT_RULES = {
    'Cardiologist': [
        'chest pain', 'heart', 'palpitation', 'blood pressure', 'shortness of breath',
        'breathlessness', 'high bp', 'low bp'
    ],
    'Dermatologists': [
        'rash', 'skin', 'itch', 'acne', 'eczema', 'allergy on skin', 'spots', 'hair loss'
    ],
    'Emergency Medicine Specialists': [
        'accident', 'injury', 'bleeding', 'fracture', 'burn', 'unconscious', 'severe pain',
        'emergency', 'poison'
    ],
    'Allergists/Immunologists': [
        'allergy', 'sneezing', 'hives', 'swelling', 'immune', 'asthma', 'wheezing'
    ],
    'Anesthesiologists': [
        'surgery pain', 'anesthesia', 'pain management', 'operation pain', 'nerve block'
    ],
    'Colon and Rectal Surgeons': [
        'colon', 'rectal', 'piles', 'hemorrhoid', 'constipation', 'fissure', 'bowel',
        'rectum'
    ],
}

URGENT_SYMPTOMS = [
    'chest pain', 'difficulty breathing', 'severe bleeding', 'unconscious',
    'stroke', 'poison', 'seizure', 'severe burn'
]


def is_admin_user(user):
    if not user.is_authenticated:
        return False
    return (
        user.is_superuser or
        user.groups.filter(name='Admin').exists() or
        AdminApproval.objects.filter(user=user, is_approved=True).exists()
    )


def get_approved_doctor(user):
    if not user.is_authenticated:
        return None
    return Doctor.objects.filter(user=user, is_approved=True, status=True).first()


def require_admin(request):
    if is_admin_user(request.user):
        return None
    request.session['alert_message'] = 'Access denied. Admin privileges required.'
    return redirect('home')


def get_schedule_from_post(request):
    appointment_date = parse_date(request.POST.get('appointment_date', ''))
    appointment_time = parse_time(request.POST.get('appointment_time', ''))

    if not appointment_date or not appointment_time:
        return None, None, 'Appointment date and time are required.'
    if appointment_date < date.today():
        return None, None, 'Appointment date cannot be in the past.'
    return appointment_date, appointment_time, None


def appointment_description_for(patient):
    symptoms = patient.symptoms or 'No symptoms provided'
    return f"Initial appointment after patient approval. Symptoms: {symptoms}"[:500]


def get_ai_recommendations(symptoms):
    symptoms = (symptoms or '').lower()
    scored_departments = []

    for department, keywords in DEPARTMENT_RULES.items():
        score = sum(1 for keyword in keywords if keyword in symptoms)
        if score:
            scored_departments.append((department, score))

    scored_departments.sort(key=lambda item: item[1], reverse=True)
    suggestions = [department for department, score in scored_departments[:3]]
    if not suggestions:
        suggestions = ['Emergency Medicine Specialists']

    urgent = any(keyword in symptoms for keyword in URGENT_SYMPTOMS)
    return suggestions, urgent

def home(request):
    return render(request, 'hospital/index.html', {
        'alert_message': request.session.pop('alert_message', None)
    })

def aboutus(request):
    return render(request, 'hospital/aboutus.html')

def contactus(request):
    if request.method == 'POST':
        form = ContactusForm(request.POST)
        if form.is_valid():
            messages.success(request, 'Your message has been sent successfully!')
            return redirect('contactus')
    else:
        form = ContactusForm()
    
    return render(request, 'hospital/contactus.html', {'form': form})


@login_required
def ai_assistant(request):
    symptoms = ''
    recommendations = []
    urgent = False

    patient = Patient.objects.filter(user=request.user).first()
    if patient:
        symptoms = patient.symptoms or ''

    if request.method == 'POST':
        symptoms = request.POST.get('symptoms', '').strip()
        recommendations, urgent = get_ai_recommendations(symptoms)
    elif symptoms:
        recommendations, urgent = get_ai_recommendations(symptoms)

    return render(request, 'hospital/ai_assistant.html', {
        'symptoms': symptoms,
        'recommendations': recommendations,
        'urgent': urgent,
        'can_book_appointment': bool(patient),
    })

# Authentication Views
def patientlogin(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            try:
                patient = Patient.objects.get(user=user)
                login(request, user)
                request.session['alert_message'] = 'Login successful!'
                return redirect('patient-dashboard')
            except Patient.DoesNotExist:
                request.session['alert_message'] = 'You are not registered as a patient.'
        else:
            request.session['alert_message'] = 'Invalid username or password.'
    return render(request, 'hospital/patientlogin.html')

def patientsignup(request):
    if request.method == 'POST':
        user_form = BaseUserForm(request.POST)
        patient_form = PatientForm(request.POST, request.FILES)
        if user_form.is_valid() and patient_form.is_valid():
            user = user_form.save()
            patient = patient_form.save(commit=False)
            patient.user = user
            patient.status = False
            patient.is_approved = False
            patient.save()
            login(request, user)
            request.session['alert_message'] = 'Signup successful! Your account is waiting for approval.'
            return redirect('patient-dashboard')
        else:
            request.session['alert_message'] = 'Please correct the errors below.'
    else:
        user_form = BaseUserForm()
        patient_form = PatientForm()
    return render(request, 'hospital/patientsignup.html', {
        'userForm': user_form,
        'patientForm': patient_form
    })

def adminlogin(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            request.session['alert_message'] = 'Login successful!'
            return redirect('admin-dashboard')
        else:
            request.session['alert_message'] = 'Invalid username or password.'
    return render(request, 'hospital/adminlogin.html')

def adminsignup(request):
    if request.method == 'POST':
        form = AdminSigupForm(request.POST)
        if form.is_valid():
            user = form.save()
            # Create admin approval entry
            AdminApproval.objects.create(user=user, is_approved=False)
            login(request, user)
            request.session['alert_message'] = 'Signup successful! A super admin must approve your admin access.'
            return redirect('home')
        else:
            request.session['alert_message'] = 'Please correct the errors below.'
    else:
        form = AdminSigupForm()
    return render(request, 'hospital/adminsignup.html', {'form': form})

def doctorlogin(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            try:
                doctor = Doctor.objects.get(user=user)
                login(request, user)
                request.session['alert_message'] = 'Login successful!'
                return redirect('doctor-dashboard')
            except Doctor.DoesNotExist:
                request.session['alert_message'] = 'You are not registered as a doctor.'
        else:
            request.session['alert_message'] = 'Invalid username or password.'
    return render(request, 'hospital/doctorlogin.html')

def doctorsignup(request):
    if request.method == 'POST':
        user_form = DoctorUserForm(request.POST)
        doctor_form = DoctorForm(request.POST, request.FILES)
        if user_form.is_valid() and doctor_form.is_valid():
            user = user_form.save()
            doctor = doctor_form.save(commit=False)
            doctor.user = user
            doctor.status = False
            doctor.is_approved = False
            doctor.save()
            login(request, user)
            request.session['alert_message'] = 'Signup successful! Your doctor profile is waiting for admin approval.'
            return redirect('doctor-dashboard')
        else:
            request.session['alert_message'] = 'Please correct the errors below.'
    else:
        user_form = DoctorUserForm()
        doctor_form = DoctorForm()
    return render(request, 'hospital/doctorsignup.html', {
        'userForm': user_form,
        'doctorForm': doctor_form
    })

# Patient Views
@login_required
def patient_dashboard(request):
    try:
        patient = Patient.objects.get(user=request.user)
        appointments = Appointment.objects.filter(patientId=patient.user.id).order_by('-createdDate')
        
        context = {
            'patient': patient,
            'appointments': appointments,
        }
        context['alert_message'] = request.session.pop('alert_message', None)
        return render(request, 'hospital/patient_dashboard.html', context)
    except Patient.DoesNotExist:
        request.session['alert_message'] = 'Patient profile not found. Please contact support.'
        return redirect('patientlogin')
    except Exception as e:
        # Fallback for any database field issues
        request.session['alert_message'] = f'Error loading dashboard: {str(e)}'
        return redirect('patientlogin')

@login_required
def book_appointment(request):
    try:
        patient = Patient.objects.get(user=request.user)
        
        if request.method == 'POST':
            form = PatientAppointmentForm(request.POST)
            
            if form.is_valid():
                appointment = form.save(commit=False)
                appointment.patientId = patient.user.id
                appointment.patientName = patient.get_name
                appointment.doctorId = form.cleaned_data['doctorId'].user.id
                appointment.doctorName = form.cleaned_data['doctorId'].get_name
                appointment.save()
                
                messages.success(request, 'Appointment booked successfully! Waiting for doctor approval.')
                return redirect('patient-dashboard')
        else:
            form = PatientAppointmentForm()
        
        return render(request, 'hospital/book_appointment.html', {'form': form})
    except Patient.DoesNotExist:
        messages.error(request, 'Patient profile not found.')
        return redirect('home')

# Admin Views
@login_required
def admin_dashboard(request):
    denied = require_admin(request)
    if denied:
        return denied

    total_doctors = Doctor.objects.count()
    total_patients = Patient.objects.count()
    total_appointments = Appointment.objects.count()
    pending_appointments = Appointment.objects.filter(status=False).count()
    approved_appointments = Appointment.objects.filter(status=True).count()
    cancelled_appointments = Appointment.objects.filter(status=False, appointmentDate__lt=date.today()).count()
    pending_doctors = Doctor.objects.filter(is_approved=False).count()
    pending_admins = AdminApproval.objects.filter(is_approved=False).count()
    pending_patients = Patient.objects.filter(status=False, is_approved=False).count()

    context = {
        'total_doctors': total_doctors,
        'total_patients': total_patients,
        'total_appointments': total_appointments,
        'pending_appointments': pending_appointments,
        'approved_appointments': approved_appointments,
        'cancelled_appointments': cancelled_appointments,
        'pending_doctors': pending_doctors,
        'pending_admins': pending_admins,
        'pending_patients': pending_patients,
    }
    context['alert_message'] = request.session.pop('alert_message', None)
    return render(request, 'hospital/admin_dashboard.html', context)

@login_required
def admin_doctors(request):
    denied = require_admin(request)
    if denied:
        return denied
    
    doctors = Doctor.objects.all().order_by('-id')
    return render(request, 'hospital/admin_doctors.html', {'doctors': doctors})

@login_required
def admin_patients(request):
    denied = require_admin(request)
    if denied:
        return denied
    
    patients = Patient.objects.all().order_by('-id')
    return render(request, 'hospital/admin_patients.html', {'patients': patients})

@login_required
def admin_appointments(request):
    denied = require_admin(request)
    if denied:
        return denied
    
    appointments = Appointment.objects.all().order_by('-createdDate')
    return render(request, 'hospital/admin_appointments.html', {'appointments': appointments})

@login_required
def admin_pending_approvals(request):
    denied = require_admin(request)
    if denied:
        return denied
    
    pending_doctors = Doctor.objects.filter(is_approved=False)
    pending_admins = AdminApproval.objects.filter(is_approved=False)
    pending_patients = Patient.objects.filter(status=False, is_approved=False)
    
    context = {
        'pending_doctors': pending_doctors,
        'pending_admins': pending_admins,
        'pending_patients': pending_patients,
    }
    context['alert_message'] = request.session.pop('alert_message', None)
    return render(request, 'hospital/admin_pending_approvals.html', context)

# Admin Action Views
@login_required
def approve_appointment(request, appointment_id):
    denied = require_admin(request)
    if denied:
        return denied

    appointment = get_object_or_404(Appointment, id=appointment_id)
    if request.method == 'POST':
        appointment_date, appointment_time, error = get_schedule_from_post(request)
        if error:
            request.session['alert_message'] = error
            return render(request, 'hospital/approve_appointment.html', {
                'appointment': appointment,
                'today_date': date.today().isoformat(),
                'alert_message': error,
            })
        appointment.appointmentDate = appointment_date
        appointment.appointmentTime = appointment_time
        appointment.admin_scheduled_date = appointment_date
        appointment.admin_scheduled_time = appointment_time
        appointment.status = True
        appointment.save()
        request.session['alert_message'] = f'Appointment for {appointment.patientName} approved and scheduled for {appointment_date} at {appointment_time}.'
        return redirect('admin-appointments')
    return render(request, 'hospital/approve_appointment.html', {
        'appointment': appointment,
        'today_date': date.today().isoformat()
    })

@login_required
def delete_appointment(request, appointment_id):
    denied = require_admin(request)
    if denied:
        return denied
    
    appointment = get_object_or_404(Appointment, id=appointment_id)
    patient_name = appointment.patientName
    appointment.delete()
    
    messages.success(request, f'Appointment for {patient_name} deleted successfully.')
    return redirect('admin-appointments')

@login_required
def approve_doctor(request, doctor_id):
    denied = require_admin(request)
    if denied:
        return denied
    
    doctor = get_object_or_404(Doctor, id=doctor_id)
    doctor.is_approved = True
    doctor.status = True
    doctor.approved_by = request.user
    doctor.approved_date = timezone.now()
    doctor.save()
    
    messages.success(request, f'Doctor {doctor.get_name} approved successfully.')
    return redirect('admin-pending-approvals')

@login_required
def reject_doctor(request, doctor_id):
    denied = require_admin(request)
    if denied:
        return denied
    
    doctor = get_object_or_404(Doctor, id=doctor_id)
    doctor_name = doctor.get_name
    doctor.user.delete()  # This will cascade delete the doctor record
    
    messages.success(request, f'Doctor {doctor_name} rejected and removed successfully.')
    return redirect('admin-pending-approvals')

@login_required
def approve_admin(request, admin_id):
    if not request.user.is_superuser:
        request.session['alert_message'] = 'Access denied. Super admin privileges required.'
        return redirect('home')
    
    admin_approval = get_object_or_404(AdminApproval, id=admin_id)
    admin_approval.is_approved = True
    admin_approval.approved_by = request.user
    admin_approval.approved_date = timezone.now()
    admin_approval.save()
    
    # Add user to Admin group
    admin_group, created = Group.objects.get_or_create(name='Admin')
    admin_approval.user.groups.add(admin_group)
    
    messages.success(request, f'Admin {admin_approval.user.get_full_name()} approved successfully.')
    return redirect('admin-pending-approvals')

@login_required
def reject_admin(request, admin_id):
    if not request.user.is_superuser:
        request.session['alert_message'] = 'Access denied. Super admin privileges required.'
        return redirect('home')
    
    admin_approval = get_object_or_404(AdminApproval, id=admin_id)
    admin_name = admin_approval.user.get_full_name()
    admin_approval.user.delete()  # This will cascade delete the approval record
    
    messages.success(request, f'Admin {admin_name} rejected and removed successfully.')
    return redirect('admin-pending-approvals')

@login_required
def approve_patient(request, patient_id):
    approved_doctor = get_approved_doctor(request.user)
    if not (is_admin_user(request.user) or approved_doctor):
        request.session['alert_message'] = 'Access denied. Admin or Doctor privileges required.'
        return redirect('home')
    
    patient = get_object_or_404(Patient, id=patient_id)
    approved_doctors = Doctor.objects.filter(status=True, is_approved=True).order_by('user__first_name', 'user__last_name')
    context = {
        'patient': patient,
        'today_date': date.today().isoformat(),
        'approved_doctors': approved_doctors,
        'doctor_approver': approved_doctor,
    }
    
    if patient.status or patient.is_approved:
        request.session['alert_message'] = f'Patient {patient.get_name} is already approved.'
        return redirect('doctor-dashboard' if approved_doctor else 'admin-dashboard')
    
    if request.method == 'POST':
        appointment_date, appointment_time, error = get_schedule_from_post(request)
        if error:
            request.session['alert_message'] = error
            context['alert_message'] = error
            return render(request, 'hospital/approve_patient.html', context)

        if approved_doctor:
            appointment_doctor = approved_doctor
        else:
            doctor_id = request.POST.get('doctor_id', '')
            appointment_doctor = approved_doctors.filter(id=doctor_id).first() if doctor_id.isdigit() else None
            if not appointment_doctor:
                request.session['alert_message'] = 'Please select an approved doctor for this patient.'
                context['alert_message'] = request.session['alert_message']
                return render(request, 'hospital/approve_patient.html', context)
        
        try:
            patient.status = True
            patient.is_approved = True
            patient.approved_by = request.user
            patient.approved_at = timezone.now()
            patient.assignedDoctor = appointment_doctor
            patient.save()
            
            appointment_data = {
                'patientId': patient.user.id,
                'doctorId': appointment_doctor.user.id,
                'patientName': patient.get_name,
                'doctorName': appointment_doctor.get_name,
                'appointmentDate': appointment_date,
                'appointmentTime': appointment_time,
                'description': appointment_description_for(patient),
                'status': True,
            }
            if approved_doctor:
                appointment_data.update({
                    'is_accepted_by_doctor': True,
                    'accepted_date': timezone.now(),
                    'doctor_scheduled_date': appointment_date,
                    'doctor_scheduled_time': appointment_time,
                })
            else:
                appointment_data.update({
                    'admin_scheduled_date': appointment_date,
                    'admin_scheduled_time': appointment_time,
                })

            Appointment.objects.create(**appointment_data)
            request.session['alert_message'] = f'Patient {patient.get_name} approved and appointment scheduled for {appointment_date} at {appointment_time}.'
            return redirect('doctor-dashboard' if approved_doctor else 'admin-dashboard')
            
        except Exception as e:
            request.session['alert_message'] = f'Error approving patient: {str(e)}'
            context['alert_message'] = request.session['alert_message']
            return render(request, 'hospital/approve_patient.html', context)
    
    return render(request, 'hospital/approve_patient.html', context)

# Doctor Views
@login_required
def doctor_dashboard(request):
    try:
        doctor = Doctor.objects.get(user=request.user)
        
        # Get appointments for this doctor
        appointments = Appointment.objects.filter(doctorId=doctor.user.id).order_by('-createdDate')
        pending_appointments = appointments.filter(is_accepted_by_doctor=False)
        accepted_appointments = appointments.filter(is_accepted_by_doctor=True)
        
        context = {
            'doctor': doctor,
            'appointments': appointments,
            'pending_appointments': pending_appointments,
            'accepted_appointments': accepted_appointments,
        }
        context['alert_message'] = request.session.pop('alert_message', None)
        return render(request, 'hospital/doctor_dashboard.html', context)
    except Doctor.DoesNotExist:
        request.session['alert_message'] = 'Doctor profile not found. Please contact support.'
        return redirect('doctorlogin')

@login_required
def accept_appointment(request, appointment_id):
    try:
        doctor = Doctor.objects.get(user=request.user)
        appointment = get_object_or_404(Appointment, id=appointment_id, doctorId=doctor.user.id)
        
        if request.method == 'POST':
            form = DoctorScheduleForm(request.POST)
            if form.is_valid():
                appointment.is_accepted_by_doctor = True
                appointment.accepted_date = timezone.now()
                appointment.doctor_scheduled_date = form.cleaned_data['doctor_scheduled_date']
                appointment.doctor_scheduled_time = form.cleaned_data['doctor_scheduled_time']
                appointment.save()
                
                messages.success(request, 'Appointment accepted and scheduled successfully.')
                return redirect('doctor-dashboard')
        else:
            form = DoctorScheduleForm()
        
        return render(request, 'hospital/schedule_appointment.html', {
            'form': form,
            'appointment': appointment
        })
    except Doctor.DoesNotExist:
        messages.error(request, 'Doctor profile not found.')
        return redirect('home')

# Role-based redirection views
def admin_click(request):
    if request.user.is_authenticated:
        return redirect('admin-dashboard')
    return redirect('adminlogin')

def doctor_click(request):
    if request.user.is_authenticated:
        return redirect('doctor-dashboard')
    return redirect('doctorlogin')

def patient_click(request):
    if request.user.is_authenticated:
        return redirect('patient-dashboard')
    return redirect('patientlogin')

# Logout view
@login_required
def logout_view(request):
    logout(request)
    messages.success(request, 'You have been logged out successfully.')
    return redirect('home')
