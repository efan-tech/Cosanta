import time
import numpy as np
import sounddevice as sd
from openwakeword.model import Model

print("Loading Hey Jarvis model...")

model = Model(
    wakeword_models=["hey_jarvis"],
    inference_framework="onnx"
)

print("Model loaded successfully.")
print("\nListening for 'Hey Jarvis'...")
print("Say the phrase clearly. Press CTRL+C to stop.\n")

try:
    with sd.RawInputStream(
        samplerate=16000,
        blocksize=1280,
        channels=1,
        dtype="int16"
    ) as stream:

        while True:
            audio, overflowed = stream.read(1280)

            audio = np.frombuffer(audio, dtype=np.int16)

            prediction = model.predict(audio)

            score = prediction.get("hey_jarvis", 0)

            if score > 0.01:
                print(f"Hey Jarvis confidence: {score:.3f}")

            if score >= 0.5:
                print("\n*** WAKE WORD DETECTED! ***\n")
                model.reset()

            time.sleep(0.01)

except KeyboardInterrupt:
    print("\nWake-word test stopped.")
    
