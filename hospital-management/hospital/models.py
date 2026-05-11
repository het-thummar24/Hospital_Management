from django.db import models
from django.contrib.auth.models import User



departments=[('Cardiologist','Cardiologist'),
('Dermatologists','Dermatologists'),
('Emergency Medicine Specialists','Emergency Medicine Specialists'),
('Allergists/Immunologists','Allergists/Immunologists'),
('Anesthesiologists','Anesthesiologists'),
('Colon and Rectal Surgeons','Colon and Rectal Surgeons')
]
class Doctor(models.Model):
    user=models.OneToOneField(User,on_delete=models.CASCADE)
    profile_pic= models.ImageField(upload_to='profile_pic/DoctorProfilePic/',null=True,blank=True)
    address = models.CharField(max_length=40)
    mobile = models.CharField(max_length=20,null=True)
    department= models.CharField(max_length=50,choices=departments,default='Cardiologist')
    status=models.BooleanField(default=False)
    is_approved = models.BooleanField(default=False)  # Admin approval required
    approved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_doctors')
    approved_date = models.DateTimeField(null=True, blank=True)
    
    @property
    def get_name(self):
        return self.user.get_full_name().strip() or self.user.username
    @property
    def get_id(self):
        return self.user.id
    def __str__(self):
        return "{} ({})".format(self.get_name, self.department)



class Patient(models.Model):
    user=models.OneToOneField(User,on_delete=models.CASCADE)
    profile_pic= models.ImageField(upload_to='profile_pic/PatientProfilePic/',null=True,blank=True)
    address = models.CharField(max_length=40)
    mobile = models.CharField(max_length=20,null=False)
    symptoms = models.CharField(max_length=100,null=False)
    assignedDoctor = models.ForeignKey('Doctor', on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_patients')
    admitDate=models.DateField(auto_now=True)
    status=models.BooleanField(default=False)
    is_approved = models.BooleanField(default=False)
    approved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_patients')
    approved_at = models.DateTimeField(null=True, blank=True)
    
    @property
    def get_name(self):
        return self.user.get_full_name().strip() or self.user.username
    @property
    def get_id(self):
        return self.user.id
    def __str__(self):
        return "{} ({})".format(self.get_name, self.symptoms)


class Appointment(models.Model):
    patientId=models.PositiveIntegerField(null=True)
    doctorId=models.PositiveIntegerField(null=True)
    patientName=models.CharField(max_length=40,null=True)
    doctorName=models.CharField(max_length=40,null=True)
    appointmentDate=models.DateField(null=True, blank=True)  # Manual appointment date
    appointmentTime=models.TimeField(null=True, blank=True)  # Appointment time
    createdDate=models.DateField(auto_now=True)  # When appointment was created
    description=models.TextField(max_length=500)
    status=models.BooleanField(default=False)
    is_accepted_by_doctor = models.BooleanField(default=False)  # Doctor acceptance
    accepted_date = models.DateTimeField(null=True, blank=True)
    admin_scheduled_date = models.DateField(null=True, blank=True)  # Date set by admin
    admin_scheduled_time = models.TimeField(null=True, blank=True)  # Time set by admin
    doctor_scheduled_date = models.DateField(null=True, blank=True)  # Date set by doctor
    doctor_scheduled_time = models.TimeField(null=True, blank=True)  # Time set by doctor

    def __str__(self):
        return "Appointment for {} with {}".format(
            self.patientName or "Patient",
            self.doctorName or "Doctor",
        )



class PatientDischargeDetails(models.Model):
    patientId=models.PositiveIntegerField(null=True)
    patientName=models.CharField(max_length=40)
    assignedDoctorName=models.CharField(max_length=40)
    address = models.CharField(max_length=40)
    mobile = models.CharField(max_length=20,null=True)
    symptoms = models.CharField(max_length=100,null=True)

    admitDate=models.DateField(null=False)
    releaseDate=models.DateField(null=False)
    daySpent=models.PositiveIntegerField(null=False)

    roomCharge=models.PositiveIntegerField(null=False)
    medicineCost=models.PositiveIntegerField(null=False)
    doctorFee=models.PositiveIntegerField(null=False)
    OtherCharge=models.PositiveIntegerField(null=False)
    total=models.PositiveIntegerField(null=False)

# Admin approval model
class AdminApproval(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    is_approved = models.BooleanField(default=False)
    approved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_admins')
    approved_date = models.DateTimeField(null=True, blank=True)
    created_date = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"Admin Approval for {self.user.username}"
