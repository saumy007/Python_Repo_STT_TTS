import pyaudio
import wave
from pynput import keyboard
import time
from datetime import datetime
import os
import threading

# Audio parameters
FORMAT = pyaudio.paInt16
CHANNELS = 1
RATE = 16000  # 16kHz sampling rate
FRAME_DURATION = 30  # ms
FRAME_SIZE = int(RATE * FRAME_DURATION / 1000)  # samples per frame
RECORDING_DURATION = 2  # seconds
OUTPUT_DIR = "recordings_Saumy_Sharma_2"

# Ensure output directory exists
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Initialize PyAudio
audio = pyaudio.PyAudio()

# Shared variables for recording control
is_recording = False
recording_count = 0

def save_recording(frames, filename):
    """Save the recorded frames to a WAV file"""
    with wave.open(filename, 'wb') as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(audio.get_sample_size(FORMAT))
        wf.setframerate(RATE)
        wf.writeframes(b''.join(frames))
    print(f"\nSaved recording to: {filename}")

def record_audio():
    global is_recording, recording_count

    recording_count += 1
    print("Recording started...")
    frames = []
    start_time = time.time()

    # Open audio stream for recording
    stream = audio.open(
        format=FORMAT,
        channels=CHANNELS,
        rate=RATE,
        input=True,
        frames_per_buffer=FRAME_SIZE
    )

    # Record for exactly 2 seconds
    while (time.time() - start_time) < RECORDING_DURATION:
        frame = stream.read(FRAME_SIZE, exception_on_overflow=False)
        frames.append(frame)

        # Show progress (optional)
        progress = ((time.time() - start_time) / RECORDING_DURATION) * 100
        print(f"\rRecording progress_{recording_count}: {progress:.1f}%", end="", flush=True)

    # Stop and close the stream
    stream.stop_stream()
    stream.close()

    # Save the recording
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    output_name = f"recording_name_{timestamp}_{recording_count}.wav"
    filename = os.path.join(OUTPUT_DIR, output_name)
    save_recording(frames, filename)

    is_recording = False
    print("\nPress the SPACE key to start a new recording.")


def on_press(key):
    global is_recording
    try:
        if key == keyboard.Key.space and not is_recording:
            is_recording = True
            # Start recording in a new thread to not block the listener
            threading.Thread(target=record_audio).start()
    except AttributeError:
        # Handle special keys
        pass

def on_release(key):
    if key == keyboard.Key.esc:
        # Stop listener
        return False

if __name__ == "__main__":
    # List available input devices
    print("Available audio input devices:")
    for i in range(audio.get_device_count()):
        dev_info = audio.get_device_info_by_index(i)
        if dev_info['maxInputChannels'] > 0:
            print(f"Device {i}: {dev_info['name']}")

    print("\nPress the SPACE key to start a 2-second recording. (Press ESC to stop)")

    # Set up the listener
    with keyboard.Listener(on_press=on_press, on_release=on_release) as listener:
        listener.join()

    # Terminate PyAudio when done
    audio.terminate()