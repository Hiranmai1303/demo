import random
import string
from io import BytesIO
from django.core.mail import send_mail
from django.conf import settings
from .models import OTP
import requests

def verify_recaptcha(recaptcha_response):
    """
    Verify Google reCAPTCHA response
    Returns True if successful, False otherwise
    """
    if not recaptcha_response:
        return False
        
    data = {
        'secret': settings.RECAPTCHA_SECRET_KEY,
        'response': recaptcha_response
    }
    
    try:
        response = requests.post('https://www.google.com/recaptcha/api/siteverify', data=data, timeout=5)
        response.raise_for_status()
        result = response.json()
        return result.get('success', False)
    except (requests.RequestException, ValueError):
        return False

def generate_otp(length=6):
    """Generate a random numeric OTP"""
    return ''.join(random.choices(string.digits, k=length))

def send_otp_email(email, otp_code):
    """Send OTP to user's email"""
    subject = 'Your Password Reset Verification Code'
    message = f'''
    You requested a password reset for your account.
    
    Your verification code is: {otp_code}
    
    This code will expire in 10 minutes.
    
    If you didn't request this, please ignore this email.
    '''
    from_email = settings.EMAIL_HOST_USER
    recipient_list = [email]
    
    try:
        send_mail(subject, message, from_email, recipient_list)
        return True
    except Exception as e:
        print(f"Error sending email: {e}")
        return False

def save_otp(email, otp_code):
    """Save OTP to database"""
    # Delete any existing OTP for this email
    OTP.objects.filter(email=email).delete()
    
    # Create new OTP
    otp = OTP.objects.create(email=email, otp_code=otp_code)
    return otp

def verify_otp(email, otp_code):
    """Verify if OTP is valid"""
    try:
        otp = OTP.objects.get(email=email, otp_code=otp_code)
        # Delete the OTP after verification
        otp.delete()
        return True
    except OTP.DoesNotExist:
        return False
