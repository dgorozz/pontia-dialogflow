"""
Dialogflow ES Voice Demo - Voice conversation using local STT (faster-whisper) and TTS (Piper).

Requirements:
    pip install faster-whisper piper-tts sounddevice soundfile numpy google-cloud-dialogflow

Piper voice model (Spanish):
    wget https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/es/es_ES/davefx/medium/es_ES-davefx-medium.onnx -O es_ES-davefx-medium.onnx
    wget https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/es/es_ES/davefx/medium/es_ES-davefx-medium.onnx.json -O es_ES-davefx-medium.onnx.json
"""

import os
import uuid
import wave
import tempfile

import sounddevice as sd # type: ignore
import soundfile as sf # type: ignore
from faster_whisper import WhisperModel # type: ignore
from piper.voice import PiperVoice
from google.cloud import dialogflow


os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = "./pontia-ia25-480717-fc30e88cf3fc.json"

# ── Config ────────────────────────────────────────────────────────────────────
PROJECT_ID      = "pontia-ia25-480717"
LANGUAGE        = "es-ES"

# STT: faster-whisper (models on HuggingFace: tiny / base / small / medium / large-v3-turbo)
WHISPER_MODEL   = "base"
WHISPER_DEVICE  = "cuda" # "cuda" if you have a GPU, else "cpu"
WHISPER_COMPUTE = "float16" # "float16" for GPU, else "int8"

# TTS: Piper local model files (must be in the same folder or provide full path)
PIPER_MODEL     = "es_ES-davefx-medium.onnx"

# Recording
SAMPLE_RATE     = 16000 # Hz — Whisper expects 16 kHz
RECORD_SECONDS  = 5 # Max recording time per turn
SILENCE_THRESH  = 0.01 # RMS threshold to detect speech end
# ─────────────────────────────────────────────────────────────────────────────


class VoiceBot:
    def __init__(self):
        # Dialogflow client
        self.client  = dialogflow.SessionsClient()
        self.session = self.client.session_path(PROJECT_ID, str(uuid.uuid4()))

        # STT: faster-whisper
        # it loads models from HuggingFace Hub automatically on first run
        print("⏳ Loading STT model (faster-whisper)...")
        self.stt = WhisperModel(WHISPER_MODEL, device=WHISPER_DEVICE, compute_type=WHISPER_COMPUTE)

        # TTS: Piper
        # it loads a local ONNX model (previously downloaded)
        print("⏳ Loading TTS model (Piper)...")
        self.tts = PiperVoice.load(PIPER_MODEL)

        print(f"✅ VoiceBot ready | Session: {self.session.split('/')[-1][:8]}...")

    # ── STT ──────────────────────────────────────────────────────────────────
    def listen(self) -> str:
        """Record audio from the microphone and transcribe with faster-whisper."""
        print(f"🎙️  Speak now ({RECORD_SECONDS}s max)... ", end="", flush=True)

        audio = sd.rec(
            int(RECORD_SECONDS * SAMPLE_RATE),
            samplerate=SAMPLE_RATE,
            channels=1,
            dtype="float32",
        )
        sd.wait()
        audio = audio.flatten()
        print("done.")

        # Write to a temp WAV so faster-whisper can read it
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = tmp.name
        sf.write(tmp_path, audio, SAMPLE_RATE)

        segments, _ = self.stt.transcribe(tmp_path, language="es", beam_size=5)
        transcript  = " ".join(s.text.strip() for s in segments).strip()
        os.unlink(tmp_path)
        return transcript

    # ── Dialogflow (identical logic to text demo) ─────────────────────────────
    def detect_intent(self, text: str) -> dict:
        text_input  = dialogflow.TextInput(text=text, language_code=LANGUAGE)
        query_input = dialogflow.QueryInput(text=text_input)
        response    = self.client.detect_intent(
            request={"session": self.session, "query_input": query_input}
        )
        result = response.query_result
        return {
            "query":      result.query_text,
            "intent":     result.intent.display_name if result.intent else "",
            "confidence": result.intent_detection_confidence,
            "response":   result.fulfillment_text,
            "parameters": dict(result.parameters) if result.parameters else {},
        }

    # ── TTS ───────────────────────────────────────────────────────────────────
    def speak(self, text: str) -> None:
        """Synthesise text with Piper and play it via sounddevice."""
        if not text:
            return

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = tmp.name

        with wave.open(tmp_path, "w") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(self.tts.config.sample_rate)
            self.tts.synthesize_wav(text, wav_file)

        data, fs = sf.read(tmp_path, dtype="float32")
        sd.play(data, fs, blocking=True)
        os.unlink(tmp_path)  


def main():
    print("=" * 50)
    print("DIALOGFLOW VOICE INTENT DEMO")
    print("=" * 50)
    print("\nPress ENTER to start recording each turn.")
    print("Type 'quit' or 'q' (+ ENTER) to exit.\n")

    bot = VoiceBot()

    while True:
        try:
            cmd = input("[ Press ENTER to speak, 'w' to write or 'q' to quit ] ").strip().lower()
        except (KeyboardInterrupt, EOFError):
            print("\n👋 Bye!")
            break

        if cmd in ("q", "quit", "exit"):
            print("👋 Bye!")
            break

        if cmd == "w":
            inp = input().strip()
        else:
            inp = bot.listen()

        if not inp:
            print("⚠️  No speech detected, try again.\n")
            continue

        print(f"You: {inp}")
        result = bot.detect_intent(inp)

        print(f"\n  Intent:     {result['intent']} (confidence: {result['confidence']:.2f})")
        if result["parameters"]:
            print(f"  Parameters: {result['parameters']}")
        print(f"  Bot: {result['response']}\n")

        bot.speak(result["response"])


if __name__ == "__main__":
    main()
