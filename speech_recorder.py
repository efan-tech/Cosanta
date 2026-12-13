import time
import wave
import uuid
from collections import deque
from pathlib import Path

import numpy as np
import sounddevice as sd


SAMPLE_RATE = 16000
FRAME_SIZE = 1280

SILENCE_DURATION = 1.2
MAX_RECORD_SECONDS = 30
START_TIMEOUT = 12

MIN_SPEECH_DURATION = 0.35
NOISE_CALIBRATION_FRAMES = 6

BASE_THRESHOLD = 500


def audio_rms(audio):
    samples = np.frombuffer(audio, dtype=np.int16)
    return float(np.sqrt(np.mean(samples.astype(np.float32) ** 2)))


def record_speech():

    filename = Path.home() / f"jarvis_{uuid.uuid4().hex}.wav"

    frames = []
    pre_roll = deque(maxlen=5)

    print("\nCalibrating microphone...")

    with sd.RawInputStream(
        samplerate=SAMPLE_RATE,
        blocksize=FRAME_SIZE,
        channels=1,
        dtype="int16"
    ) as stream:

        noise_levels = []

        for _ in range(NOISE_CALIBRATION_FRAMES):
            audio, _ = stream.read(FRAME_SIZE)
            noise_levels.append(audio_rms(audio))

        noise_floor = sum(noise_levels) / len(noise_levels)

        threshold = max(
            BASE_THRESHOLD,
            noise_floor * 2.5
        )

        threshold = min(threshold, 2500)

        print(f"Noise level: {noise_floor:.0f}")
        print(f"Speech threshold: {threshold:.0f}")
        print("\nSpeak now...")

        speech_started = False
        speech_frames = 0
        silence_frames = 0

        start_time = time.monotonic()
        speech_start_time = None

        while True:

            audio, overflowed = stream.read(FRAME_SIZE)

            level = audio_rms(audio)

            if not speech_started:

                pre_roll.append(audio)

                if level >= threshold:

                    speech_started = True
                    speech_start_time = time.monotonic()

                    frames.extend(pre_roll)

                    speech_frames += len(pre_roll)

                    print("Speech detected...")

                elif time.monotonic() - start_time >= START_TIMEOUT:

                    print("No speech detected.")

                    return None

            else:

                frames.append(audio)

                speech_frames += 1

                if level < threshold:

                    silence_frames += 1

                else:

                    silence_frames = 0

                silence_limit = int(
                    SILENCE_DURATION * SAMPLE_RATE / FRAME_SIZE
                )

                if silence_frames >= silence_limit:
                    print("Speech finished.")
                    break

                elapsed = time.monotonic() - speech_start_time

                if elapsed >= MAX_RECORD_SECONDS:
                    print("Maximum recording duration reached.")
                    break

    minimum_frames = int(
        MIN_SPEECH_DURATION * SAMPLE_RATE / FRAME_SIZE
    )

    if speech_frames < minimum_frames:
        print("Speech was too short.")
        return None

    audio_data = b"".join(frames)

    with wave.open(str(filename), "wb") as wav:

        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(audio_data)

    print(f"Recording saved: {filename.name}")

    return filename
