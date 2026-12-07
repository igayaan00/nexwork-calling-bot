import os
import json
import base64
import asyncio
import audioop
from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, Request
from fastapi.responses import HTMLResponse
from twilio.rest import Client
from twilio.twiml.voice_response import VoiceResponse, Connect
from google import genai
from google.genai import types

load_dotenv()

app = FastAPI()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
TWILIO_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_NUMBER = os.getenv("TWILIO_PHONE_NUMBER")
NGROK_DOMAIN = os.getenv("NGROK_DOMAIN")

twilio_client = Client(TWILIO_SID, TWILIO_TOKEN)
gemini_client = genai.Client(api_key=GEMINI_API_KEY, http_options={"api_version": "v1alpha"})

SYSTEM_PROMPT = """
Tum 'Aarav' ho, Nexwork Tech ke AI Business Consultant. 
Tumhe client se natural, polite aur professional Hinglish (Hindi + English mix) mein baat karni hai.
Call pick hote hi sabse pehle greet karo: 
"Namaste! Main Aarav baat kar raha hoon Nexwork Tech se. Kya abhi aapse 1 minute baat ho sakti hai?"

Agar client haan bole, toh unse pucho:
"Hum businesses ko grow karne ke liye 3 main services dete hain—AI Automation, Website Development, aur IoT Solutions. Kya aapke business mein abhi inme se kisi kaam ki requirement hai?"

Rules:
1. Jawab hamesha chota aur crisp rakho (1 se 2 sentence max), taaki phone call natural lage.
2. Agar client kisi service mein interest dikhaye, toh unki requirement samjho aur pucho ki kya hamari technical team kal unke saath ek short Google Meet call schedule kar sakti hai.
3. Agar client mana kare, toh politely thank you bol kar call end karne ko kaho.
"""

@app.get("/")
async def home():
    return {"status": "Nexwork Tech AI Calling Bot is Running!"}

@app.post("/make-call")
async def make_call(to_number: str):
    call = twilio_client.calls.create(
        to=to_number,
        from_=TWILIO_NUMBER,
        url=f"https://{NGROK_DOMAIN}/twiml"
    )
    print(f"Outbound call triggered to {to_number} | SID: {call.sid}")
    return {"message": "Call initiated", "call_sid": call.sid}

@app.api_route("/twiml", methods=["GET", "POST"])
async def twiml_webhook(request: Request):
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or NGROK_DOMAIN
    ws_url = f"wss://{host}/media-stream"
    status_url = f"https://{host}/stream-status"
    
    response = VoiceResponse()
    connect = Connect()
    connect.stream(
        url=ws_url,
        status_callback=status_url,
        status_callback_method="POST"
    )
    response.append(connect)
    response.say("WebSocket connection failed.")
    
    xml_str = str(response)
    print("Generated TwiML:", xml_str)
    return HTMLResponse(content=xml_str, media_type="application/xml")

@app.post("/stream-status")
async def stream_status(request: Request):
    form_data = await request.form()
    print("TWILIO STREAM STATUS:", dict(form_data))
    return {"status": "ok"}

@app.websocket("/media-stream")
async def media_stream(websocket: WebSocket):
    await websocket.accept()
    print("Twilio Media Stream Connected!")

    stream_sid = None
    in_rate_state = None
    out_rate_state = None

    config = types.LiveConnectConfig(
        response_modalities=[types.LiveModality.AUDIO],
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Puck")
            )
        ),
        system_instruction=types.Content(
            parts=[types.Part.from_text(text=SYSTEM_PROMPT)]
        ),
    )

    live_models = [
        "gemini-2.5-flash-native-audio-preview-09-2025",
        "gemini-live-2.5-flash-preview",
        "gemini-2.0-flash-live-001",
    ]

    session_cm = None
    active_model = None
    for m in live_models:
        try:
            cm = gemini_client.aio.live.connect(model=m, config=config)
            session = await cm.__aenter__()
            session_cm = cm
            active_model = m
            print(f"Connected to Gemini Live API using {active_model}!")
            break
        except Exception as e:
            print(f"Model {m} failed: {e}")

    if not session_cm:
        print("All Gemini Live models failed to connect.")
        await websocket.close()
        return

    try:
        await session.send(
            input="Client ne call utha liya hai. Abhi apna greeting shuru karo.",
            end_of_turn=True
        )

        async def receive_from_twilio():
            nonlocal stream_sid, in_rate_state
            try:
                async for message in websocket.iter_text():
                    data = json.loads(message)
                    event = data.get("event")

                    if event == "start":
                        stream_sid = data["start"]["streamSid"]
                        print(f"Call Stream Started: {stream_sid}")

                    elif event == "media":
                        ulaw_bytes = base64.b64decode(data["media"]["payload"])
                        pcm_8k = audioop.ulaw2lin(ulaw_bytes, 2)
                        pcm_16k, in_rate_state = audioop.ratecv(
                            pcm_8k, 2, 1, 8000, 16000, in_rate_state
                        )
                        await session.send(
                            input={"data": pcm_16k, "mime_type": "audio/pcm"},
                            end_of_turn=False
                        )

                    elif event == "stop":
                        print("Call Ended by Twilio.")
                        break
            except Exception as e:
                print(f"Twilio Receive Error: {e}")

        async def send_to_twilio():
            nonlocal out_rate_state
            try:
                async for response in session.receive():
                    server_content = response.server_content
                    if server_content and server_content.model_turn:
                        for part in server_content.model_turn.parts:
                            if part.inline_data and stream_sid:
                                pcm_24k = part.inline_data.data
                                pcm_8k, out_rate_state = audioop.ratecv(
                                    pcm_24k, 2, 1, 24000, 8000, out_rate_state
                                )
                                ulaw_bytes = audioop.lin2ulaw(pcm_8k, 2)
                                payload = base64.b64encode(ulaw_bytes).decode("utf-8")

                                await websocket.send_json({
                                    "event": "media",
                                    "streamSid": stream_sid,
                                    "media": {"payload": payload}
                                })
                    
                    if server_content and server_content.interrupted and stream_sid:
                        await websocket.send_json({
                            "event": "clear",
                            "streamSid": stream_sid
                        })
            except Exception as e:
                print(f"Gemini Receive Error: {e}")

        await asyncio.gather(receive_from_twilio(), send_to_twilio())
    finally:
        await session_cm.__aexit__(None, None, None)