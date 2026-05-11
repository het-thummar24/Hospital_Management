from datetime import date, timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .forms import DoctorForm, PatientForm
from .models import Appointment, Doctor, Patient
from .views import get_ai_recommendations


class HospitalWorkflowTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username='admin',
            password='StrongPass123',
            email='admin@example.com',
        )
        self.doctor_user = User.objects.create_user(
            username='doctor',
            password='StrongPass123',
            first_name='Asha',
            last_name='Rao',
        )
        self.doctor = Doctor.objects.create(
            user=self.doctor_user,
            address='Clinic Road',
            mobile='9876543210',
            department='Cardiologist',
            status=True,
            is_approved=True,
        )
        self.patient_user = User.objects.create_user(
            username='patient',
            password='StrongPass123',
            first_name='Mira',
            last_name='Shah',
        )
        self.patient = Patient.objects.create(
            user=self.patient_user,
            address='Main Street',
            mobile='9876543211',
            symptoms='chest pain and breathlessness',
            status=False,
            is_approved=False,
        )

    def test_patient_approval_creates_valid_scheduled_appointment(self):
        self.client.force_login(self.admin)
        appointment_date = date.today() + timedelta(days=1)

        response = self.client.post(reverse('approve-patient', args=[self.patient.id]), {
            'doctor_id': str(self.doctor.id),
            'appointment_date': appointment_date.isoformat(),
            'appointment_time': '10:30',
        })

        self.assertRedirects(response, reverse('admin-dashboard'), fetch_redirect_response=False)
        self.patient.refresh_from_db()
        self.assertTrue(self.patient.status)
        self.assertTrue(self.patient.is_approved)
        self.assertEqual(self.patient.assignedDoctor, self.doctor)

        appointment = Appointment.objects.get(patientId=self.patient.user.id)
        self.assertEqual(appointment.doctorId, self.doctor.user.id)
        self.assertEqual(appointment.doctorName, self.doctor.get_name)
        self.assertEqual(appointment.appointmentDate, appointment_date)
        self.assertEqual(appointment.admin_scheduled_date, appointment_date)
        self.assertTrue(appointment.description)

    def test_doctor_approval_activates_doctor(self):
        self.doctor.status = False
        self.doctor.is_approved = False
        self.doctor.save()
        self.client.force_login(self.admin)

        response = self.client.get(reverse('approve-doctor', args=[self.doctor.id]))

        self.assertRedirects(response, reverse('admin-pending-approvals'), fetch_redirect_response=False)
        self.doctor.refresh_from_db()
        self.assertTrue(self.doctor.status)
        self.assertTrue(self.doctor.is_approved)
        self.assertEqual(self.doctor.approved_by, self.admin)

    def test_signup_forms_do_not_allow_self_approval(self):
        self.assertNotIn('status', PatientForm().fields)
        self.assertNotIn('status', DoctorForm().fields)

    def test_ai_recommendations_route_symptoms_to_department(self):
        suggestions, urgent = get_ai_recommendations('chest pain and high blood pressure')

        self.assertEqual(suggestions[0], 'Cardiologist')
        self.assertTrue(urgent)
