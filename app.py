"""YouTube Video Agent: ট্রেন্ড -> স্ক্রিপ্ট -> ভিডিও -> আপনার অনুমতি -> আপলোড (সব ফ্রি টুল)
ট্রেন্ড: Google Trends RSS | স্ক্রিপ্ট: Gemini ফ্রি API | ভয়েস: edge-tts | ভিডিও: ffmpeg
ছবি (ঐচ্ছিক): Pexels ফ্রি API | আপলোড: YouTube Data API (OAuth)
"""
import asyncio
import json
import os
import re
import subprocess
import time
import urllib.parse
import urllib.request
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
    model = st.text_input("মডেল", os.getenv("GEMINI_MODEL", "gemini-2.5-flash"))
    geo = st.text_input("দেশ কোড (ট্রেন্ডের জন্য)", "BD")
    voice = st.selectbox("ভয়েস", ["bn-BD-NurNeural", "bn-BD-PradeepNeural", "en-US-AriaNeural"])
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
def make_script(topic, news):
    prompt = f"""তুমি একজন YouTube ভিডিও স্ক্রিপ্ট লেখক। বিষয়: "{topic}"
সংশ্লিষ্ট সংবাদ শিরোনাম: {news}
নিয়ম: শুধু উপরের তথ্য ও নিশ্চিত সাধারণ জ্ঞান ব্যবহার করো, কিছু বানিয়ে বলবে না, নিশ্চিত না হলে "জানা যায়নি" বলো।
বাংলায় ৪০-৬০ সেকেন্ডের ভিডিও, ৪-৬টি দৃশ্য। শুধু JSON দাও:
{{"title":"...","description":"...","tags":["..."],"scenes":[{{"narration":"বাংলা বর্ণনা","on_screen_text":"ছোট শিরোনাম","image_query":"english search words"}}]}}"""
    client = genai.Client(api_key=api_key)
    r = client.models.generate_content(
        model=model, contents=prompt,
        config=types.GenerateContentConfig(response_mime_type="application/json"),
    )
    return json.loads(re.sub(r"^```(?:json)?|```$", "", r.text.strip(), flags=re.M).strip())


# ---------------- ৩. ভিডিও ----------------
def load_font(size):
    for p in FONT_CANDIDATES:
        if p and Path(p).exists():
            return ImageFont.truetype(p, size)
    st.warning("বাংলা ফন্ট পাওয়া যায়নি। NotoSansBengali-Regular.ttf ডাউনলোড করে app.py-র পাশে রাখুন।")
    return ImageFont.load_default()


def pexels_image(query, out):
    key = os.getenv("PEXELS_API_KEY")
    if not key:
        return None
    try:
        u = "https://api.pexels.com/v1/search?" + urllib.parse.urlencode({"query": query, "per_page": 1, "orientation": "landscape"})
        data = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={**UA, "Authorization": key}), timeout=20))
        photo = data["photos"][0]["src"]["large"]
        Path(out).write_bytes(urllib.request.urlopen(urllib.request.Request(photo, headers=UA), timeout=30).read())
        return out
    except Exception:
        return None


def make_slide(text, bg, out):
    if bg:
        img = Image.open(bg).convert("RGB")
        s = max(W / img.width, H / img.height)
        img = img.resize((int(img.width * s), int(img.height * s)))
        img = img.crop(((img.width - W) // 2, (img.height - H) // 2, (img.width + W) // 2, (img.height + H) // 2))
    else:
        img = Image.new("RGB", (W, H), (20, 30, 60))
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([0, H - 260, W, H], fill=(0, 0, 0, 170))
    font = load_font(54)
    lines, cur = [], ""
    for word in text.split():
        t = (cur + " " + word).strip()
        if d.textlength(t, font=font) > W - 120:
            lines.append(cur)
            cur = word
        else:
            cur = t
    lines.append(cur)
    y = H - 240
    for ln in lines[:3]:
        d.text((60, y), ln, font=font, fill="white")
        y += 75
    img.save(out)


def tts(text, path):
    import edge_tts
    asyncio.run(edge_tts.Communicate(text, voice).save(path))


def build_video(script, folder):
    folder.mkdir(parents=True, exist_ok=True)
    clips = []
    for i, sc in enumerate(script["scenes"]):
        bg = pexels_image(sc.get("image_query", ""), str(folder / f"bg{i}.jpg"))
        png, mp3, clip = folder / f"s{i}.png", folder / f"a{i}.mp3", folder / f"c{i}.mp4"
        make_slide(sc["on_screen_text"], bg, png)
        tts(sc["narration"], str(mp3))
        subprocess.run(
            ["ffmpeg", "-y", "-loop", "1", "-i", str(png), "-i", str(mp3), "-c:v", "libx264", "-tune", "stillimage",
             "-r", "25", "-c:a", "aac", "-b:a", "192k", "-pix_fmt", "yuv420p", "-shortest", str(clip)],
            check=True, capture_output=True)
        clips.append(clip)
    lst = folder / "list.txt"
    lst.write_text("".join(f"file '{c.resolve().as_posix()}'\n" for c in clips), encoding="utf-8")
    final = folder / "final.mp4"
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(final)],
                   check=True, capture_output=True)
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
