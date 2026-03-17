import streamlit as st
from ai_engine import process_query

st.title("AI DevOps Access Assistant")

query = st.text_input("Ask a question")

if query:
    result = process_query(query)
    st.write(result)