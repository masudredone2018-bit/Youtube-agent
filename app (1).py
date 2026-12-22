"""YouTube Video Agent: ট্রেন্ড -> স্ক্রিপ্ট -> ভিডিও -> আপনার অনুমতি -> আপলোড (সব ফ্রি টুল)
ট্রেন্ড: Google Trends RSS | স্ক্রিপ্ট: Gemini ফ্রি API | ভয়েস: edge-tts | ভিডিও: ffmpeg
ছবি (ঐচ্ছিক): Pexels ফ্রি API | আপলোড: YouTube Data API (OAuth)
"""
import glob
import json
import os
import re
import subprocess
import time
import urllib.parse
import urllib.request
import wave
import xml.etree.ElementTree as ET
from pathlib import Path

import streamlit as st
from google import genai
from google.genai import types
from PIL import Image, ImageDraw, ImageFont

W, H = 1280, 720
FONT_CANDIDATES = [
    os.getenv("FONT_PATH", ""),
    "NotoSansBengali-Regular.ttf",
    "C:/Windows/Fonts/Nirmala.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansBengali-Regular.ttf",
    "/System/Library/Fonts/Supplemental/Bangla Sangam MN.ttc",
]
UA = {"User-Agent": "Mozilla/5.0"}
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
ss = st.session_state


def web_login_flow():
    """ক্লাউড মোড: GOOGLE_CLIENT_JSON (Web client) ও APP_URL সেট থাকলে চালু।"""
    from google_auth_oauthlib.flow import Flow
    cfg = os.getenv("GOOGLE_CLIENT_JSON")
    url = os.getenv("APP_URL")
    if not (cfg and url):
        return None
    return Flow.from_client_config(json.loads(cfg), SCOPES, redirect_uri=url, autogenerate_code_verifier=False)

st.set_page_config(page_title="YouTube Video Agent", page_icon="🎬")
st.title("🎬 আমার YouTube ভিডিও এজেন্ট")

with st.sidebar:
    api_key = st.text_input("Gemini API Key", os.getenv("GEMINI_API_KEY", ""), type="password")
    model = st.text_input("মডেল", os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"))
    geo = st.text_input("দেশ কোড (ট্রেন্ডের জন্য)", "BD")
    voice = st.selectbox("ভয়েস", ["bn-BD-NurNeural", "bn-BD-PradeepNeural", "en-US-AriaNeural"])
    length = st.selectbox("ভিডিওর দৈর্ঘ্য", ["১ মিনিট", "২ মিনিট", "৩ মিনিট"])
    st.caption("ছবির জন্য PEXELS_API_KEY সেট করলে ব্যাকগ্রাউন্ড ছবি আসবে, না করলে সাদামাটা ব্যাকগ্রাউন্ড।")
    flow = web_login_flow()
    if flow:
        if "code" in st.query_params and not ss.get("yt_creds"):
            try:
                flow.fetch_token(code=st.query_params["code"])
                ss.yt_creds = flow.credentials
            except Exception as e:
                st.error(f"লগইন ব্যর্থ: {e}")
            st.query_params.clear()
        if ss.get("yt_creds"):
            st.success("✅ YouTube লগইন হয়েছে")
        else:
            auth_url, _ = flow.authorization_url(access_type="offline", prompt="consent")
            st.link_button("🔑 YouTube-এ লগইন করুন", auth_url)


# ---------------- ১. ট্রেন্ড ----------------
def get_trends(geo_code):
    url = f"https://trends.google.com/trending/rss?geo={geo_code}"
    root = ET.fromstring(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20).read())
    out = []
    for item in root.iter("item"):
        title = item.findtext("title") or ""
        news = [e.text for e in item.iter() if e.tag.endswith("news_item_title") and e.text]
        out.append({"topic": title, "news": news[:3]})
    return out


# ---------------- ২. স্ক্রিপ্ট ----------------
LENS = {
    "১ মিনিট": "প্রায় ১ মিনিটের ভিডিও (মোট ১৪০-১৭০ শব্দের বর্ণনা), ৫-৬টি দৃশ্য, প্রতিটি দৃশ্যে ২-৩টি পূর্ণ বাক্য",
    "২ মিনিট": "প্রায় ২ মিনিটের ভিডিও (মোট ২৮০-৩২০ শব্দের বর্ণনা), ৭-৮টি দৃশ্য, প্রতিটি দৃশ্যে ৩-৪টি পূর্ণ বাক্য",
    "৩ মিনিট": "প্রায় ৩ মিনিটের ভিডিও (মোট ৪২০-৪৭০ শব্দের বর্ণনা), ৯-১০টি দৃশ্য, প্রতিটি দৃশ্যে ৩-৪টি পূর্ণ বাক্য",
}


