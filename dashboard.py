import requests
import streamlit as st

API = "http://127.0.0.1:8000"
st.title("FinPilot AI")


def call(method, path, **kwargs):
    try:
        response = requests.request(method, API + path, timeout=60, **kwargs)
    except requests.ConnectionError:
        st.error("API is not running. Start uvicorn first.")
        st.stop()
    if not response.ok:
        st.error(response.json().get("detail", response.text))
        return None
    return response.json()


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
    reviewer = st.text_input("Reviewer name")
    action = st.selectbox("Action", ["approved", "rejected", "correction_requested"])
    note = st.text_input("Note")
    if st.button("Submit review"):
        body = {"action": action, "reviewer": reviewer, "note": note}
        if call("post", f"/workflow/{selected}/review", json=body):
            st.success("Saved. Refresh the page to see the new status.")
    st.subheader("Audit trail")
    st.dataframe(call("get", f"/workflow/{selected}/history"))
