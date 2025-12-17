from TTS.api import TTS
from pathlib import Path

INPUT_DIR = Path("./scripts_for_audio")
OUTPUT_DIR = Path("./audios")
OLD_DIR = Path("./old-scripts")
VOICE_SAMPLE = Path("./Samples/putin.wav")  # 6-30 sec of clean audio

# load model once
print("Loading XTTS model (this takes a minute first time)...")
tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2", gpu=True)  # gpu=False if no CUDA
print("Model loaded!\n")

def convert_file(input_path: Path, output_path: Path):
    text = input_path.read_text(encoding="utf-8")
    
    # for long texts, split into chunks for better quality
    # xtts handles ~250-400 chars best
    tts.tts_to_file(
        text=text,
        file_path=str(output_path),
        speaker_wav=str(VOICE_SAMPLE),
        language="ru"
    )
    
    if output_path.exists() and output_path.stat().st_size > 0:
        new_location = OLD_DIR / input_path.name
        input_path.rename(new_location)
        print(f"✓ {input_path.name} → {output_path.name} (moved to old-scripts)")
    else:
        print(f"✗ {input_path.name} — error, file not moved")

def main():
    OUTPUT_DIR.mkdir(exist_ok=True)
    OLD_DIR.mkdir(exist_ok=True)
    
    if not VOICE_SAMPLE.exists():
        print(f"ERROR: Put your voice sample at {VOICE_SAMPLE}")
        print("Use 6-30 seconds of clean audio (no music/background noise)")
        return
    
    scripts = list(INPUT_DIR.glob("*.txt"))
    
    if not scripts:
        print(f"No .txt files in {INPUT_DIR}")
        return
    
    print(f"Found {len(scripts)} scripts\n")
    
    for script in scripts:
        output_path = OUTPUT_DIR / f"{script.stem}.wav"  # xtts outputs wav
        convert_file(script, output_path)
    
    print(f"\nDone! Audio in {OUTPUT_DIR}")

if __name__ == "__main__":
    main()