def make_script(topic, news):
    LEN_TEXT = LENS[length]
    prompt = f"""তুমি একজন YouTube ভিডিও স্ক্রিপ্ট লেখক। বিষয়: "{topic}"
সংশ্লিষ্ট সংবাদ শিরোনাম: {news}
নিয়ম: শুধু উপরের তথ্য ও নিশ্চিত সাধারণ জ্ঞান ব্যবহার করো, কিছু বানিয়ে বলবে না, নিশ্চিত না হলে "জানা যায়নি" বলো।
বাংলায় {LEN_TEXT}। শুধু JSON দাও:
{{"title":"...","description":"...","tags":["..."],"scenes":[{{"narration":"বাংলা বর্ণনা","on_screen_text":"ছোট শিরোনাম","image_query":"english search words"}}]}}"""
    client = genai.Client(api_key=api_key)
    r = client.models.generate_content(
        model=model, contents=prompt,
        config=types.GenerateContentConfig(response_mime_type="application/json"),
    )
    return json.loads(re.sub(r"^```(?:json)?|```$", "", r.text.strip(), flags=re.M).strip())


# ---------------- ৩. ভিডিও ----------------
def load_font(size):
    cands = [os.getenv("FONT_PATH", "")]
    cands += glob.glob("/usr/share/fonts/**/NotoSansBengali*.ttf", recursive=True)
    cands += glob.glob("/usr/share/fonts/**/NotoSerifBengali*.ttf", recursive=True)
    cands += FONT_CANDIDATES
    for fp in cands:
        if fp and Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    st.warning("বাংলা ফন্ট পাওয়া যায়নি।")
    return ImageFont.load_default()


def _pick(keyword, extra=None):
    try:
        client = genai.Client(api_key=api_key)
        names = [m.name.replace("models/", "") for m in client.models.list()]
        c = [n for n in names if keyword in n and (extra is None or extra in n)]
        pref = [n for n in c if "flash" in n] or c
        return sorted(pref)[-1] if pref else None
    except Exception:
        return None


def bg_image(query, out):
    """আগে Gemini ইমেজ মডেল, না পারলে Picsum-এর সাধারণ ছবি।"""
    if not st.session_state.get("img_bad"):
        try:
            client = genai.Client(api_key=api_key)
            r = client.models.generate_content(
                model=_pick("flash-image"),
                contents="A cinematic, realistic 16:9 background photo for a news video about: "
                         + (query or "city") + ". No text, no logos, no close-up faces.",
                config=types.GenerateContentConfig(response_modalities=["IMAGE", "TEXT"]))
            for part in r.candidates[0].content.parts:
                if getattr(part, "inline_data", None) and part.inline_data.data:
                    Path(out).write_bytes(part.inline_data.data)
                    return out
            raise ValueError("no image")
        except Exception:
            st.session_state.img_bad = True
    try:
        seed = urllib.parse.quote(query or "bg")
        req = urllib.request.Request(f"https://picsum.photos/seed/{seed}/1280/720", headers=UA)
        Path(out).write_bytes(urllib.request.urlopen(req, timeout=30).read())
        return out
    except Exception:
        return None


def make_slide(text, bg, out):
    if bg:
        img = Image.open(bg).convert("RGB")
        sc = max(W / img.width, H / img.height)
        img = img.resize((int(img.width * sc), int(img.height * sc)))
        img = img.crop(((img.width - W) // 2, (img.height - H) // 2, (img.width + W) // 2, (img.height + H) // 2))
    else:
        pal = [((15, 32, 80), (120, 40, 140)), ((10, 70, 90), (20, 150, 120)),
               ((90, 20, 40), (220, 110, 50)), ((20, 20, 60), (60, 120, 200))]
        c1, c2 = pal[len(text) % 4]
        img = Image.new("RGB", (W, H))
        dg = ImageDraw.Draw(img)
        for y in range(H):
            t = y / H
            dg.line([(0, y), (W, y)], fill=tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3)))
    d = ImageDraw.Draw(img, "RGBA")
    if bg:
        d.rectangle([0, 0, W, H], fill=(0, 0, 0, 110))
    font = load_font(84)
    lines, cur = [], ""
    for word in text.split():
        t = (cur + " " + word).strip()
        if d.textlength(t, font=font) > W - 160:
            lines.append(cur)
            cur = word
        else:
            cur = t
    lines.append(cur)
    lines = lines[:4]
    y = (H - len(lines) * 115) // 2
    for ln in lines:
        x = (W - d.textlength(ln, font=font)) / 2
        d.text((x, y), ln, font=font, fill="white", stroke_width=3, stroke_fill="black")
        y += 115
    img.save(out)


