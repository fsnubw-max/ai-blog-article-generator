from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login, logout
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from django.conf import settings
import json
# from pytube import YouTube # DID NOT WORK
from pytubefix import YouTube
import os
import assemblyai as aai
# import openai # DID NOT WORK
from google import genai
from .models import BlogPost
import html


# Create your views here.
@login_required
def index(request):
    return render(request, 'index.html')

@csrf_exempt
def generate_blog(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            yt_link = data['link']
            # return JsonResponse({'content': yt_link})

        except (KeyError, json.JSONDecodeError):
            return JsonResponse({'error': 'Invalid data sent'}, status=400)
        
        # get yt title
        title = yt_title(yt_link)
        
        # get transcript
        transcription = get_transcription(yt_link)
        if not transcription:
             return JsonResponse({'error': 'Failed to get transcript'}, status=500)

        # use open ai to generate the blog
        blog_content = generate_blog_from_transcription(transcription)
        if not blog_content:
             return JsonResponse({'error': 'Failed to generate blog article'}, status=500)

        blog_content = html.escape(blog_content)
        print(blog_content)

        new_blog_article = BlogPost.objects.create(
            user=request.user,
            youtube_title=title,
            youtube_link=yt_link,
            generate_blog=blog_content,
        )
        new_blog_article.save()

        # return blog artcile as a response
        return JsonResponse({'content': blog_content})
        
    else:
        return JsonResponse({'error': 'Invalid request method'}, status=405)

def yt_title(link):
    yt = YouTube(link)
    title = yt.title
    return title

def download_audio(link):
    yt =YouTube(link)
    # video = yt.streams.filter(only_audio_file=True).first() # Used with pytube
    video = yt.streams.get_audio_only() # Use with pytubefix
    out_file = video.download(output_path=settings.MEDIA_ROOT) # Use with both pytube and pytubefix
    base, ext = os.path.splitext(out_file)
    new_file = base + '.mp3'
    os.rename(out_file, new_file)
    return new_file

def get_transcription(link):
    audio_file = download_audio(link)
    aai.settings.api_key = ""
    
    transcriber = aai.Transcriber()
    transcript = transcriber.transcribe(audio_file)

    with open('transcript.txt', 'w') as f:
        f.write(transcript.text)


    return transcript.text

def generate_blog_from_transcription(transcription):
    GEMINI_API_KEY = ""

    client = genai.Client(api_key=GEMINI_API_KEY)
    prompt = f"Based on the following transcript from a YouTube video, write a comprehensive blog article, write it based on the transcript, but dont make it look like a youtube video, make it look like a proper blog article:\n\n{transcription}\n\nArticle:"

    response=client.models.generate_content(
        # model='gemini-2.5-flash',
        model='gemini-2.0-flash',
        contents=prompt
    )

    generated_content = response.text
    # print(response.text)

    return generated_content
    # return response.text

def blog_list(request):
    blog_articles = BlogPost.objects.filter(user=request.user)
    return render(request, 'blogs.html', {'blog_articles': blog_articles})

def blog_details(request, pk):
    blog_article_details = BlogPost.objects.get(id=pk)
    if request.user == blog_article_details.user:
        return render(request, 'blog-details.html', {'details': blog_article_details})
    else:
        redirect('/')

def user_login(request):
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']

        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            print(request.POST)
            return redirect('/')
        else:
            error_message = 'Invalid username or password'
            return render(request, 'login.html', {'error_message': error_message})
    return render(request, 'login.html')

def user_signup(request):
    if request.method == 'POST':
        username = request.POST['username']
        email = request.POST['email']
        password = request.POST['password']
        repeatPassword = request.POST['repeatPassword']

        if password == repeatPassword:
            try:
                user = User.objects.create_user(username, email, password)
                user.save()
                login(request, user)
                return redirect('/')
            except:
                error_message = 'Error creating account'
                return render(request, 'signup.html', {'error_message': error_message})
        else:
            error_message = 'Password do not match'
            return render(request, 'signup.html', {'error_message': error_message})
    
    return render(request, 'signup.html')

def user_logout(request):
     logout(request)
     return redirect('login')