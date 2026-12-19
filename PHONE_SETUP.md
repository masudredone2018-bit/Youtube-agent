# ফোন থেকে চালানো (ফ্রি ক্লাউড, কম্পিউটার ছাড়া)

ফোনের ব্রাউজারে (Chrome) "Desktop site" চালু করলে GitHub ও Google Cloud সহজে চলে।

## ক) অ্যাপ অনলাইনে তোলা
1. github.com-এ ফ্রি অ্যাকাউন্ট খুলুন -> New repository (নাম: youtube-agent, Public)।
2. "Add file -> Upload files" দিয়ে এই ৪টি ফাইল আপলোড করুন: app.py, requirements.txt, packages.txt, README.md। Commit করুন।
3. share.streamlit.io-তে GitHub দিয়ে লগইন -> "Create app" -> আপনার repo বাছুন -> Main file: app.py -> Deploy।
4. অ্যাপের লিংক পাবেন (যেমন https://xxxx.streamlit.app)। এটাই আপনার APP_URL।

## খ) Secrets বসানো
Streamlit-এ অ্যাপের Settings -> Secrets-এ এভাবে লিখুন:

```
GEMINI_API_KEY = "আপনার gemini key"
APP_URL = "https://xxxx.streamlit.app"
PEXELS_API_KEY = "ঐচ্ছিক"
GOOGLE_CLIENT_JSON = '''{ ...নিচের ধাপ গ-তে পাওয়া JSON এখানে... }'''
```

## গ) YouTube আপলোড অনুমতি (একবারই)
1. console.cloud.google.com -> নতুন প্রজেক্ট -> "YouTube Data API v3" Enable।
2. OAuth consent screen -> External -> নিজের Gmail "Test users"-এ যোগ।
3. Credentials -> Create OAuth client ID -> **Web application**।
4. "Authorized redirect URIs"-এ আপনার APP_URL হুবহু বসান (শেষে / ছাড়া বা সহ, Secrets-এর সাথে মিল রাখুন)।
5. তৈরি হলে JSON ডাউনলোড করে পুরো লেখা GOOGLE_CLIENT_JSON-এ পেস্ট করুন।

## ঘ) ব্যবহার
অ্যাপ খুলে সাইডবারে "YouTube-এ লগইন করুন" চাপুন (আগে ভিডিও বানাবেন না, লগইনে পেজ রিলোড হয়)। তারপর ট্রেন্ড -> স্ক্রিপ্ট -> ভিডিও -> অনুমতি -> আপলোড।

## সীমাবদ্ধতা
- ফ্রি হোস্টিং কিছুক্ষণ ব্যবহার না হলে ঘুমিয়ে যায়, আবার খুললে চালু হবে।
- আগের মতোই: নতুন API প্রজেক্টের আপলোড private থাকবে, Studio থেকে public করুন।
