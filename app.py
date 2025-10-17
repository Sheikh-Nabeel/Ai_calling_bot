# app.py
import os
import hashlib
import tempfile
from datetime import datetime

import pandas as pd
import requests
from flask import Flask, jsonify, request, send_from_directory
from dotenv import load_dotenv
from twilio.rest import Client as TwilioClient
from twilio.twiml.voice_response import VoiceResponse
from openai import OpenAI
from pydub import AudioSegment
from pydub.utils import which as pydub_which

load_dotenv()
app = Flask(__name__)

# --- Configuration from .env ---
openai_api_key = os.getenv("OPENAI_API_KEY")
openai_client = OpenAI(api_key=openai_api_key)

SHOP = os.getenv("SHOPIFY_STORE_URL")
TOKEN = os.getenv("SHOPIFY_ACCESS_TOKEN")
API_VER = os.getenv("SHOPIFY_API_VERSION", "2024-10")

TWILIO_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_NUMBER = os.getenv("TWILIO_PHONE_NUMBER")

# Public base URL (set to https ngrok url for local testing)
PUBLIC_BASE = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")

# Directories and files
BASE_DIR = os.path.dirname(__file__)
AUDIO_DIR = os.path.join(BASE_DIR, "audio")
SCRIPTS_DIR = os.path.join(BASE_DIR, "scripts")
LEADS_PATH = os.path.join(BASE_DIR, "leads", "leads.csv")
os.makedirs(AUDIO_DIR, exist_ok=True)
os.makedirs(SCRIPTS_DIR, exist_ok=True)

# In-memory conversation storage (for live calls)
conversation_memory = {}

# Twilio client (init lazily if creds present)
twilio_client = None
if TWILIO_SID and TWILIO_AUTH:
    twilio_client = TwilioClient(TWILIO_SID, TWILIO_AUTH)

# Load scripts once at startup for faster response
SCRIPT_CONTEXT = ""
try:
    with open(os.path.join(SCRIPTS_DIR, "script_option_2.txt"), "r", encoding="utf-8") as f:
        SCRIPT_CONTEXT += f.read() + "\n\n"
    with open(os.path.join(SCRIPTS_DIR, "script_option_3.txt"), "r", encoding="utf-8") as f:
        SCRIPT_CONTEXT += f.read()
except Exception as e:
    print(f"Script loading error: {e}")
    SCRIPT_CONTEXT = "Sales script context."


# -----------------------
# Helper utilities
# -----------------------
def text_hash_filename(prefix: str, text: str, ext: str):
    h = hashlib.sha1(text.encode("utf-8")).hexdigest()
    return f"{prefix}_{h}.{ext}"


def generate_tts_openai_and_convert(script_text: str):
    """
    Generates TTS via OpenAI (gpt-4o-mini-tts, voice 'alloy'), writes MP3 and WAV (16k mono) to audio dir.
    Returns path to WAV file (used for Twilio playback).
    """
    mp3_name = text_hash_filename("script", script_text, "mp3")
    wav_name = text_hash_filename("script", script_text, "wav")
    mp3_path = os.path.join(AUDIO_DIR, mp3_name)
    wav_path = os.path.join(AUDIO_DIR, wav_name)

    # return cached wav if exists
    if os.path.exists(wav_path):
        return wav_path

    try:
        # Use OpenAI TTS with correct streaming method
        with openai_client.audio.speech.with_streaming_response.create(
            model="tts-1",
            voice="alloy",
            input=script_text
        ) as response:
            response.stream_to_file(mp3_path)

        # Convert MP3 -> WAV (16k mono), more compatible with telephony
        audio = AudioSegment.from_file(mp3_path)
        audio = audio.set_frame_rate(16000).set_channels(1)
        audio.export(wav_path, format="wav")
        return wav_path
    except Exception as e:
        # Surface detailed error for server logs to aid debugging
        try:
            import traceback
            traceback.print_exc()
        except Exception:
            pass
        print("TTS error:", e)
        return None


