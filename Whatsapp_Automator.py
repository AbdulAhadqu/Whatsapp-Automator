# streamlit_app.py
import streamlit as st
import pandas as pd
import datetime, time, re, subprocess
import pywhatkit as kit

MESSAGE = """Assalamu Alaikum"""

st.title("WhatsApp Sender")

def get_wifi_signal_strength():
    try:
        result = subprocess.run(
            ["netsh", "wlan", "show", "interfaces"], capture_output=True, text=True, timeout=5
        )
        m = re.search(r"Signal\s*:\s*(\d+)%", result.stdout)
        return int(m.group(1)) if m else None
    except Exception:
        return None
# def data_cleaning():
#     df = data.copy()
#     col = "Contacts"  
#     df[col] = df[col].astype(str).str.replace(r"\D", "", regex=True)
#     df[col] = df[col].apply(lambda x: "+92" + x[-10:] if not x.startswith("+") else "+" + x.lstrip("+"))
#     global contacts
#     contacts = df[col].dropna().tolist()
# def clean_contacts(df, col="Contacts", default_cc="+92"):
#     s = df[col].astype(str).str.replace(r"\D", "", regex=True)
#     s = s.apply(lambda x: s['Others'] = True if x[0:3] != '+92'else False )
#     native_contacts = s['Contacts'][s['Others'] == True]
#     Others = s['Contacts'][s['Others'] == False]
#     native_contacts = native_contacts.apply(lambda x: default_cc + x[-10:] if not x.startswith("+") else "+" + x.lstrip("+"))
#     Others = Others.apply(lambda x: '+' + x if not x.startswith("+") else "+" + x.lstrip("+"))
#     return s.dropna().tolist()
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
    
    return list(set (cleaned))


uploaded = st.file_uploader("Upload Excel with a 'Contacts' column", type=["xlsx", "xls"])
message = st.text_area("Message", value=MESSAGE, height=220)
lead_minutes = st.slider("Lead time (minutes)", 1, 5, 2)
wait_time = st.slider("Wait before Enter (sec)", 15, 40, 15)
tab_close = st.checkbox("Close tab after send", True)
close_time = st.slider("Tab close delay (sec)", 10, 25, 10)
use_instant = st.radio("Send mode", ["Instant (recommended)", "Scheduled"], index=0)
clicked = st.button("Send WhatsApp messages")

if uploaded:
    with st.spinner("Reading Excel..."):
        df = pd.read_excel(uploaded).astype(str)
    contacts =  clean_contacts(df)   
    st.success(f"Loaded {len(contacts)} rows")
    st.dataframe(pd.DataFrame(contacts, columns=['Contacts']))

    if clicked :
        contacts = clean_contacts(df)
        wifi = get_wifi_signal_strength()
        
        if wifi is not None and wifi < 60:
            wait_time = max(wait_time, 25)
        st.info(f"Wi‑Fi signal: {wifi if wifi is not None else 'Unknown'}%")
        progress = st.progress(0)
        log = st.empty()
        
        for i, contact in enumerate(contacts, start=1):
            try:
                if use_instant.startswith("Instant"):
                    kit.sendwhatmsg_instantly(contact, message, wait_time=wait_time, tab_close=tab_close, close_time=close_time)
                else:
                    send_at = datetime.datetime.now() + datetime.timedelta(minutes=lead_minutes) + datetime.timedelta(seconds=10)
                    kit.sendwhatmsg(contact, message, send_at.hour, send_at.minute, wait_time, tab_close, close_time)
                log.write(f"✅ Sent/scheduled: {contact}")
                time.sleep(6)  
                print (contact)
            except Exception as e:
                log.write(f"❌ Failed: {contact} → {e}")
                time.sleep(4)
            progress.progress(i / max(len(contacts), 1))

        st.success("Done")
