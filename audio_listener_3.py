import pyaudio
import wave
import time
import os
import threading
import numpy as np
import queue
import math
from datetime import datetime

# --- Audio Parameters and Constants ---
FORMAT = pyaudio.paInt16
CHANNELS = 2
RATE = 48000  # 16kHz sampling rate
RECORDING_DURATION = 2  # seconds
FRAME_SIZE = 1024 # A standard frame size for PyAudio

# --- Beep Sound Constants ---
BEEP_FREQUENCY = 1000  # Frequency of the beep in Hz
# The duration of the beep sound in seconds.
BEEP_DURATION = 0.1

# Recording categories and samples per group
VOLUMES = ["low", "medium", "high"]
STYLES = ["normal", "loudly", "softly", "quickly", "slowly", "muffled"]
BEEP_TIMES = [0.0, 0.65]
SAMPLES_PER_GROUP = 4

# Global variables for recording control
audio_stream = None
audio_pyaudio = None
last_recorded_file = None
q = queue.Queue()
is_recording = False
current_task = None
output_dir = None
is_running = True

def get_user_details():
    """Prompts the user for their name and gender and validates the input."""
    username = ""
    gender = ""
    while not username:
        username = input("Enter your username/ID: ").strip().replace(" ", "_").lower()
        if not username:
            print("Username/ID cannot be empty. Please try again.")

    # CORRECTED LINE: The list is now uppercase to match the input conversion.
    while gender not in ["M", "F"]:
        gender = input("Enter your gender (M/F): ").strip().upper()
        if gender not in ["M", "F"]:
            print("Invalid gender. Please enter 'M' or 'F'.")
            
    return username, gender

def create_output_dir():
    """Creates the output directory if it doesn't exist."""
    output_dir_path = "Audio_Samples_ASR"
    os.makedirs(output_dir_path, exist_ok=True)
    return output_dir_path

def save_recording(frames, filename):
    """Saves the recorded audio frames to a WAV file."""
    try:
        with wave.open(filename, 'wb') as wf:
            wf.setnchannels(CHANNELS)
            wf.setsampwidth(audio_pyaudio.get_sample_size(FORMAT))
            wf.setframerate(RATE)
            wf.writeframes(b''.join(frames))
        print(f"\nSaved to: {filename}")
        return filename
    except Exception as e:
        print(f"Error saving file: {e}")
        return None

def play_audio():
    """Plays back the last recorded WAV file."""
    global last_recorded_file
    filename = last_recorded_file
    
    if not filename or not os.path.exists(filename):
        print("Playback failed: The recorded file was not found.")
        return

    print(f"Playing back the recorded audio from: {filename}")
    try:
        wf = wave.open(filename, 'rb')
        player_stream = audio_pyaudio.open(format=audio_pyaudio.get_format_from_width(wf.getsampwidth()),
                                          channels=wf.getnchannels(),
                                          rate=wf.getframerate(),
                                          output=True)
        
        data = wf.readframes(FRAME_SIZE)
        while data:
            player_stream.write(data)
            data = wf.readframes(FRAME_SIZE)
        
        player_stream.stop_stream()
        player_stream.close()
        wf.close()
        print("Playback finished.")
    except Exception as e:
        print(f"An error occurred during playback: {e}")

def play_beep_async():
    """Generates and plays a short beep tone without blocking."""
    samples = int(RATE * BEEP_DURATION)
    arr = np.sin(2 * np.pi * BEEP_FREQUENCY * np.arange(samples) / RATE)
    audio_data = (arr * 5000).astype(np.int16).tobytes()

    def play():
        beep_stream = audio_pyaudio.open(format=FORMAT,
                                         channels=1,
                                         rate=RATE,
                                         output=True)
        beep_stream.write(audio_data)
        beep_stream.stop_stream()
        beep_stream.close()

    threading.Thread(target=play, daemon=True).start()

def record_audio_task(username, gender):
    """Handles the audio recording and saves with the specified filename format."""
    global is_recording, last_recorded_file, current_task, audio_stream, output_dir

    if not current_task:
        return

    is_recording = True
    frames = []
    
    total_frames_to_record = int(RATE * RECORDING_DURATION)
    beep_frame_number = int(RATE * current_task['beep_time'])

    print("Recording started...")
    
    # Part 1: Record before beep
    for _ in range(0, beep_frame_number, FRAME_SIZE):
        frames.append(audio_stream.read(FRAME_SIZE, exception_on_overflow=False))
        
    # Part 2: Pause, beep, resume
    print("Beep!")
    audio_stream.stop_stream()
    play_beep_async()
    time.sleep(BEEP_DURATION)
    audio_stream.start_stream()

    # Part 3: Record after beep
    frames_recorded_so_far = len(frames) * FRAME_SIZE
    remaining_frames_to_record = total_frames_to_record - frames_recorded_so_far
    
    for _ in range(0, remaining_frames_to_record, FRAME_SIZE):
        frames.append(audio_stream.read(FRAME_SIZE, exception_on_overflow=False))

    # --- FILENAME FORMATTING LOGIC ---
    volume_codes = {
        "low_volume": "LW",
        "medium_volume": "MV",
        "high_volume": "HV"
    }
    style_codes = {
        "muffled": "MUF",
        "normal": "NOR",
        "slowly": "SLW",
        "quickly": "QCK",
        "softly": "SFT",
        "loudly": "LOUD",
        "tired": "TIR"
    }

    # Use the requested format: sam_M_LW_NOR_0.65_2
    volume_part = volume_codes.get(current_task['category'], "UNK")
    style_part = style_codes.get(current_task['style'], "UNK")
    
    # Format the filename with the new structure
    new_filename = (
        f"{username}_{gender}_{volume_part}_{style_part}_"
        f"{current_task['beep_time']}_{current_task['sample_num']}.wav"
    )

    filename = os.path.join(output_dir, new_filename)
    # --- END FILENAME FORMATTING ---
    
    last_recorded_file = save_recording(frames, filename)
    is_recording = False
    
    return last_recorded_file

