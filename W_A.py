# streamlit_app.py
import streamlit as st
import pandas as pd
import datetime, time, re, subprocess
import pywhatkit as kit
import threading

MESSAGE = """Assalamu Alaikum"""

st.title("WhatsApp Sender")

# Initialize session state at the very top
if "sending" not in st.session_state:
    st.session_state.sending = False
if "current_index" not in st.session_state:
    st.session_state.current_index = 0

def get_wifi_signal_strength():
    try:
        result = subprocess.run(
            ["netsh", "wlan", "show", "interfaces"], capture_output=True, text=True, timeout=5
        )
        m = re.search(r"Signal\s*:\s*(\d+)%", result.stdout)
        return int(m.group(1)) if m else None
    except Exception:
        return None

def clean_contacts(df, col="Contacts", default_cc="+92"):
    df.columns.values[0] = 'Contacts'
    s = df[col].astype(str).str.replace(r"\D", "", regex=True)

    df["IsNative"] = s.apply(lambda x: x.startswith("92") or x.startswith("+92") or x.startswith("03"))

    native_contacts = s[df["IsNative"]].apply(
        lambda x: default_cc + x[-10:] if not x.startswith("+") else "+" + x.lstrip("+")
    )

    others = s[~df["IsNative"]].apply(
        lambda x: '+'+ x if (not x.startswith("+")) and (len(x) > 8) else None
    )

    cleaned = pd.concat([native_contacts, others]).dropna().tolist()
    
    return list(set(cleaned))

def send_with_timeout(contact, message, use_instant, wait_time, tab_close, close_time, lead_minutes, timeout_seconds=60):
    result = {"status": "timeout", "error": None}
    
    def send_task():
        try:
            if use_instant.startswith("Instant"):
                kit.sendwhatmsg_instantly(contact, message, wait_time=wait_time, tab_close=tab_close, close_time=close_time)
            else:
                send_at = datetime.datetime.now() + datetime.timedelta(minutes=lead_minutes) + datetime.timedelta(seconds=10)
                kit.sendwhatmsg(contact, message, send_at.hour, send_at.minute, wait_time, tab_close, close_time)
            result["status"] = "success"
        except Exception as e:
            result["status"] = "error"
            result["error"] = str(e)
    
    thread = threading.Thread(target=send_task, daemon=True)
    thread.start()
    thread.join(timeout=timeout_seconds)
    
    return result

uploaded = st.file_uploader("Upload Excel with a 'Contacts' column", type=["xlsx", "xls"])
message = st.text_area("Message", value=MESSAGE, height=220)
lead_minutes = st.slider("Lead time (minutes)", 1, 5, 2)
wait_time = st.slider("Wait before Enter (sec)", 15, 40, 15)
tab_close = st.checkbox("Close tab after send", True)
close_time = st.slider("Tab close delay (sec)", 10, 25, 10)
use_instant = st.radio("Send mode", ["Instant (recommended)", "Scheduled"], index=0)

clicked = st.button("Send WhatsApp messages", disabled=st.session_state.sending)

if clicked and not st.session_state.sending and uploaded:
    st.session_state.sending = True
    st.session_state.current_index = 0

if uploaded and st.session_state.sending:
    with st.spinner("Reading Excel..."):
        df = pd.read_excel(uploaded).astype(str)
    contacts =  clean_contacts(df)   
    wifi = get_wifi_signal_strength()
    sent_contacts_list =[]
    if wifi is not None and wifi < 60:
        wait_time = max(wait_time, 25)

    st.info(f"Wi‑Fi signal: {wifi if wifi is not None else 'Unknown'}%")
    progress = st.progress(0)
    log = st.empty()

    total = len(contacts)
    
    # Resume from where we left off
    for i in range(st.session_state.current_index, len(contacts)):
        contact = contacts[i]
        st.session_state.current_index = i
        
        log.write(f"Sending to {i+1}/{total}: {contact}")
        
        # Send with timeout protection
        result = send_with_timeout(contact, message, use_instant, wait_time, tab_close, close_time, lead_minutes, timeout_seconds=60)
        
        status = None
        if result["status"] == "timeout":
            log.write(f"⏭️ Skipping {contact} (timeout/not found)")
            status = '⏭️ Skipped'
        elif result["status"] == "success":
            log.write(f"✅ Sent/scheduled: {contact}")
            status = '✅ Sent'
        else:
            log.write(f"❌ Failed: {contact} → {result['error']}")
            status = '❌ Failed'

        # Update progress
        sent_contacts_list.append({'Contacts': contact, 'Status': status})

        progress.progress((i + 1) / total)
        
        # Spacing between contacts
        time.sleep(6)
    sent_cont_df = pd.DataFrame(sent_contacts_list)
    st.dataframe(sent_cont_df)

    # Reset when completely done
    st.session_state.sending = False
    st.session_state.current_index = 0
    st.success("Done sending to all contacts!")