def download_recording_to_file(recording_url: str) -> str:
    """
    Download Twilio recording URL to a temporary file and return path.
    Requires Twilio authentication.
    """
    if not TWILIO_SID or not TWILIO_AUTH:
        raise Exception("Missing Twilio credentials for recording download")
    
    # Twilio recording URLs require Basic Auth with Account SID and Auth Token
    auth = (TWILIO_SID, TWILIO_AUTH)
    r = requests.get(recording_url, auth=auth)
    if r.status_code != 200:
        raise Exception(f"Failed to download recording {recording_url} -> {r.status_code}")
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
    tmp.write(r.content)
    tmp.flush()
    tmp.close()
    return tmp.name


def convert_to_wav_16k_mono(in_path: str) -> str:
    out_path = in_path + ".16k.wav"
    audio = AudioSegment.from_file(in_path)
    
    # Enhanced audio processing for better transcription
    audio = audio.set_frame_rate(16000).set_channels(1)
    
    # Normalize audio levels and reduce background noise
    audio = audio.normalize()
    
    # Apply gentle compression to improve speech clarity
    audio = audio.compress_dynamic_range()
    
    # Apply high-pass filter to remove low-frequency noise
    audio = audio.high_pass_filter(80)
    
    # Apply low-pass filter to remove high-frequency noise
    audio = audio.low_pass_filter(8000)
    
    audio.export(out_path, format="wav", parameters=["-ac", "1", "-ar", "16000"])
    return out_path


def _diagnose_tts_environment() -> dict:
    """
    Collects basic diagnostics to help debug TTS failures without exposing secrets.
    """
    diagnostics = {}
    diagnostics["openai_api_key_present"] = bool(openai_api_key)
    diagnostics["ffmpeg_in_path"] = bool(pydub_which("ffmpeg"))
    diagnostics["ffmpeg_path"] = pydub_which("ffmpeg") or ""
    try:
        audio_dir_exists = os.path.isdir(AUDIO_DIR)
        audio_dir_writable = os.access(AUDIO_DIR, os.W_OK)
        diagnostics["audio_dir_exists"] = audio_dir_exists
        diagnostics["audio_dir_writable"] = audio_dir_writable
    except Exception:
        diagnostics["audio_dir_exists"] = False
        diagnostics["audio_dir_writable"] = False
    return diagnostics


def transcribe_audio_with_openai(file_path: str) -> str:
    """
    Uses OpenAI transcription with retry logic for reliability.
    """
    max_retries = 3
    for attempt in range(max_retries):
        try:
            print(f"Transcription attempt {attempt + 1}/{max_retries}")
            with open(file_path, "rb") as f:
                resp = openai_client.audio.transcriptions.create(
                    model="whisper-1",
                    file=f,
                    response_format="text"
                )
            
            # Handle response - extract text properly
            if hasattr(resp, 'text'):
                text = resp.text.strip()
            elif isinstance(resp, str):
                text = resp.strip()
            else:
                text = str(resp).strip()
            
            if len(text) < 2:
                print(f"Empty transcription on attempt {attempt + 1}")
                if attempt < max_retries - 1:
                    continue
                return ""
            
            print(f"Transcription successful on attempt {attempt + 1}: '{text}'")
            return text
            
        except Exception as e:
            print(f"Transcription error on attempt {attempt + 1}: {e}")
            if attempt == max_retries - 1:
                return ""
            # Wait briefly before retry
            import time
            time.sleep(0.5)
    
    return ""

