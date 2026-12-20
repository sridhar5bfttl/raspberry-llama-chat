import os
import sqlite3

import requests
import streamlit as st


DEFAULT_ENDPOINT = "http://host.docker.internal:8088/v1"
DEFAULT_MODEL = "models/smollm2-135m-q4_k_m.gguf"
DEFAULT_SKILLS = """You are a helpful, accurate assistant.\nUse the conversation history to answer follow-up questions.\nFor dates and political facts, do not guess; say when you are uncertain.\nAnswer the user's exact question directly and briefly."""
DB_PATH = os.getenv("SKILLS_DB", "/app/data/skills.db")


def db_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.execute("CREATE TABLE IF NOT EXISTS skills (id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, content TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    connection.commit()
    return connection


def list_skills():
    with db_connection() as connection:
        return connection.execute("SELECT id, name, content FROM skills ORDER BY name").fetchall()


def save_skill(name, content):
    with db_connection() as connection:
        connection.execute("INSERT INTO skills(name, content) VALUES (?, ?) ON CONFLICT(name) DO UPDATE SET content=excluded.content, updated_at=CURRENT_TIMESTAMP", (name.strip(), content.strip()))
        connection.commit()

st.set_page_config(page_title="Raspberry Llama Chat", page_icon="🫐")
st.title("Raspberry Llama Chat")
st.caption("A simple chat client for the llama.cpp model running on the Raspberry Pi.")

with st.sidebar:
    st.header("Connection")
    endpoint = st.text_input(
        "OpenAI-compatible endpoint",
        value=os.getenv("LLM_ENDPOINT", DEFAULT_ENDPOINT),
        help="Remote Ollama: http://192.168.0.106:11434/api\n\nLocal llama.cpp: http://host.docker.internal:8099/v1",
    ).rstrip("/")
    api_mode = st.selectbox("API format", ["OpenAI-compatible", "Ollama native"], index=0 if os.getenv("LLM_API_MODE", "openai").lower() == "openai" else 1, help="Remote Ollama uses Ollama native with /api. Local llama.cpp uses OpenAI-compatible with /v1.")
    model = st.text_input("Model", value=os.getenv("LLM_MODEL", DEFAULT_MODEL), help="Remote Ollama: qwen3-coder:30b\n\nLocal llama.cpp: models/smollm2-135m-q4_k_m.gguf")
    stored_skills = list_skills()
    selected_names = st.multiselect(
        "Use saved skills",
        [skill[1] for skill in stored_skills],
        help="Selected skills are combined and sent with your prompt.",
    )
    selected_content = [skill[2] for skill in stored_skills if skill[1] in selected_names]
    skills = st.text_area(
        "Custom skills / system instructions",
        value="\n\n".join(selected_content) or os.getenv("LLM_SKILLS", DEFAULT_SKILLS),
        height=150,
        help="This text is sent as the system message on every request. Selected saved skills are loaded above.",
    )
    with st.expander("Save a skill"):
        skill_name = st.text_input("Skill name", placeholder="Historical accuracy")
        skill_content = st.text_area("Skill instructions", placeholder="Use the requested year and preserve conversation context.")
        if st.button("Save skill"):
            if not skill_name.strip() or not skill_content.strip():
                st.warning("Enter both a skill name and instructions.")
            else:
                save_skill(skill_name, skill_content)
                st.success("Skill saved.")
                st.rerun()
    temperature = st.slider("Temperature", 0.0, 1.5, 0.2, 0.1)
    max_tokens = st.number_input("Maximum tokens", min_value=16, max_value=4096, value=256, step=16)
    if st.button("Clear chat"):
        st.session_state.messages = []
        st.rerun()

if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

prompt = st.chat_input("Ask the Raspberry Pi model something...")
if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": skills},
                    *st.session_state.messages,
                ],
                "temperature": temperature,
                "max_tokens": int(max_tokens),
                "stream": False,
            }
            try:
                if api_mode == "Ollama native":
                    ollama_payload = {"model": model, "messages": payload["messages"], "stream": False, "options": {"temperature": temperature, "num_predict": int(max_tokens)}}
                    response = requests.post(f"{endpoint}/chat", json=ollama_payload, timeout=120)
                else:
                    response = requests.post(f"{endpoint}/chat/completions", json=payload, timeout=120)
                response.raise_for_status()
                data = response.json()
                answer = data["message"]["content"] if api_mode == "Ollama native" else data["choices"][0]["message"]["content"]
            except requests.RequestException as error:
                answer = f"Connection error: {error}"
            except (KeyError, IndexError, TypeError, ValueError) as error:
                answer = f"Unexpected model response: {error}"

            st.markdown(answer)
            st.session_state.messages.append({"role": "assistant", "content": answer})
