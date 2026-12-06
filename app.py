import os
import io
import shutil
import torch
import soundfile as sf
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse, JSONResponse
from chatterbox.mtl_tts import ChatterboxMultilingualTTS

app = FastAPI()

device = "cpu"
torch.set_num_threads(4)

VOICES_DIR = os.path.join(os.getcwd(), "saved_voices")
os.makedirs(VOICES_DIR, exist_ok=True)

print("Multilingual Indian Accent Voice Studio load ho raha hai...")
model = ChatterboxMultilingualTTS.from_pretrained(device=device)
print("Studio ready hai!")

HTML_PAGE = """
<!DOCTYPE html>
<html lang="hi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>AURA Indian Voice Studio</title>
    <style>
        * { box-sizing: border-box; }
        body { background: #000000; color: #f5f5f5; font-family: system-ui, -apple-system, sans-serif; padding: 16px; max-width: 640px; margin: auto; }
        .header { display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid #222; padding-bottom: 12px; margin-bottom: 18px; }
        .header h2 { margin: 0; font-size: 20px; color: #ffffff; }
        .badge { background: #18181b; border: 1px solid #333; color: #00ffcc; padding: 4px 10px; border-radius: 20px; font-size: 12px; }
        .card { background: #0a0a0a; border: 1px solid #222; border-radius: 12px; padding: 16px; margin-bottom: 16px; }
        label { display: block; margin-top: 12px; font-size: 13px; color: #a1a1aa; font-weight: 600; }
        select, input[type="text"], textarea, input[type="file"] { width: 100%; margin-top: 6px; padding: 11px; background: #121212; color: #fff; border: 1px solid #2e2e2e; border-radius: 8px; font-size: 14px; }
        input[type="range"] { width: 100%; margin-top: 8px; accent-color: #00ffcc; }
        button { width: 100%; padding: 13px; background: #ffffff; color: #000000; font-weight: 700; border: none; border-radius: 8px; font-size: 15px; cursor: pointer; margin-top: 16px; }
        button.rec { background: #dc2626; color: #fff; margin-top: 8px; }
        button:disabled { opacity: 0.4; cursor: not-allowed; }
        audio { width: 100%; margin-top: 16px; border-radius: 8px; }
        .dl-btn { display: none; text-align: center; background: #00ffcc; color: #000; text-decoration: none; padding: 12px; border-radius: 8px; font-weight: 700; margin-top: 10px; }
        .status { margin-top: 10px; font-size: 13px; color: #00ffcc; min-height: 18px; }
        .tip { font-size: 12px; color: #71717a; margin-top: 6px; }
    </style>
</head>
<body>
    <div class="header">
        <h2>AURA Indian Voice Studio</h2>
        <span class="badge">Hindi &amp; Indian Accent</span>
    </div>

    <div class="card">
        <label>Step 1: Saved Voice Chunein ya Nayi Indian Awaaz Add Karein</label>
        <select id="savedVoiceSelect">
            <option value="">-- Nayi Audio File / Mic Use Karein --</option>
        </select>

        <div id="newVoiceBox">
            <label>Indian Awaaz ka Sample Upload Karein (8-15 sec WAV/MP3):</label>
            <input type="file" id="voiceFile" accept="audio/*">
            <div class="tip">Tip: Bilkul asli Indian accent ke liye Hindi ya Indian English mein boli gayi saaf audio dalein.</div>

            <button type="button" class="rec" id="recBtn">Mic Se 8 Sec Record Karein</button>

            <label>Is Awaaz ko Library Mein Save Karein (Optional Naam):</label>
            <input type="text" id="voiceName" placeholder="Jaise: Apni_Awaaz ya Desi_Hero">
        </div>
    </div>

    <div class="card">
        <label>Step 2: Bhasha aur Accent Chunein</label>
        <select id="langSelect">
            <option value="hi" selected>Hindi (Shuddh Indian Accent - देवनागरी ya Hinglish)</option>
            <option value="en">English (Indian Accent - Reference Audio ke hisab se)</option>
        </select>

        <label>Step 3: Jo Bulwana Hai Wo Text Likhein</label>
        <textarea id="textInput" rows="4" placeholder="उदाहरण: नमस्ते भाई, आज हम अपना नया प्रोजेक्ट लॉन्च कर रहे हैं!" required></textarea>
        <div class="tip">Best Hindi pronunciation ke liye Hindi shabdon ko देवनागरी (जैसे: नमस्ते, कैसे हो) mein likhein.</div>

        <label>Emotion &amp; Naturalness: <span id="exVal">0.55</span></label>
        <input type="range" id="exaggeration" min="0.2" max="1.0" step="0.05" value="0.55" oninput="document.getElementById('exVal').innerText=this.value">

        <button type="button" id="genBtn" onclick="generateSpeech()">Awaaz Generate Karein</button>
        <div class="status" id="statusText"></div>

        <audio id="audioPlayer" controls style="display:none;"></audio>
        <a id="downloadLink" class="dl-btn" download="aura_indian_voice.wav">Audio Download Karein (WAV)</a>
    </div>

    <script>
        let recordedBlob = null;
        let mediaRecorder = null;

        async function loadVoices() {
            const res = await fetch('/api/voices');
            const data = await res.json();
            const sel = document.getElementById('savedVoiceSelect');
            sel.innerHTML = '<option value="">-- Nayi Audio File / Mic Use Karein --</option>';
            data.voices.forEach(v => {
                const opt = document.createElement('option');
                opt.value = v;
                opt.innerText = "Saved Voice: " + v;
                sel.appendChild(opt);
            });
        }
        loadVoices();

        document.getElementById('savedVoiceSelect').onchange = (e) => {
            document.getElementById('newVoiceBox').style.display = e.target.value ? 'none' : 'block';
        };

        document.getElementById('recBtn').onclick = async () => {
            const btn = document.getElementById('recBtn');
            if (mediaRecorder && mediaRecorder.state === "recording") {
                mediaRecorder.stop();
                btn.innerText = "Mic Se 8 Sec Record Karein";
                return;
            }
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            mediaRecorder = new MediaRecorder(stream);
            const chunks = [];
            mediaRecorder.ondataavailable = e => chunks.push(e.data);
            mediaRecorder.onstop = () => {
                recordedBlob = new Blob(chunks, { type: 'audio/wav' });
                document.getElementById('statusText').innerText = "Mic recording tayar hai! Ab text likh kar generate karein.";
                stream.getTracks().forEach(t => t.stop());
            };
            mediaRecorder.start();
            btn.innerText = "Recording... (Rokne ke liye dabayein)";
            setTimeout(() => { if (mediaRecorder && mediaRecorder.state === "recording") mediaRecorder.stop(); btn.innerText = "Mic Se 8 Sec Record Karein"; }, 8000);
        };

        async function generateSpeech() {
            const btn = document.getElementById('genBtn');
            const status = document.getElementById('statusText');
            const player = document.getElementById('audioPlayer');
            const dl = document.getElementById('downloadLink');

            const text = document.getElementById('textInput').value.trim();
            const langId = document.getElementById('langSelect').value;
            const savedVoice = document.getElementById('savedVoiceSelect').value;
            const fileInput = document.getElementById('voiceFile').files[0];
            const voiceName = document.getElementById('voiceName').value.trim();

            if (!text) { alert("Pehle text likhein!"); return; }
            if (!savedVoice && !fileInput && !recordedBlob) { alert("Pehle koi saved voice chunein ya audio upload/record karein!"); return; }

            btn.disabled = true;
            status.innerText = "Indian accent mein awaaz clone ho rahi hai (6-12 sec lagenge)...";
            player.style.display = "none";
            dl.style.display = "none";

            const formData = new FormData();
            formData.append("text", text);
            formData.append("language_id", langId);
            formData.append("exaggeration", document.getElementById('exaggeration').value);
            if (savedVoice) formData.append("saved_voice", savedVoice);
            if (voiceName) formData.append("save_as", voiceName);
            if (fileInput) formData.append("audio_prompt", fileInput);
            else if (recordedBlob) formData.append("audio_prompt", recordedBlob, "mic_record.wav");

            try {
                const res = await fetch('/api/clone', { method: 'POST', body: formData });
                if (!res.ok) throw new Error(await res.text());
                const blob = await res.blob();
                const url = URL.createObjectURL(blob);
                player.src = url;
                player.style.display = "block";
                player.play();
                dl.href = url;
                dl.style.display = "block";
                status.innerText = "Awaaz taiyar hai!";
                if (voiceName) loadVoices();
            } catch (err) {
                status.innerText = "Error: " + err.message;
            }
            btn.disabled = false;
        }
    </script>
</body>
</html>
"""