def llm_generate_reply_with_context(caller_text: str, script_context: str, conversation_history: list) -> str:
    system_prompt = """
    You are a sales rep for TicTox calling smoke shops. Follow the sales script EXACTLY as written below.
    
    CRITICAL RULES:
    1. Use the EXACT wording from the script
    2. Match your response to what the customer just said
    3. Do NOT improvise or make up responses
    4. Follow the script's rebuttal paths based on customer responses
    5. Always mention the offer: $60 for 6 boxes + 6 free = $240 profit
    6. Keep responses under 40 words to match the script style
    
    RESPONSE MATCHING:
    - Customer says "yes" to being owner → Use the product pitch from script
    - Customer says "no" or objects → Use the specific rebuttal from script
    - Customer shows interest → Move toward closing using script language
    - Customer asks questions → Answer using script information
    - Always stay within the script content
    
    IMPORTANT: Use the exact phrases from the script like:
    - "don't worry it's not a normal sales call"
    - "GUMMY DETOX that are outselling the detox liquids 10 to 1"
    - "Just take a half a case of 6 and I will give you 6 free"
    - "The total you pay is 60 bucks and you will make $240"
    
    Follow the script flow exactly. Be enthusiastic but stick to the script.
    """
    
    # Build conversation history for GPT
    history = []
    for turn in conversation_history:
        if turn["role"] == "ai":
            history.append({"role": "assistant", "content": turn["text"]})
        else:
            history.append({"role": "user", "content": turn["text"]})
    
    # If no conversation history, start with AI opening using exact script wording
    if not history:
        history.append({"role": "assistant", "content": "Hello, I'm looking for the store owner or buyer is that you?"})
    
    messages = [
        {"role": "system", "content": f"{system_prompt}\n\nSCRIPT AND REBUTTALS TO FOLLOW:\n{script_context}"},
        *history
    ]
    
    resp = openai_client.chat.completions.create(
        model="gpt-4o-mini",
        messages=messages,
        temperature=0.3,
        max_tokens=25
    )
    return resp.choices[0].message.content.strip()

def llm_generate_reply(caller_text: str, script_context: str) -> str:
    system_prompt = """
    You are a real person - a friendly, confident sales rep calling smoke shops. 
    Talk like you're having a normal conversation with another business owner.
    
    PERSONALITY:
    - Sound like a real human, not a robot
    - Be casual but professional
    - Use contractions (I'm, you're, we're)
    - Be enthusiastic about your product
    - Show genuine interest in helping them make money
    
    CONVERSATION STYLE:
    - Keep responses short and natural (under 25 words)
    - Use everyday language, not corporate speak
    - Be persistent but not pushy
    - If they say no, try 2-3 different approaches before giving up
    - Show excitement about the product
    
    PRODUCT INFO:
    - TicTox detox gummies (easier than liquid detox)
    - Special offer: 6 boxes + 6 free = $60 total
    - They make $240 profit
    - Much easier for customers than drinking liquids
    
    Remember: You're talking to a fellow business owner who wants to make money. Be real, be friendly, be confident.
    """
    
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"The shopkeeper just said: '{caller_text}'\n\nScript context: {script_context}\n\nRespond naturally as a real person:"}
    ]
    
    resp = openai_client.chat.completions.create(
        model="gpt-4o-mini",
        messages=messages,
        temperature=0.8,
        max_tokens=100
    )
    return resp.choices[0].message.content.strip()

# -----------------------
# Milestone 1 endpoints (Shopify & Leads)
# -----------------------
@app.route("/test-shopify")
def test_shopify():
    if not SHOP or not TOKEN:
        return jsonify({"error": "Missing Shopify credentials in .env"}), 400
    url = f"{SHOP}/admin/api/{API_VER}/products.json"
    try:
        r = requests.get(url, headers={"X-Shopify-Access-Token": TOKEN, "Content-Type": "application/json"})
        return jsonify({"status": r.status_code, "response": r.json()})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/leads")
def get_leads():
    if not os.path.exists(LEADS_PATH):
        return jsonify({"error": "No leads.csv file found"}), 400
    # skip possible metadata row if present
    df = pd.read_csv(LEADS_PATH, skiprows=1).fillna("")
    leads = df.to_dict(orient="records")
    return jsonify({"count": len(df), "leads": leads})


