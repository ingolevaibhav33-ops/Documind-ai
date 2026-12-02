"""DocuMind's browser UI. API URLs are configurable for local and container runs."""

import os
import hashlib
import uuid

import requests
import streamlit as st


API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")
REQUEST_TIMEOUT = (5, 180)
LOGIN_REQUIRED = os.getenv("REQUIRE_LOGIN", "false").lower() in {"1", "true", "yes"}

st.set_page_config(page_title="DocuMind AI", page_icon=":material/menu_book:", layout="wide")

if LOGIN_REQUIRED:
    if not st.user.is_logged_in:
        st.title("Sign in to DocuMind")
        if st.button("Continue with your sign-in provider", type="primary"):
            st.login()
        st.stop()
    subject = st.user.get("sub")
    if not subject:
        st.error("Your identity provider did not return a stable user ID.", title="Sign-in unavailable")
        st.stop()
    owner_id = f"user-{hashlib.sha256(str(subject).encode('utf-8')).hexdigest()}"
    st.session_state.workspace_id = owner_id
else:
    if "workspace_id" not in st.session_state:
        st.session_state.workspace_id = st.query_params.get("workspace", "")
        if not st.session_state.workspace_id:
            st.session_state.workspace_id = f"workspace-{uuid.uuid4().hex}"
            st.query_params["workspace"] = st.session_state.workspace_id
    owner_id = st.session_state.workspace_id

if "messages" not in st.session_state:
    st.session_state.messages = []

headers = {"X-User-ID": owner_id}


def api_error(error: Exception) -> str:
    if isinstance(error, requests.exceptions.ConnectionError):
        return f"Can't reach the DocuMind API at `{API_URL}`. Start the app with `powershell -NoProfile -ExecutionPolicy Bypass -File .\\start.ps1` or check API_URL."
    if isinstance(error, requests.exceptions.Timeout):
        return "The request took too long. Large documents can take a few minutes to index."
    if isinstance(error, requests.exceptions.HTTPError):
        detail = error.response.text[:500] if error.response is not None else str(error)
        return f"The API returned an error: {detail}"
    return str(error)


def request(method: str, path: str, **kwargs):
    kwargs.setdefault("timeout", REQUEST_TIMEOUT)
    response = requests.request(method, f"{API_URL}{path}", headers=headers, **kwargs)
    response.raise_for_status()
    return response.json()


with st.sidebar:
    st.title("DocuMind AI")
    st.caption("Source-grounded answers from your documents")
    st.divider()
    st.caption("Signed in" if LOGIN_REQUIRED else "Workspace")
    if LOGIN_REQUIRED:
        st.write(st.user.get("email", st.user.get("name", "Account")))
        if st.button("Sign out", icon=":material/logout:", width="stretch"):
            st.logout()
    else:
        st.code(st.session_state.workspace_id, language=None)
        st.caption("The workspace ID is saved in this page's URL.")
    if st.button("New chat", icon=":material/add_comment:", width="stretch"):
        st.session_state.messages = []
        st.rerun()
    if not LOGIN_REQUIRED and st.button("Start a new workspace", icon=":material/folder_copy:", width="stretch"):
        st.session_state.workspace_id = f"workspace-{uuid.uuid4().hex}"
        st.query_params["workspace"] = st.session_state.workspace_id
        st.session_state.messages = []
        st.rerun()

st.title("Your documents, understood")
st.caption("Upload a PDF, DOCX or TXT file, then ask questions with page-level sources.")

upload_col, library_col = st.columns([1, 1.1], gap="large")
with upload_col:
    with st.container(border=True):
        st.subheader("Add a document")
        uploaded = st.file_uploader("Choose a file", type=["pdf", "docx", "txt"], max_upload_size=10)
        if uploaded and st.button("Index document", type="primary", icon=":material/upload_file:"):
            try:
                with st.spinner("Extracting text and building the search index..."):
                    result = request(
                        "POST", "/documents/upload",
                        files={"file": (uploaded.name, uploaded.getvalue(), uploaded.type)},
                        timeout=300,
                    )
                st.success(f"Indexed **{result['filename']}** - {result['chunks_created']} searchable passages")
            except (requests.RequestException, ValueError) as exc:
                st.error(api_error(exc), title="Upload failed")

with library_col:
    with st.container(border=True):
        st.subheader("Your library")
        try:
            documents = request("GET", "/documents/")
            if not documents:
                st.caption("Your library is empty. Add a document to get started.")
            for doc in documents:
                row, action = st.columns([5, 1], vertical_alignment="center")
                row.markdown(f"**{doc['filename']}**  \n{doc['chunks']} passages - {doc['file_type'].lstrip('.').upper()}")
                if action.button("Delete", key=f"delete-{doc['id']}", icon=":material/delete:", help=f"Delete {doc['filename']}"):
                    try:
                        request("DELETE", f"/documents/{doc['id']}")
                        st.rerun()
                    except (requests.RequestException, ValueError) as exc:
                        st.error(api_error(exc))
        except (requests.RequestException, ValueError) as exc:
            st.error(api_error(exc), title="Library unavailable")

st.divider()
st.subheader("Ask your documents")
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message.get("citations"):
            with st.expander(f"Sources · {len(message['citations'])}"):
                for source in message["citations"]:
                    location = f" - page {source['page']}" if source.get("page") else ""
                    st.markdown(f"**{source['document']}**{location} - passage `{source['chunk_id']}`")
                    st.caption(source["content"])

question = st.chat_input("Ask a question across your indexed documents")
if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        try:
            with st.spinner("Searching your documents..."):
                answer = request("POST", "/chat/", json={"question": question})
            st.markdown(answer["answer"])
            if answer.get("citations"):
                with st.expander(f"Sources · {len(answer['citations'])}"):
                    for source in answer["citations"]:
                        location = f" - page {source['page']}" if source.get("page") else ""
                        st.markdown(f"**{source['document']}**{location} - passage `{source['chunk_id']}`")
                        st.caption(source["content"])
            st.session_state.messages.append({"role": "assistant", "content": answer["answer"], "citations": answer.get("citations", [])})
        except (requests.RequestException, ValueError, KeyError) as exc:
            message = api_error(exc)
            st.error(message)
            st.session_state.messages.append({"role": "assistant", "content": message})
