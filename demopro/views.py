from django.shortcuts import render
from django.http import HttpResponse

def home(request):
    return HttpResponse( "this is first project")
def home2(request):
    return HttpResponse( "Good morning Pinky")