@app.get("/", response_class=HTMLResponse)
async def home():
    return HTML_PAGE

@app.get("/api/voices")
async def list_voices():
    files = [f.replace(".wav", "") for f in os.listdir(VOICES_DIR) if f.endswith(".wav")]
    return JSONResponse({"voices": sorted(files)})

@app.post("/api/clone")
async def clone_voice(
    text: str = Form(...),
    language_id: str = Form("hi"),
    exaggeration: float = Form(0.55),
    saved_voice: str = Form(""),
    save_as: str = Form(""),
    audio_prompt: UploadFile = File(None)
):
    temp_input = None
    prompt_path = None

    if saved_voice:
        candidate = os.path.join(VOICES_DIR, f"{saved_voice}.wav")
        if not os.path.exists(candidate):
            raise HTTPException(status_code=404, detail="Saved voice nahi mili")
        prompt_path = candidate
    elif audio_prompt:
        temp_input = os.path.join(VOICES_DIR, f"temp_{audio_prompt.filename}")
        with open(temp_input, "wb") as f:
            f.write(await audio_prompt.read())
        prompt_path = temp_input
        if save_as:
            clean_name = "".join(c for c in save_as if c.isalnum() or c in ("-", "_"))
            if clean_name:
                shutil.copy(temp_input, os.path.join(VOICES_DIR, f"{clean_name}.wav"))
    else:
        raise HTTPException(status_code=400, detail="Audio sample zaroori hai")

    try:
        wav = model.generate(
            text,
            language_id=language_id,
            audio_prompt_path=prompt_path,
            exaggeration=exaggeration,
            cfg_weight=0.5
        )
        buf = io.BytesIO()
        audio_np = wav.squeeze(0).cpu().numpy()
        sf.write(buf, audio_np, model.sr, format="WAV")
        buf.seek(0)
        return StreamingResponse(buf, media_type="audio/wav")
    finally:
        if temp_input and os.path.exists(temp_input):
            os.remove(temp_input)

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("SERVER_PORT") or os.environ.get("PORT") or 8000)
    uvicorn.run(app, host="0.0.0.0", port=port)
de=404, detail="Saved voice nahi mili")
        prompt_path = candidate
    elif audio_prompt:
        temp_input = f"/tmp/{audio_prompt.filename}"
        with open(temp_input, "wb") as f:
            f.write(await audio_prompt.read())
        prompt_path = temp_input
        if save_as:
            clean_name = "".join(c for c in save_as if c.isalnum() or c in ("-", "_"))
            if clean_name:
                shutil.copy(temp_input, os.path.join(VOICES_DIR, f"{clean_name}.wav"))
    else:
        raise HTTPException(status_code=400, detail="Audio sample zaroori hai")

    try:
        wav = model.generate(
            text,
            language_id=language_id,
            audio_prompt_path=prompt_path,
            exaggeration=exaggeration,
            cfg_weight=0.5
        )
        buf = io.BytesIO()
        audio_np = wav.squeeze(0).cpu().numpy()
        sf.write(buf, audio_np, model.sr, format="WAV")
        buf.seek(0)
        return StreamingResponse(buf, media_type="audio/wav")
    finally:
        if temp_input and os.path.exists(temp_input):
            os.remove(temp_input)

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
