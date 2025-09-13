from django.shortcuts import render, redirect
from django.contrib.auth import login, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from .forms import LoginForm, SignUpForm, OTPVerificationForm, ForgotPasswordForm, ResetPasswordForm
from .models import OTP, UserProfile
from django.conf import settings
from .utils import generate_otp, send_otp_email, save_otp, verify_otp

def forgot_password(request):
    if request.method == 'POST':
        form = ForgotPasswordForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data['username']
            email = form.cleaned_data['email']
            
            try:
                user = User.objects.get(username=username, email=email)
                # Generate OTP
                otp_code = generate_otp()
                save_otp(email, otp_code)
                send_otp_email(email, otp_code)
                
                # Store user info in session for verification
                request.session['reset_user_id'] = user.id
                request.session['reset_user_email'] = email
                return redirect('verify_reset_otp')
                
            except User.DoesNotExist:
                form.add_error(None, 'No user found with this username and email combination.')
    else:
        form = ForgotPasswordForm()
    
    return render(request, 'forgot_password.html', {'form': form})

def verify_reset_otp(request):
    if 'reset_user_id' not in request.session or 'reset_user_email' not in request.session:
        return redirect('forgot_password')
    
    email = request.session['reset_user_email']
    
    if request.method == 'POST':
        form = OTPVerificationForm(request.POST)
        if form.is_valid():
            otp_code = form.cleaned_data['otp']
            
            if verify_otp(email, otp_code):
                # OTP verified, proceed to password reset
                request.session['otp_verified'] = True
                return redirect('reset_password')
            else:
                form.add_error('otp', 'Invalid OTP code. Please try again.')
    else:
        form = OTPVerificationForm()
    
    return render(request, 'verify_reset_otp.html', {
        'form': form,
        'email': email
    })

def reset_password(request):
    if ('reset_user_id' not in request.session or 
        'reset_user_email' not in request.session or 
        not request.session.get('otp_verified')):
        return redirect('forgot_password')
    
    user_id = request.session['reset_user_id']
    
    if request.method == 'POST':
        form = ResetPasswordForm(request.POST)
        if form.is_valid():
            user = User.objects.get(id=user_id)
            new_password = form.cleaned_data['new_password']
            user.set_password(new_password)
            user.save()
            
            session_keys = ['reset_user_id', 'reset_user_email', 'otp_verified']
            for key in session_keys:
                if key in request.session:
                    del request.session[key]
            
            return redirect('login')
    else:
        form = ResetPasswordForm()
    
    return render(request, 'reset_password.html', {'form': form})

def login_view(request):
    if request.method == 'POST':
        form = LoginForm(data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)
            if user is not None:
                try:
                    profile = UserProfile.objects.get(user=user)
                    if not profile.is_verified:
                        return render(request, 'login.html', {
                            'form': form,
                            'error': 'Please verify your email before logging in.',
                            'recaptcha_site_key': settings.RECAPTCHA_SITE_KEY
                        })
                except UserProfile.DoesNotExist:
                    pass
                
                login(request, user)
                return redirect('home')
    else:
        form = LoginForm()
    
    return render(request, 'login.html', {
        'form': form,
        'recaptcha_site_key': settings.RECAPTCHA_SITE_KEY
    })

def signup_view(request):
    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            # Store form data in session for later use
            request.session['signup_data'] = {
                'username': form.cleaned_data['username'],
                'email': form.cleaned_data['email'],
                'password': form.cleaned_data['password1'],
                'first_name': form.cleaned_data['first_name'],
                'last_name': form.cleaned_data['last_name'],
                'mobile': form.cleaned_data['mobile']
            }
            
            # Generate and send OTP
            email = form.cleaned_data['email']
            otp_code = generate_otp()
            save_otp(email, otp_code)
            send_otp_email(email, otp_code)
            
            return redirect('verify_otp')
    else:
        form = SignUpForm()
    return render(request, 'signup.html', {'form': form})

def verify_otp_view(request):
    if 'signup_data' not in request.session:
        return redirect('signup')
    
    email = request.session['signup_data']['email']
    
    if request.method == 'POST':
        form = OTPVerificationForm(request.POST)
        if form.is_valid():
            otp_code = form.cleaned_data['otp']
            
            if verify_otp(email, otp_code):
                signup_data = request.session['signup_data']
                
                # Create user with first_name and last_name
                user = User.objects.create_user(
                    username=signup_data['username'],
                    email=signup_data['email'],
                    password=signup_data['password'],
                    first_name=signup_data['first_name'],
                    last_name=signup_data['last_name']
                )
                
                # Create user profile
                profile = UserProfile.objects.get(user=user)
                profile.first_name = signup_data['first_name']
                profile.last_name = signup_data['last_name']
                profile.mobile = signup_data['mobile']
                profile.is_verified = True
                profile.save()
                
                del request.session['signup_data']
                OTP.objects.filter(email=email).delete()
                
                return redirect('login')
            else:
                form.add_error('otp', 'Invalid OTP. Please try again.')
    else:
        form = OTPVerificationForm()
    
    return render(request, 'verify_otp.html', {
        'form': form,
        'email': email
    })

def resend_otp(request):
    if 'signup_data' in request.session:
        email = request.session['signup_data']['email']
        otp_code = generate_otp()
        save_otp(email, otp_code)
        send_otp_email(email, otp_code)
        return redirect('verify_otp')
    return redirect('signup')

@login_required
def home_view(request):
    return render(request, 'home.html', {'user': request.user})

def test_recaptcha(request):
    return render(request, 'test_recaptcha.html', {
        'recaptcha_site_key': settings.RECAPTCHA_SITE_KEY
    })