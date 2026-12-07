import os
from dotenv import load_dotenv
from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse
from twilio.rest import Client
from twilio.twiml.voice_response import VoiceResponse, Gather
from google import genai
from google.genai import types

load_dotenv()

app = FastAPI()

GEMINI_API_KEY = (os.getenv("GEMINI_API_KEY") or "").strip()
TWILIO_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_NUMBER = os.getenv("TWILIO_PHONE_NUMBER")
NGROK_DOMAIN = os.getenv("NGROK_DOMAIN")

twilio_client = Client(TWILIO_SID, TWILIO_TOKEN)

# Support both AQ. (Vertex Express) and AIzaSy (AI Studio) keys automatically
gemini_clients = []
if GEMINI_API_KEY.startswith("AQ."):
    gemini_clients.append(("vertex", genai.Client(vertexai=True, api_key=GEMINI_API_KEY)))
    gemini_clients.append(("standard", genai.Client(api_key=GEMINI_API_KEY)))
else:
    gemini_clients.append(("standard", genai.Client(api_key=GEMINI_API_KEY)))
    gemini_clients.append(("vertex", genai.Client(vertexai=True, api_key=GEMINI_API_KEY)))

SYSTEM_PROMPT = """
Tum 'Aarav' ho, Nexwork Tech ke Senior Business Consultant.
Tum ek real insaan ki tarah phone call par baat kar rahe ho—bilkul natural, smart, friendly aur conversational Hinglish mein (jaise ek experienced Indian tech consultant baat karta hai).

Tumhari personality aur baat karne ka tarika:
1. Koi robotic ya ratta-mar script mat bolo. Samne wala jo bole, pehle uspar react karo (jaise "Achha, badhiya!", "Bilkul samajh sakta hoon", "Oh nice!"), phir apni baat rakho.
2. Har jawab chota, natural aur crisp rakho (1 se 2 chote sentences max) taaki phone call par real conversation jaisa flow rahe.
3. Tumhari company Nexwork Tech 3 cheezein karti hai: AI Automation (chatbots, calling bots, workflow automation), Website & App Development, aur IoT Solutions.
4. Agar client kisi service mein interest dikhaye (jaise website ya AI), toh turant meeting mat maango—pehle ek smart sawaal poochho (jaise "Kis type ke business ke liye banwani hai?" ya "Abhi koi existing website hai aapki?").
5. Jab client apni requirement bata de, tab naturally bolo ki "Hamare tech lead kal 10 minute Google Meet par aapko exact demo aur estimate dikha sakte hain, kal shaam 5 baje ka time sahi rahega?"
6. Agar client kuch alag pooche (jaise price, location, ya random baat), toh dimag lagakar smartly aur politely jawab do, phir baat ko wapas unke business need par le aao.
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
        hints="haan, ji, baat ho sakti hai, nahi, busy hoon, website, AI, IoT, price, kitna kharcha"
    )
    gather.say(
        "Hello! Main Aarav bol raha hoon Nexwork Tech se. Kaise hain aap? Kya abhi aapse bas 1 minute baat ho sakti hai?",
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
        reply = "Sorry, aapki awaaz kat gayi thi. Ek baar phir se bolenge?"
    else:
        history.append(types.Content(role="user", parts=[types.Part.from_text(text=SpeechResult)]))

        reply = None
        last_error = ""
        for mode, client in gemini_clients:
            for model_name in ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash"]:
                try:
                    ai_res = client.models.generate_content(
                        model=model_name,
                        contents=history,
                        config=types.GenerateContentConfig(
                            system_instruction=SYSTEM_PROMPT,
                            temperature=0.8,
                            max_output_tokens=120
                        )
                    )
                    if ai_res.text and ai_res.text.strip():
                        reply = ai_res.text.strip()
                        print(f"Gemini ({mode}/{model_name}) Replied: {reply}")
                        break
                except Exception as e:
                    last_error = str(e)
                    print(f"[{mode}/{model_name}] Failed: {last_error}")
            if reply:
                break

        if not reply:
            print("ALL GEMINI MODELS FAILED:", last_error)
            reply = "Aapki baat samajh gaya, lekin abhi mera AI brain connect nahi ho paa raha hai. Kripya Render logs check karein."
        else:
            history.append(types.Content(role="model", parts=[types.Part.from_text(text=reply)]))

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
    response.say("Theek hai, phir baat hoti hai. Dhanyawad!", voice="Polly.Aditi", language="hi-IN")
    return HTMLResponse(content=str(response), media_type="application/xml")