def handle_user_options(filename):
    """Presents options to the user after each recording."""
    global last_recorded_file
    while True:
        print("\nWhat would you like to do?")
        print("1. Listen to the recorded file")
        print("2. Discard the recorded file (re-record this sample)")
        print("3. Accept and move to the next file")
        choice = input("Enter your choice (1, 2, or 3): ").strip()

        if choice == '1':
            play_audio()
        elif choice == '2':
            if filename and os.path.exists(filename):
                os.remove(filename)
                print("File discarded. You will re-record this sample.")
            else:
                print("No file to discard.")
            last_recorded_file = None
            return False
        elif choice == '3':
            print("Accepted. Moving to the next recording.")
            return True
        else:
            print("Invalid choice. Please enter 1, 2, or 3.")
            
def run_main_loop():
    """Main loop to guide the user through the recording process."""
    global audio_stream, audio_pyaudio, output_dir, current_task, is_running
    
    username, gender = get_user_details()
    
    output_dir = create_output_dir()
    print(f"\nYour recordings will be saved in the '{output_dir}' folder.")

    audio_pyaudio = pyaudio.PyAudio()
    audio_stream = audio_pyaudio.open(
        format=FORMAT,
        channels=CHANNELS,
        rate=RATE,
        input=True,
        frames_per_buffer=FRAME_SIZE
    )

    print("Press Ctrl+C to exit the program at any time.")
    
    recording_combinations = []

    # Beep Sound after 0.0th second
    for volume in ["low", "medium", "high"]:
        styles = ["normal", "loudly", "softly", "quickly", "slowly", "muffled"]
        if volume == "low": styles.remove("loudly")
        if volume == "high": styles.remove("softly")
        if volume == "medium": styles.remove("loudly")
        if volume == "high": styles.remove("loudly")
        if volume == "high": styles.remove("slowly")
        
        for style in styles:
            for i in range(1, SAMPLES_PER_GROUP + 1):
                recording_combinations.append({"beep_time": 0.0, "category": f"{volume}_volume", "style": style, "sample_num": i})

    # Beep Sound after 0.65th second
    for volume in ["low", "medium", "high"]:
        styles = ["normal", "loudly", "softly", "quickly", "slowly", "muffled"]
        if volume == "low": styles.remove("loudly")
        if volume == "medium": styles.remove("loudly")
        if volume == "high": styles.remove("loudly")
        
        for style in styles:
            for i in range(1, SAMPLES_PER_GROUP + 1):
                recording_combinations.append({"beep_time": 0.65, "category": f"{volume}_volume", "style": style, "sample_num": i})
    
    total_recordings = len(recording_combinations)
    current_recording_idx = 0
    
    try:
        while is_running and current_recording_idx < total_recordings:
            current_task = recording_combinations[current_recording_idx]
            
            print(f"\n--- Recording {current_recording_idx + 1}/{total_recordings} ---")
            print(f"Beep Time: {current_task['beep_time']}s | Volume: {current_task['category']} | Style: {current_task['style']}")
            print("Instructions: Please say 'Hello Jio' with the specified voice.")

            filename = None
            while True:
                input("Press ENTER to start recording...")
                filename = record_audio_task(username, gender)
                
                if filename:
                    if handle_user_options(filename):
                        break
            current_recording_idx += 1
                    
        print("\nAll recordings complete!")

    except KeyboardInterrupt:
        print("\nRecording stopped by user.")
    finally:
        if audio_stream and audio_stream.is_active():
            audio_stream.stop_stream()
            audio_stream.close()
        if audio_pyaudio:
            audio_pyaudio.terminate()

if __name__ == "__main__":
    audio_pyaudio = pyaudio.PyAudio()
    print("Available audio input devices:")
    for i in range(audio_pyaudio.get_device_count()):
        dev_info = audio_pyaudio.get_device_info_by_index(i)
        if dev_info['maxInputChannels'] > 0:
            print(f"Device {i}: {dev_info['name']}")
    audio_pyaudio.terminate()
    
    run_main_loop()
