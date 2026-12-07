import os
from dotenv import load_dotenv
from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse
from twilio.rest import Client
from twilio.twiml.voice_response import VoiceResponse, Gather
from google import genai

load_dotenv()

app = FastAPI()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
TWILIO_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_NUMBER = os.getenv("TWILIO_PHONE_NUMBER")
NGROK_DOMAIN = os.getenv("NGROK_DOMAIN")

twilio_client = Client(TWILIO_SID, TWILIO_TOKEN)
gemini_client = genai.Client(api_key=GEMINI_API_KEY)

SYSTEM_PROMPT = """
Tum 'Aarav' ho, Nexwork Tech ke AI Business Consultant.
Tumhe client se natural, polite aur professional Hinglish (Hindi + English mix) mein baat karni hai.
Rules:
1. Jawab hamesha chota aur crisp rakho (1 se 2 sentence max), taaki phone call natural lage.
2. Hum 3 main services dete hain: AI Automation, Website Development, aur IoT Solutions.
3. Agar client kisi service mein interest dikhaye, toh kal Google Meet call schedule karne ke liye pucho.
4. Agar client mana kare, toh politely thank you bol kar baat khatam karo.
"""

chat_sessions = {}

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
    return {"message": "Call initiated", "call_sid": call.sid}

@app.api_route("/twiml", methods=["GET", "POST"])
async def twiml_webhook(request: Request):
    form_data = await request.form()
    call_sid = form_data.get("CallSid", "default")
    chat_sessions.setdefault(call_sid, [])

    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or NGROK_DOMAIN
    action_url = f"https://{host}/process-speech"
    twiml_url = f"https://{host}/twiml"

    response = VoiceResponse()
    gather = Gather(
        input="speech",
        action=action_url,
        method="POST",
        language="hi-IN",
        speech_model="phone_call",
        timeout=8,
        speech_timeout="1",
        hints="haan, ji, baat ho sakti hai, nahi, busy hoon, website, AI, IoT"
    )
    gather.say(
        "Namaste! Main Aarav baat kar raha hoon Nexwork Tech se. Kya abhi aapse 1 minute baat ho sakti hai?",
        voice="Polly.Aditi",
        language="hi-IN"
    )
    response.append(gather)
    response.redirect(twiml_url, method="POST")
    return HTMLResponse(content=str(response), media_type="application/xml")

@app.post("/process-speech")
async def process_speech(request: Request, CallSid: str = Form("default"), SpeechResult: str = Form("")):
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or NGROK_DOMAIN
    action_url = f"https://{host}/process-speech"

    print(f"Client Said ({CallSid}): {SpeechResult}")
    history = chat_sessions.setdefault(CallSid, [])

    if not SpeechResult.strip():
        reply = "Maaf kijiyega, aapki awaaz clear nahi aayi. Kya aap phir se bol sakte hain?"
    else:
        history.append(f"Client: {SpeechResult}")
        prompt = f"{SYSTEM_PROMPT}\n\nConversation so far:\n" + "\n".join(history) + "\nAarav:"

        reply = None
        for model_name in ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash"]:
            try:
                ai_res = gemini_client.models.generate_content(
                    model=model_name,
                    contents=prompt
                )
                if ai_res.text and ai_res.text.strip():
                    reply = ai_res.text.strip()
                    print(f"Success with {model_name}: {reply}")
                    break
            except Exception as e:
                print(f"Model {model_name} Error:", e)

        if not reply:
            reply = "Bahut badhiya! Hum aapke business ke liye custom website bana sakte hain. Kya kal hamari team aapke saath ek short Google Meet call schedule kar sakti hai?"

        history.append(f"Aarav: {reply}")

    response = VoiceResponse()
    gather = Gather(
        input="speech",
        action=action_url,
        method="POST",
        language="hi-IN",
        speech_model="phone_call",
        timeout=8,
        speech_timeout="1"
    )
    gather.say(reply, voice="Polly.Aditi", language="hi-IN")
    response.append(gather)
    response.say("Dhanyawad, aapka din shubh ho!", voice="Polly.Aditi", language="hi-IN")
    return HTMLResponse(content=str(response), media_type="application/xml")