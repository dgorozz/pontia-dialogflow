# Pontia - VoiceBot

Este es el repositorio de la práctica del módulo "Herramientas de IA Clásica" del Máster de IA, Cloud Computing y DevOps de Pontia.

## Webhook

En el archivo `webhook.py` se define un webhook que usará Dialogflow tras caer en un intent concreto.

Para usarlo, ejecutar:

```bash
uv run webhook.py
```

Se deberá exponer el puerto 8000 para que Dialogflow pueda interactuar. Además se deberá configurar el webhook en el panel de *Fulfillments* de Dialogflow.

## Voicebot

En el archivo `voicebot.py` se implementa un chat de voz que implementa `fast_whisper` y `piper-tts` para SST y TTS, respectivamente. Son librerías y modelos open source que no necesitan de api keys, utilizan modelos directamente a la plataforma Hugging Face.

Para usarlo, ejecutar:

```bash
uv run voicebot.py
```

Se lanzará un bot que permitirá hablar con el micrófono y te responderá con voz.
