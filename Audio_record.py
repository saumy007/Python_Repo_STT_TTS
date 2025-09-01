import pyaudio
import wave
import webrtcvad
import numpy as np
from datetime import datetime
import os

# Audio parameters
FORMAT = pyaudio.paInt16
CHANNELS = 1
RATE = 16000  # 16kHz sampling rate
FRAME_DURATION = 30  # ms
FRAME_SIZE = int(RATE * FRAME_DURATION / 1000)  # samples per frame
DESIRED_SAMPLES = 32000  # 2 seconds worth of samples at 16kHz
OUTPUT_DIR = "recordings_Saumy_Sharma"

# Ensure output directory exists
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Initialize PyAudio and VAD
audio = pyaudio.PyAudio()
vad = webrtcvad.Vad(3)  # Aggressiveness level 3 (most aggressive)

def save_recording(frames, filename):
    """Save the recorded frames to a WAV file"""
    with wave.open(filename, 'wb') as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(audio.get_sample_size(FORMAT))
        wf.setframerate(RATE)
        wf.writeframes(b''.join(frames))
    print(f"Saved recording to: {filename}")

def main():
    # Open audio stream
    stream = audio.open(
        format=FORMAT,
        channels=CHANNELS,
        rate=RATE,
        input=True,
        frames_per_buffer=FRAME_SIZE
    )

    print("Listening for speech... (Press Ctrl+C to stop)")
    
    try:
        n = 0  # Initialize a counter for recordings
        while True:
            frames = []
            samples_collected = 0
            recording = False

            while samples_collected < DESIRED_SAMPLES:
                frame = stream.read(FRAME_SIZE, exception_on_overflow=False)
                
                # Check for speech
                try:
                    is_speech = vad.is_speech(frame, RATE)
                except Exception as e:
                    print(f"VAD error: {e}")
                    is_speech = False

                # Start recording if speech detected
                if is_speech and not recording:
                    n += 1
                    print("\nSpeech detected, recording...")
                    recording = True
                
                # If we're recording, collect the frame
                if recording:
                    frames.append(frame)
                    samples_collected += FRAME_SIZE
                    
                    # Show progress
                    progress = (samples_collected / DESIRED_SAMPLES) * 100
                    print(f"\rRecording progress_{n}: {progress:.1f}%", end="")
                    
            # If we collected enough samples, save the recording
            if frames:
                # Generate a new, unique filename for each recording
                timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
                output_name = f"recording_name_{timestamp}_{n}.wav"
                filename = os.path.join(OUTPUT_DIR, output_name)
                
                save_recording(frames, filename)
                
                # Optional: analyze the audio level
                audio_data = np.frombuffer(b''.join(frames), dtype=np.int16)
                audio_level = np.abs(audio_data).mean()
                print(f"\nAverage audio level: {audio_level:.2f}")
                
            print("\nListening for next speech...")

    except KeyboardInterrupt:
        print("\nRecording stopped by user")
    finally:
        stream.stop_stream()
        stream.close()
        audio.terminate()

if __name__ == "__main__":
    # List available input devices
    print("Available audio input devices:")
    for i in range(audio.get_device_count()):
        dev_info = audio.get_device_info_by_index(i)
        if dev_info['maxInputChannels'] > 0:
            print(f"Device {i}: {dev_info['name']}")
    
    main()