def tts(text, path):
    """Gemini ভয়েস (এরর হলে অপেক্ষা করে পুনরায় চেষ্টা), শেষে gTTS।"""
    err = None
    for _ in range(5):
        try:
            client = genai.Client(api_key=api_key)
            r = client.models.generate_content(
                model=_pick("tts", "flash") or _pick("tts"),
                contents=text,
                config=types.GenerateContentConfig(
                    response_modalities=["AUDIO"],
                    speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Kore")))))
            pcm = r.candidates[0].content.parts[0].inline_data.data
            with wave.open(path, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(24000)
                w.writeframes(pcm)
            return
        except Exception as e:
            err = e
            if any(k in str(e) for k in ("429", "RESOURCE_EXHAUSTED", "503")):
                time.sleep(25)
            else:
                break
    st.toast("Gemini ভয়েস ব্যর্থ: " + str(err)[:90])
    from gtts import gTTS
    gTTS(text, lang="en" if voice.startswith("en") else "bn").save(path)


def build_video(script, folder):
    folder.mkdir(parents=True, exist_ok=True)
    scenes = script["scenes"]
    audio = folder / "full.wav"
    tts(" ".join(sc["narration"] for sc in scenes), str(audio))  # একটাই ভয়েস অনুরোধ
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(audio)],
        capture_output=True, text=True).stdout.strip()
    dur = float(out)
    total = sum(len(sc["narration"]) for sc in scenes) or 1
    clips = []
    for i, sc in enumerate(scenes):
        d = max(1.0, dur * len(sc["narration"]) / total)
        bg = bg_image(sc.get("image_query", ""), str(folder / f"bg{i}.jpg"))
        png, clip = folder / f"s{i}.png", folder / f"c{i}.mp4"
        make_slide(sc["on_screen_text"], bg, png)
        subprocess.run(
            ["ffmpeg", "-y", "-loop", "1", "-t", f"{d:.2f}", "-i", str(png), "-c:v", "libx264",
             "-tune", "stillimage", "-r", "25", "-pix_fmt", "yuv420p", str(clip)],
            check=True, capture_output=True)
        clips.append(clip)
    lst = folder / "list.txt"
    lst.write_text("".join(f"file '{c.resolve().as_posix()}'\n" for c in clips), encoding="utf-8")
    vid = folder / "video_only.mp4"
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(vid)],
                   check=True, capture_output=True)
    final = folder / "final.mp4"
    subprocess.run(["ffmpeg", "-y", "-i", str(vid), "-i", str(audio), "-c:v", "copy", "-c:a", "aac",
                    "-b:a", "192k", "-shortest", str(final)], check=True, capture_output=True)
    return final


# ---------------- ৪. আপলোড (শুধু অনুমতির পর) ----------------
def upload(path, script, privacy):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    if ss.get("yt_creds"):  # ক্লাউড/ফোন মোড: সাইডবারের লগইন থেকে পাওয়া
        creds = ss.yt_creds
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
    else:  # কম্পিউটার মোড
        creds = Credentials.from_authorized_user_file("token.json", SCOPES) if Path("token.json").exists() else None
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                creds = InstalledAppFlow.from_client_secrets_file("client_secret.json", SCOPES).run_local_server(port=0)
            Path("token.json").write_text(creds.to_json())
    yt = build("youtube", "v3", credentials=creds)
    body = {
        "snippet": {"title": script["title"][:100], "description": script["description"],
                    "tags": script.get("tags", []), "categoryId": "22"},
        "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False},
    }
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(str(path), chunksize=-1, resumable=True))
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    return resp["id"]


# ---------------- UI ----------------
st.header("১. ট্রেন্ড")
if st.button("🔥 আজকের ট্রেন্ড আনুন"):
    try:
        ss.trends = get_trends(geo)
    except Exception as e:
        st.error(f"ট্রেন্ড আনা যায়নি: {e}")

if ss.get("trends"):
    idx = st.radio("টপিক বাছুন", range(len(ss.trends)), format_func=lambda i: ss.trends[i]["topic"])
    if st.button("✍️ স্ক্রিপ্ট লিখুন"):
        if not api_key:
            st.warning("Gemini API Key দিন।")
        else:
            with st.spinner("লিখছি..."):
                t = ss.trends[idx]
                ss.script = make_script(t["topic"], t["news"])
                ss.pop("video", None)

if ss.get("script"):
    st.header("২. স্ক্রিপ্ট (এডিট করতে পারেন)")
    edited = st.text_area("JSON", json.dumps(ss.script, ensure_ascii=False, indent=2), height=350)
    try:
        ss.script = json.loads(edited)
    except Exception:
        st.error("JSON ভুল আছে")
    if st.button("🎞️ ভিডিও বানান"):
        with st.spinner("ভিডিও বানাচ্ছি (১-২ মিনিট)..."):
            try:
                ss.video = str(build_video(ss.script, Path("output") / time.strftime("%Y%m%d-%H%M%S")))
            except Exception as e:
                st.error(f"ভিডিও তৈরি ব্যর্থ (ffmpeg ইনস্টল আছে তো?): {e}")

if ss.get("video"):
    st.header("৩. প্রিভিউ ও অনুমতি")
    st.video(ss.video)
    st.write("**শিরোনাম:**", ss.script["title"])
    st.write("**বিবরণ:**", ss.script["description"])
    privacy = st.selectbox("প্রাইভেসি", ["private", "unlisted", "public"])
    ok = st.checkbox("আমি ভিডিওটি দেখেছি, তথ্য যাচাই করেছি এবং আপলোডের অনুমতি দিচ্ছি")
    if st.button("✅ অনুমতি দিলাম, আপলোড করুন", disabled=not ok):
        with st.spinner("আপলোড হচ্ছে..."):
            try:
                vid = upload(ss.video, ss.script, privacy)
                st.success(f"আপলোড সম্পন্ন: https://youtu.be/{vid}")
            except Exception as e:
                st.error(f"আপলোড ব্যর্থ: {e}")