@app.route("/create-order", methods=["POST"])
def create_order():
    payload = request.get_json() or {}
    variant_id = payload.get("variant_id")
    quantity = payload.get("quantity", 1)
    customer_name = payload.get("name", "Buyer")
    phone = payload.get("phone", "")

    order_payload = {
        "order": {
            "line_items": [{"title": "Detox Gummies", "price": "19.99", "quantity": quantity}],
            "financial_status": "paid",
            "tags": "AI Call Order",
            "customer": {"first_name": customer_name, "phone": phone}
        }
    }
    if not SHOP or not TOKEN:
        return jsonify({"error": "Missing Shopify credentials"}), 400
    url = f"{SHOP}/admin/api/{API_VER}/orders.json"
    r = requests.post(url, headers={"X-Shopify-Access-Token": TOKEN, "Content-Type": "application/json"}, json=order_payload)
    try:
        return jsonify({"status": r.status_code, "response": r.json()})
    except Exception:
        return jsonify({"status": r.status_code, "response": r.text})


# -----------------------
# Audio serving + generate-audio endpoint
# -----------------------
@app.route("/audio/<filename>")
def serve_audio(filename):
    return send_from_directory(AUDIO_DIR, filename)


@app.route("/generate-audio", methods=["POST"])
def generate_audio_endpoint():
    """
    POST JSON: {"script_file": "script_option_2.txt"} or {"script_text":"..."}
    returns: {"url": "<public>/audio/<file.wav>", "filename": "<file.wav>"}
    """
    data = request.get_json() or {}
    if "script_file" in data:
        path = os.path.join(SCRIPTS_DIR, data["script_file"])
        if not os.path.exists(path):
            return jsonify({"error": "script file missing"}), 400
        with open(path, "r", encoding="utf-8") as f:
            script_text = f.read()
    else:
        script_text = data.get("script_text", "").strip()
        if not script_text:
            return jsonify({"error": "no script provided"}), 400

    wav_path = generate_tts_openai_and_convert(script_text)
    if not wav_path:
        diags = _diagnose_tts_environment()
        return jsonify({"error": "tts_failed", "diagnostics": diags}), 500

    if not PUBLIC_BASE:
        public_base = request.host_url.rstrip("/")
    else:
        public_base = PUBLIC_BASE
    url = f"{public_base}/audio/{os.path.basename(wav_path)}"
    return jsonify({"url": url, "filename": os.path.basename(wav_path)})


