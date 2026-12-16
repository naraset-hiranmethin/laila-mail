import os, imaplib, email
from email.header import decode_header
from flask import Flask, request
import requests
from google import genai

app = Flask(__name__)
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
LINE_TOKEN = os.environ["LINE_TOKEN"]
ICLOUD_EMAIL = os.environ["ICLOUD_EMAIL"]
ICLOUD_PASS = os.environ["ICLOUD_PASS"]

def reply_line(reply_token, text):
    requests.post(
        "https://api.line.me/v2/bot/message/reply",
        headers={"Authorization": f"Bearer {LINE_TOKEN}", "Content-Type": "application/json"},
        json={"replyToken": reply_token, "messages": [{"type": "text", "text": text[:4900]}]}
    )

def manage_icloud(action, keyword=""):
    mail = imaplib.IMAP4_SSL("imap.mail.me.com", 993)
    mail.login(ICLOUD_EMAIL, ICLOUD_PASS)
    mail.select("INBOX")
    _, data = mail.search(None, "ALL")
    ids = data[0].split()[-10:]
    results = []
    for num in reversed(ids):
        _, msg_data = mail.fetch(num, "(RFC822.HEADER)")
        msg = email.message_from_bytes(msg_data[0][1])
        subj = "".join(t.decode(c or "utf-8", errors="ignore") if isinstance(t, bytes) else t for t, c in decode_header(msg["Subject"] or ""))
        sender = msg.get("From", "")
        if action == "delete" and keyword and (keyword.lower() in subj.lower() or keyword.lower() in sender.lower()):
            mail.store(num, "+FLAGS", "\\Deleted")
            results.append(f"ลบ: {subj}")
        elif action == "list":
            results.append(f"- {subj} ({sender})")
    if action == "delete":
        mail.expunge()
    mail.logout()
    return "\n".join(results) if results else "บ่พ้อเมลที่ตรงกัน"

@app.route("/callback", methods=["POST"])
def callback():
    body = request.get_json()
    for event in body.get("events", []):
        if event.get("type") == "message" and event["message"].get("type") == "text":
            text = event["message"]["text"]
            if "ลบ" in text:
                kw = text.replace("ลบเมล", "").replace("ลบ", "").strip()
                res = manage_icloud("delete", kw)
            elif "เช็กเมล" in text or "ดูเมล" in text:
                res = manage_icloud("list")
            else:
                res = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=f"ตอบสั้นๆ ภาษาอีสาน ในฐานะไลล่าน้องสาวพี่เอ็กซ์: {text}"
                ).text
            reply_line(event["replyToken"], res)
    return "OK"
