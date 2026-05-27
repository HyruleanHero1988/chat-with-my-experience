import streamlit as st

from chat_experience.chat_service import ExperienceChatService

st.set_page_config(page_title="Chat With Raymond", page_icon="💼")
st.title("Chat With Raymond")
st.caption("Ask about my roles, projects, technologies, and career experience.")

if "service" not in st.session_state:
    st.session_state.service = ExperienceChatService()

if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

prompt = st.chat_input("Ask about roles, projects, technologies, and achievements...")
if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    answer = st.session_state.service.answer(prompt)
    st.session_state.messages.append({"role": "assistant", "content": answer})
    with st.chat_message("assistant"):
        st.markdown(answer)

