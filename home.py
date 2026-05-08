import streamlit as st

st.set_page_config(
    page_title="SmartEMS Tunisia",
    page_icon="🚑",
    layout="wide"
)

st.title("🚑 SmartEMS Tunisia")
st.subheader("Système Intelligent de Dispatch et Routage des Urgences Médicales")

st.markdown("---")

col1, col2, col3 = st.columns(3)

with col1:
    st.markdown("### 📊 Dispatcher")
    st.write("Gérez les ambulances et les urgences en temps réel")
    if st.button("Accéder au Dashboard"):
        st.switch_page("dashboard.py")

with col2:
    st.markdown("### 🚗 Chauffeur")
    st.write("Recevez vos missions et itinéraires")
    if st.button("Accéder à l'interface"):
        st.switch_page("driver.py")

with col3:
    st.markdown("### 🏥 Services")
    st.write("Hôpitaux partenaires :")
    st.write("- Hôpital La Rabta")
    st.write("- Hôpital Charles Nicolle")
    st.write("- Hôpital Mongi Slim")

st.markdown("---")
st.info("📞 Urgences : Appelez le 190 (SAMU Tunisie)")

with st.sidebar:
    st.header("SmartEMS")
    st.write("Version 1.0")
    st.write("Humanovators 2.0 Hackathon")