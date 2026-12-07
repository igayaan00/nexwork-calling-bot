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
    chat_sessions[call_sid] = []

    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or NGROK_DOMAIN
    action_url = f"https://{host}/process-speech"

    response = VoiceResponse()
    gather = Gather(
        input="speech",
        action=action_url,
        method="POST",
        language="hi-IN",
        speech_timeout="auto"
    )
    gather.say(
        "Namaste! Main Aarav baat kar raha hoon Nexwork Tech se. Kya abhi aapse 1 minute baat ho sakti hai?",
        voice="Polly.Aditi",
        language="hi-IN"
    )
    response.append(gather)
    response.say("Aapki awaaz nahi aayi. Dhanyawad!", voice="Polly.Aditi", language="hi-IN")
    return HTMLResponse(content=str(response), media_type="application/xml")

@app.post("/process-speech")
async def process_speech(request: Request, CallSid: str = Form("default"), SpeechResult: str = Form("")):
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or NGROK_DOMAIN
    action_url = f"https://{host}/process-speech"

    try:
        print(f"Client Said ({CallSid}): {SpeechResult}")
        if not SpeechResult.strip():
            reply = "Maaf kijiyega, aapki awaaz clear nahi aayi. Kya aap phir se bol sakte hain?"
        else:
            history = chat_sessions.setdefault(CallSid, [])
            history.append(f"Client: {SpeechResult}")

            prompt = f"{SYSTEM_PROMPT}\n\nConversation so far:\n" + "\n".join(history) + "\nAarav:"

            ai_res = gemini_client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt
            )
            reply = (ai_res.text or "").strip()
            if not reply:
                reply = "Ji bilkul, hum AI automation aur website development mein help karte hain. Kya aapko iski zaroorat hai?"

            history.append(f"Aarav: {reply}")
            print(f"Aarav Replied: {reply}")

    except Exception as e:
        print("Proimport os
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

    try:
        print(f"Client Said ({CallSid}): {SpeechResult}")
        if not SpeechResult.strip():
            reply = "Maaf kijiyega, aapki awaaz clear nahi aayi. Kya aap phir se bol sakte hain?"
        else:
            history = chat_sessions.setdefault(CallSid, [])
            history.append(f"Client: {SpeechResult}")

            prompt = f"{SYSTEM_PROMPT}\n\nConversation so far:\n" + "\n".join(history) + "\nAarav:"

            ai_res = gemini_client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt
            )
            reply = (ai_res.text or "").strip()
            if not reply:
                reply = "Ji bilkul, hum AI automation aur website development mein help karte hain. Kya aapko iski zaroorat hai?"

            history.append(f"Aarav: {reply}")
            print(f"Aarav Replied: {reply}")

    except Exception as e:
        print("Process Speech Error:", e)
        reply = "Ji zaroor, hum AI automation, website development aur IoT solutions provide karte hain. Aapko kis service mein interest hai?"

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
    return HTMLResponse(content=str(response), media_type="application/xml")cess Speech Error:", e)
        reply = "Ji zaroor, hum AI automation, website development aur IoT solutions provide karte hain. Aapko kis service mein interest hai?"

    response = VoiceResponse()
    gather = Gather(
        input="speech",
        action=action_url,
        method="POST",
        language="hi-IN",
        speech_timeout="auto"
    )
    gather.say(reply, voice="Polly.Aditi", language="hi-IN")
    response.append(gather)
    return HTMLResponse(content=str(response), media_type="application/xml")