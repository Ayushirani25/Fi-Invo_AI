import requests
import streamlit as st

API = "http://127.0.0.1:8000"
st.title("FinPilot AI")

if "token" not in st.session_state:
    st.session_state.token = None
    st.session_state.name = None


def call(method, path, **kwargs):
    headers = {}
    if st.session_state.token:
        headers["Authorization"] = "Bearer " + st.session_state.token
    try:
        response = requests.request(method, API + path, timeout=60, headers=headers, **kwargs)
    except requests.ConnectionError:
        st.error("API is not running. Start uvicorn first.")
        st.stop()
    if response.status_code == 401:
        st.error("Session expired — sign in again.")
        st.session_state.token = None
        st.stop()
    if not response.ok:
        detail = response.json().get("detail", response.text) if response.text else response.text
        st.error(detail if isinstance(detail, str) else str(detail))
        return None
    return response.json()


# ---- Sign in ----
if not st.session_state.token:
    st.subheader("Sign in")
    with st.form("login"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Sign in")
    if submitted:
        body = call("post", "/auth/login", json={"username": username, "password": password})
        if body:
            st.session_state.token = body["token"]
            st.session_state.name = body["name"]
            st.rerun()
    st.info("No account yet? Run create_user.py or sign up in the web app at http://127.0.0.1:8000/login.")
    st.stop()

st.caption(f"Signed in as **{st.session_state.name}**")
if st.button("Sign out"):
    call("post", "/auth/logout")
    st.session_state.token = None
    st.rerun()

# ---- Process invoice ----
uploaded = st.file_uploader("Invoice PDF", type="pdf")
if uploaded and st.button("Process invoice"):
    result = call("post", "/workflow/process", files={"file": (uploaded.name, uploaded.getvalue(), "application/pdf")})
    if result:
        st.success(f"Invoice {result['invoice_id']}: {result['status']}")
        st.table(result["checks"])

invoices = call("get", "/invoices/") or []
if invoices:
    st.subheader("Invoices")
    st.dataframe(invoices)
    selected = st.selectbox("Invoice ID", [i["id"] for i in invoices])
    st.table(call("get", f"/workflow/{selected}/checks"))
    if st.button("Explain exceptions"):
        st.write(call("get", f"/workflow/{selected}/explain"))
    # Reviews are recorded under the signed-in user, matching the API's token check.
    action = st.selectbox("Action", ["approved", "rejected", "correction_requested"])
    note = st.text_input("Note")
    if st.button("Submit review"):
        body = {"action": action, "reviewer": st.session_state.name, "note": note}
        if call("post", f"/workflow/{selected}/review", json=body):
            st.success("Saved. Refresh the page to see the new status.")
    st.subheader("Audit trail")
    st.dataframe(call("get", f"/workflow/{selected}/history"))
