import re

import streamlit as st
from groq import Groq
from youtube_transcript_api import YouTubeTranscriptApi

# ---------- Page setup ----------
st.set_page_config(page_title="YouTube Video Summarizer", page_icon="🎬")
st.title("🎬 YouTube Video Summarizer")

MODEL = "llama-3.3-70b-versatile"  # free Groq model; change it if Groq retires it
MAX_CHARS = 15000  # keep the transcript short enough for the free tier

# ---------- Sidebar: configuration ----------
with st.sidebar:
    st.header("Configuration")
    api_key = st.text_input("Enter your Groq API key", type="password")
    st.caption("Get a free key at console.groq.com")

# ---------- Remember things between clicks ----------
if "transcript" not in st.session_state:
    st.session_state.transcript = ""
if "summary" not in st.session_state:
    st.session_state.summary = ""
if "chat" not in st.session_state:
    st.session_state.chat = []


# ---------- Helper functions ----------
def get_video_id(url):
    """Pull the video ID out of a YouTube link."""
    match = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([A-Za-z0-9_-]{11})", url)
    return match.group(1) if match else None


def get_transcript(url):
    """Download the captions of a YouTube video as plain text."""
    video_id = get_video_id(url)
    if not video_id:
        raise ValueError("That doesn't look like a valid YouTube link.")
    fetched = YouTubeTranscriptApi().fetch(video_id, languages=["en", "hi", "ur"])
    return " ".join(snippet.text for snippet in fetched)


def ask_groq(messages):
    """Send messages to Groq and return the text answer."""
    client = Groq(api_key=api_key)
    response = client.chat.completions.create(model=MODEL, messages=messages)
    return response.choices[0].message.content


def summarize(transcript):
    """Ask Groq for Overview, Key Points and Conclusion."""
    prompt = (
        "Summarize this video transcript in simple English using exactly "
        "these sections:\n\n"
        "## Overview\n(2-3 sentences)\n\n"
        "## Key Points\n(5-7 bullet points)\n\n"
        "## Conclusion\n(2-3 sentences)\n\n"
        f"Transcript:\n{transcript[:MAX_CHARS]}"
    )
    return ask_groq([{"role": "user", "content": prompt}])


# ---------- Input: link or pasted transcript ----------
tab_link, tab_text = st.tabs(["YouTube link", "Paste transcript"])

with tab_link:
    url = st.text_input("YouTube link")
    if st.button("Summarize video"):
        if not api_key:
            st.error("Please enter your Groq API key in the sidebar.")
        elif not url:
            st.error("Please paste a YouTube link.")
        else:
            try:
                with st.spinner("Getting transcript and summarizing..."):
                    st.session_state.transcript = get_transcript(url)
                    st.session_state.summary = summarize(st.session_state.transcript)
                    st.session_state.chat = []
            except Exception as e:
                st.error(f"Something went wrong: {e}")
                st.info("Tip: if the video has no captions, use the 'Paste transcript' tab.")

with tab_text:
    pasted = st.text_area("Paste the transcript here", height=200)
    if st.button("Summarize transcript"):
        if not api_key:
            st.error("Please enter your Groq API key in the sidebar.")
        elif not pasted.strip():
            st.error("Please paste a transcript.")
        else:
            try:
                with st.spinner("Summarizing..."):
                    st.session_state.transcript = pasted
                    st.session_state.summary = summarize(pasted)
                    st.session_state.chat = []
            except Exception as e:
                st.error(f"Something went wrong: {e}")

# ---------- Show the summary ----------
if st.session_state.summary:
    st.divider()
    st.markdown(st.session_state.summary)

    # ---------- Follow-up questions ----------
    st.divider()
    st.subheader("Ask follow-up questions")

    for message in st.session_state.chat:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    question = st.chat_input("Ask something about the video...")
    if question:
        st.session_state.chat.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question)

        messages = [
            {
                "role": "system",
                "content": (
                    "Answer questions about this video using only the transcript "
                    "below. If the answer isn't there, say so.\n\n"
                    f"Transcript:\n{st.session_state.transcript[:MAX_CHARS]}"
                ),
            }
        ] + st.session_state.chat

        with st.chat_message("assistant"):
            try:
                with st.spinner("Thinking..."):
                    answer = ask_groq(messages)
                st.markdown(answer)
                st.session_state.chat.append({"role": "assistant", "content": answer})
            except Exception as e:
                st.error(f"Something went wrong: {e}")