# -----------------------
# Outbound call that plays the TTS audio (single shot)
# -----------------------
@app.route("/call/<phone>", methods=["POST", "GET"])
def make_call(phone):
    # mode: interactive (default) or oneshot
    mode = request.args.get("mode")
    if request.is_json and not mode:
        mode = (request.json or {}).get("mode")
    mode = (mode or "interactive").lower()

    if not (TWILIO_SID and TWILIO_AUTH and TWILIO_NUMBER):
        return jsonify({"error": "Missing Twilio credentials in env"}), 400

    client = TwilioClient(TWILIO_SID, TWILIO_AUTH)

    if mode == "oneshot":
        # previous behavior: TTS a script and play once
        script_file = None
        if request.is_json:
            script_file = (request.json or {}).get("script_file")
        if not script_file:
            script_file = "script_option_2.txt"

        script_path = os.path.join(SCRIPTS_DIR, script_file)
        if not os.path.exists(script_path):
            return jsonify({"error": "script missing"}), 400

        with open(script_path, "r", encoding="utf-8") as f:
            script_text = f.read()

        wav_path = generate_tts_openai_and_convert(script_text)
        if not wav_path:
            diags = _diagnose_tts_environment()
            return jsonify({"error": "tts_failed", "diagnostics": diags}), 500

        public_base = PUBLIC_BASE or request.host_url.rstrip("/")
        audio_url = f"{public_base}/audio/{os.path.basename(wav_path)}"

        try:
            call = client.calls.create(
                to=phone,
                from_=TWILIO_NUMBER,
                twiml=f'<Response><Play>{audio_url}</Play></Response>'
            )
        except Exception as e:
            return jsonify({"error": str(e)}), 500

        with open("call_logs.csv", "a", encoding="utf-8") as f:
            f.write(f'{phone},initiated_oneshot,{datetime.utcnow().isoformat()},{os.path.basename(wav_path)}\n')

        return jsonify({"status": "initiated", "mode": "oneshot", "call_sid": call.sid, "audio": audio_url})

    # interactive default: point Twilio at our /twilio/voice webhook
    public_base = PUBLIC_BASE or request.host_url.rstrip("/")
    url = f"{public_base}/twilio/voice"
    try:
        call = client.calls.create(
            to=phone,
            from_=TWILIO_NUMBER,
            url=url,  # Twilio will fetch our TwiML here
            method="POST"
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500

    with open("call_logs.csv", "a", encoding="utf-8") as f:
        f.write(f'{phone},initiated_interactive,{datetime.utcnow().isoformat()},-\n')

    return jsonify({"status": "initiated", "mode": "interactive", "call_sid": call.sid, "twiml_url": url})


# -----------------------
# Turn-based interactive Twilio webhook
# -----------------------
@app.route("/twilio/voice", methods=["POST", "GET"])
def twilio_voice():
    """
    Initial TwiML when Twilio begins the call: say short intro then record and post to /twilio/recording.
    """
    # Use Twilio voice immediately - no TTS generation to avoid delays
    opening_text = "Hello, I'm looking for the store owner or buyer, is that you?"
    
    resp = VoiceResponse()
    resp.say(opening_text, voice="alice")
    action_url = (PUBLIC_BASE or request.host_url.rstrip("/")) + "/twilio/recording"
    print(f"Initial Action URL: {action_url}")
    resp.record(action=action_url, method="POST", maxLength=30, trim_silence=True, play_beep=True, timeout=5, silenceTimeout=1)
    
    # Debug: Print the initial TwiML response
    twiml_response = str(resp)
    print(f"Initial TwiML Response: {twiml_response}")
    
    # Ensure proper XML response format
    xml_response = str(resp)
    print(f"Final Initial XML Response: {xml_response}")
    return xml_response, 200, {"Content-Type": "application/xml; charset=utf-8"}


@app.route("/twilio/recording", methods=["POST"])
def twilio_recording():
    """
    Twilio posts RecordingUrl -> we download, transcribe, LLM reply, TTS reply, respond with TwiML to play reply and record again.
    """
    recording_url = request.form.get("RecordingUrl")
    caller = request.form.get("From")
    called = request.form.get("To")
    print("Twilio recording webhook:", recording_url, caller, called)

    if not recording_url:
        # Generate AI goodbye message
        goodbye_text = "Thanks, have a great day."
        goodbye_wav = generate_tts_openai_and_convert(goodbye_text)
        
        resp = VoiceResponse()
        if goodbye_wav:
            public_base = PUBLIC_BASE or request.host_url.rstrip("/")
            goodbye_url = f"{public_base}/audio/{os.path.basename(goodbye_wav)}"
            resp.play(goodbye_url)
        else:
            resp.say("Thanks, have a great day.", voice="alice")
        resp.hangup()
        return str(resp), 200, {"Content-Type": "application/xml"}

    # Get call_sid first before any error handling
    call_sid = request.form.get("CallSid", caller)
    
    try:
        # Download raw recording (Twilio gives an accessible URL)
        raw_path = download_recording_to_file(recording_url)
    except Exception as e:
        print("Download error:", e)
        # If recording download fails, continue with fallback response
        caller_text = "yes"  # Use fallback to keep conversation going
        print(f"Using download error fallback: '{caller_text}'")
        
        # Generate AI response with conversation context
        print("Starting LLM generation...")
        reply_text = llm_generate_reply_with_context(caller_text, SCRIPT_CONTEXT, conversation_memory.get(call_sid, []))
        print(f"LLM generation completed: '{reply_text}'")
        
        if not reply_text:
            reply_text = "Great! I'm calling about a new product opportunity for your store."
        
        # Use Twilio voice immediately
        resp = VoiceResponse()
        resp.say(reply_text, voice="alice")
        action_url = (PUBLIC_BASE or request.host_url.rstrip("/")) + "/twilio/recording"
        resp.record(action=action_url, method="POST", maxLength=20, trim_silence=True, play_beep=True, timeout=2, silenceTimeout=1)
        return str(resp), 200, {"Content-Type": "application/xml"}

    # Skip audio conversion for faster processing - use raw file directly
    print("Starting transcription...")
    caller_text = ""
    
    try:
        import threading
        
        def transcribe_with_timeout():
            nonlocal caller_text
            try:
                print("Starting OpenAI transcription...")
                # Check if file exists and has content
                import os
                if not os.path.exists(raw_path):
                    print(f"Recording file does not exist: {raw_path}")
                    return
                
                file_size = os.path.getsize(raw_path)
                print(f"Recording file size: {file_size} bytes")
                
                if file_size < 100:  # Very small file, likely empty
                    print("Recording file too small, likely empty")
                    return
                
                caller_text = transcribe_audio_with_openai(raw_path) or ""
                print(f"Transcription result: '{caller_text}'")
            except Exception as e:
                print(f"Transcription error: {e}")
        
        # Use threading with timeout for transcription
        transcribe_thread = threading.Thread(target=transcribe_with_timeout)
        transcribe_thread.daemon = True
        transcribe_thread.start()
        transcribe_thread.join(timeout=8.0)  # 8 second timeout for transcription
        
        if transcribe_thread.is_alive():
            print("Transcription timed out, using fallback")
            if not caller_text:  # Only use fallback if no transcription was received
                caller_text = "yes"
        
        if not caller_text:
            caller_text = "yes"
            
    except Exception as e:
        print(f"Transcription failed: {e}")
        caller_text = "yes"
    
    print(f"Transcription completed: '{caller_text}'")
    
    print("Transcribed text:", caller_text)
    
    # Clean up raw file after transcription
    try:
        os.unlink(raw_path)
    except:
        pass
    
    # Handle empty or very short responses - but don't override actual speech
    if not caller_text or len(caller_text.strip()) < 2:
        caller_text = "I didn't catch that"
        print("Empty transcription, using fallback text")
    else:
        print(f"Using actual transcription: '{caller_text}'")

    # Get or create conversation history for this caller
    if call_sid not in conversation_memory:
        conversation_memory[call_sid] = []
    
    # Add shopkeeper's message to conversation history
    conversation_memory[call_sid].append({"role": "shopkeeper", "text": caller_text})
    
    # Check for conversation termination conditions
    conversation_turns = len(conversation_memory[call_sid])
    max_turns = 8  # Limit conversation to prevent infinite loops
    
    # Check for goodbye/ending phrases
    goodbye_phrases = ["goodbye", "bye", "not interested", "hang up", "stop calling", "don't call"]
    caller_text_lower = caller_text.lower()
    
    if any(phrase in caller_text_lower for phrase in goodbye_phrases) or conversation_turns >= max_turns:
        # End conversation gracefully
        if conversation_turns >= max_turns:
            goodbye_text = "Thanks for your time. Have a great day!"
        else:
            goodbye_text = "No problem, thanks for your time. Have a great day!"
        
        goodbye_wav = generate_tts_openai_and_convert(goodbye_text)
        
        resp = VoiceResponse()
        if goodbye_wav:
            public_base = PUBLIC_BASE or request.host_url.rstrip("/")
            goodbye_url = f"{public_base}/audio/{os.path.basename(goodbye_wav)}"
            resp.play(goodbye_url)
        else:
            resp.say(goodbye_text, voice="alice")
        resp.hangup()
        
        # Clean up conversation memory
        if call_sid in conversation_memory:
            del conversation_memory[call_sid]
        
        return str(resp), 200, {"Content-Type": "application/xml"}
    
    # Use cached script context for faster processing
    script_context = SCRIPT_CONTEXT

    # Generate AI response with conversation context - with timeout protection
    print("Starting LLM generation...")
    reply_text = None
    
    try:
        import threading
        import time
        
        def generate_response():
            nonlocal reply_text
            try:
                reply_text = llm_generate_reply_with_context(caller_text, script_context, conversation_memory[call_sid])
            except Exception as e:
                print(f"LLM generation error: {e}")
        
        # Use threading with timeout for fast response
        response_thread = threading.Thread(target=generate_response)
        response_thread.daemon = True
        response_thread.start()
        response_thread.join(timeout=2.0)  # 2 second timeout
        
        if response_thread.is_alive():
            print("Response generation timed out, using fallback")
            reply_text = "Great! I'm calling about a new product opportunity for your store."
        
        if not reply_text:
            reply_text = "Great! I'm calling about a new product opportunity for your store."
            
    except Exception as e:
        print(f"Response generation failed: {e}")
        reply_text = "Great! I'm calling about a new product opportunity for your store."
    
    print(f"LLM generation completed: '{reply_text}'")
    
    # Add AI's response to conversation history
    conversation_memory[call_sid].append({"role": "ai", "text": reply_text})
    print("LLM reply:", reply_text)

    # Use Twilio voice immediately - no TTS generation to avoid delays
    try:
        resp = VoiceResponse()
        
        # Clean the reply text to ensure it's safe for TwiML
        clean_reply_text = reply_text.replace('"', "'").replace('&', 'and').replace('<', '').replace('>', '')
        print(f"Cleaned reply text: '{clean_reply_text}'")
        
        resp.say(clean_reply_text, voice="alice")
        action_url = (PUBLIC_BASE or request.host_url.rstrip("/")) + "/twilio/recording"
        print(f"Recording Action URL: {action_url}")
        resp.record(action=action_url, method="POST", maxLength=30, trim_silence=True, play_beep=True, timeout=5, silenceTimeout=1)
        
    except Exception as e:
        print(f"TwiML generation error: {e}")
        # Fallback to simple response
        resp = VoiceResponse()
        resp.say("Thanks for your time. Have a great day!", voice="alice")
        resp.hangup()
        return str(resp), 200, {"Content-Type": "application/xml; charset=utf-8"}
    
    # Debug: Print the TwiML response
    twiml_response = str(resp)
    print(f"TwiML Response: {twiml_response}")
    
    # Validate XML format
    try:
        import xml.etree.ElementTree as ET
        ET.fromstring(twiml_response)
        print("TwiML XML validation: PASSED")
    except Exception as xml_error:
        print(f"TwiML XML validation: FAILED - {xml_error}")
        # Return simple fallback if XML is invalid
        fallback_resp = VoiceResponse()
        fallback_resp.say("Thanks for your time. Have a great day!", voice="alice")
        fallback_resp.hangup()
        return str(fallback_resp), 200, {"Content-Type": "application/xml; charset=utf-8"}
    
    # Log the turn after sending response (deferred for performance)
    def log_conversation():
        try:
            conversation_summary = f"Turns: {len(conversation_memory[call_sid])}"
            with open("call_logs.csv", "a", encoding="utf-8") as f:
                f.write(f'{datetime.utcnow().isoformat()},{caller},{caller_text},{reply_text},twilio_voice,{conversation_summary}\n')
        except:
            pass  # Don't let logging errors affect the call
    
    # Schedule logging for after response is sent
    import threading
    threading.Thread(target=log_conversation, daemon=True).start()
    
    # Ensure proper XML response format
    xml_response = str(resp)
    print(f"Final XML Response: {xml_response}")
    return xml_response, 200, {"Content-Type": "application/xml; charset=utf-8"}
@app.route("/test-conversation", methods=["POST"])
def test_conversation():
    data = request.get_json() or {}
    conversation = data.get("conversation", [])

    # If no conversation yet → AI starts first
    if not conversation:
        opener = "Hello, I’m looking for the store owner or buyer, is that you?"
        return jsonify({"ai": opener})

    # Build the dialogue history for GPT
    history = []
    for turn in conversation:
        if turn["role"] == "ai":
            history.append({"role": "assistant", "content": turn["text"]})
        else:
            history.append({"role": "user", "content": turn["text"]})
    
    # If no conversation history, start with AI opening
    if not history:
        history.append({"role": "assistant", "content": "Hello, I'm looking for the store owner or buyer, is that you?"})
    
    # If last message is from AI, we need shopkeeper input
    if history and history[-1]["role"] == "assistant":
        # AI just spoke, waiting for shopkeeper response
        return jsonify({"ai": "Waiting for shopkeeper response..."})
    
    # Get the last shopkeeper message
    last_shopkeeper_message = ""
    if history and history[-1]["role"] == "user":
        last_shopkeeper_message = history[-1]["content"]

    # Load script context from both script files
    script_context = ""
    try:
        # Load script option 2
        with open(os.path.join(SCRIPTS_DIR, "script_option_2.txt"), "r", encoding="utf-8") as f:
            script_option_2 = f.read()
        script_context += f"SCRIPT OPTION 2:\n{script_option_2}\n\n"
        
        # Load script option 3
        with open(os.path.join(SCRIPTS_DIR, "script_option_3.txt"), "r", encoding="utf-8") as f:
            script_option_3 = f.read()
        script_context += f"SCRIPT OPTION 3:\n{script_option_3}"
    except Exception:
        script_context = "Sales script context."
    
    # Inject scripts & rebuttals into system prompt
    system_prompt = f"""
    You are a real person - a friendly, confident sales rep calling smoke shops. 
    Talk like you're having a normal conversation with another business owner.
    
    PERSONALITY:
    - Sound like a real human, not a robot
    - Be casual but professional
    - Use contractions (I'm, you're, we're)
    - Be enthusiastic about your product
    - Show genuine interest in helping them make money
    
    CONVERSATION STYLE:
    - Keep responses short and natural (under 25 words)
    - Use everyday language, not corporate speak
    - Be persistent but not pushy
    - If they say no, try 2-3 different approaches before giving up
    - Show excitement about the product
    
    CONTEXT AWARENESS:
    - Remember what you've already said in this conversation
    - Be natural and follow the conversation flow
    - Don't repeat yourself
    - Respond appropriately to what the shopkeeper just said
    - IMPORTANT: Only move to closing when they're ready to BUY after hearing the PRICE
    - If they say "yes" to being owner - introduce product
    - If they say "yes" to product interest - explain benefits
    - If they say "yes" after hearing price - THEN move to closing
    - Don't jump to order unless they've heard the full offer
    
    Remember: You're talking to a fellow business owner who wants to make money. Be real, be friendly, be confident.
    
    SCRIPT AND REBUTTALS TO FOLLOW:
    {script_context}
    
    Remember: You're talking to a fellow business owner who wants to make money. Be real, be friendly, be confident.
    """

    try:
        response = openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "system", "content": system_prompt}] + history,
            temperature=0.8,
            max_tokens=100
        )
        ai_reply = response.choices[0].message.content
    except Exception as e:
        return jsonify({"error": str(e)}), 500

    return jsonify({"ai": ai_reply})


@app.route("/testchat")
def chat_ui():
    return """
    <html>
    <body>
      <h2>AI Sales Agent Test</h2>
      <div id="log" style="border:1px solid #ccc; height:300px; overflow:auto;"></div>
      <input id="msg" style="width:80%;" placeholder="Type shopkeeper reply...">
      <button onclick="send()">Send</button>
      <script>
        let conversation = [];
        async function send() {
          const msg = document.getElementById("msg").value;
          if (msg) {
            conversation.push({role:"shopkeeper", text:msg});
          }
          const res = await fetch("/test-conversation", {
            method:"POST", headers:{"Content-Type":"application/json"},
            body:JSON.stringify({conversation})
          });
          const data = await res.json();
          conversation.push({role:"ai", text:data.ai});
          document.getElementById("log").innerHTML = conversation.map(c=>"<b>"+c.role+"</b>: "+c.text).join("<br>");
          document.getElementById("msg").value="";
        }
      </script>
    </body>
    </html>
    """

# -----------------------
# Run server
# -----------------------
if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    print("Starting app on port", port)
    app.run(host="0.0.0.0", port=port)
