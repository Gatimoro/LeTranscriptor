import yt_dlp
import os
import json
import subprocess
from faster_whisper import WhisperModel

print("Loading model...")
model = WhisperModel("large-v3", device="cuda", compute_type="float16")

def download_audio(url, output_dir="downloads"):
    os.makedirs(output_dir, exist_ok=True)
    
    opts = {
        'format': 'bestaudio/best',
        'extract_audio': True,
        'outtmpl': f'{output_dir}/%(title)s_%(id)s.%(ext)s',
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
        }],
        'quiet': True,
        'no_warnings': True,
    }
    
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        video_id = info['id']
        title = info.get('title', '')
        # Sanitize title same way yt-dlp does
        safe_title = yt_dlp.utils.sanitize_filename(title)
        return f"{output_dir}/{safe_title}_{video_id}.mp3", title, video_id

def transcribe(audio_path):
    segments, info = model.transcribe(audio_path, language = "ru", vad_filter=True,
initial_prompt="Привет. Это текст с правильной пунктуацией, заглавными буквами и точками в конце предложений.",)
    text = "".join([seg.text for seg in segments])
    return text.strip()

def play_audio(audio_path):
    # Uses ffplay (comes with ffmpeg), runs in background
    subprocess.Popen(
        ['ffplay', '-nodisp', '-autoexit', audio_path],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

def review(audio_path, transcript):
    while True:
        print(f"\n{'='*50}")
        print(f"TRANSCRIPT:\n{transcript}")
        print(f"{'='*50}")
        print("\n[p] Play audio  [a] Accept  [e] Edit  [r] Re-transcribe  [s] Skip")
        
        choice = input("> ").strip().lower()
        
        if choice == 'p':
            play_audio(audio_path)
        elif choice == 'a':
            return transcript
        elif choice == 'e':
            print("Enter corrected transcript (or empty to cancel):")
            edited = input("> ").strip()
            if edited:
                return edited
        elif choice == 'r':
            print("Re-transcribing...")
            return transcribe(audio_path)
        elif choice == 's':
            return None

def process_urls(urls, output_file="transcripts.json", review_mode=True):
    results = []
    
    for i, url in enumerate(urls):
        print(f"\n[{i+1}/{len(urls)}] {url}")
        
        try:
            audio_path, title, video_id = download_audio(url)
            print(f"Downloaded: {title}")
            
            transcript = transcribe(audio_path)
            
            if review_mode:
                transcript = review(audio_path, transcript)
                if transcript is None:
                    print("Skipped")
                    continue
            
            results.append({
                "url": url,
                "id": video_id,
                "title": title,
                "transcript": transcript
            })
            
        except Exception as e:
            print(f"Failed: {e}")
            results.append({
                "url": url,
                "error": str(e)
            })
    
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    print(f"\nSaved {len(results)} transcripts to {output_file}")
    return results

urls = [
"https://youtu.be/s2azU99OwHY?si=GKddylOpZGn6A9vw",
]

process_urls(urls, review_mode=True)
