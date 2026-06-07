import streamlit as st
import sqlite3
import pandas as pd
import cohere
import uuid
from datetime import datetime, timedelta
import plotly.express as px

# Configuration
COHERE_API_KEY = ""
COHERE_MODEL = "command-a-plus-05-2026"
DB_PATH = 'blood_donation_oltp.db'

st.set_page_config(
    page_title="Thalessaviour | Admin Command Center",
    page_icon="🩸",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for a professional, colorful, and structured look
st.markdown("""
    <style>
    /* Main Background and Font */
    .main {
        background-color: #fee2e2;
        font-family: 'Inter', 'Segoe UI', sans-serif;
    }
    
    /* Header Styling */
    .main-header {
        color: #e93d5d;
        font-weight: 800;
        font-size: 2.5rem;
        margin-bottom: 0.5rem;
        border-bottom: 3px solid #e93d5d;
        padding-bottom: 10px;
    }
    
    /* Metric Card Styling */
    div[data-testid="stMetric"] {
        background-color: #fff1f2;
        border-left: 5px solid #e93d5d;
        padding: 20px;
        border-radius: 12px;
        box-shadow: 0 4px 6px rgba(0,0,0,0.05);
        transition: transform 0.2s;
    }
    div[data-testid="stMetric"]:hover {
        transform: translateY(-5px);
    }
    /* Force high contrast for metric text */
    div[data-testid="stMetric"] [data-testid="stMetricLabel"] {
        color: #2d3748 !important;
        font-weight: 600 !important;
    }
    div[data-testid="stMetric"] [data-testid="stMetricValue"] {
        color: #e93d5d !important;
        font-weight: 800 !important;
    }
    div[data-testid="stMetricDelta"] > div {
        color: #64748b !important;
    }
    
    /* Sidebar Styling */
    [data-testid="stSidebar"] {
        background-color: #2d3748;
    }
    [data-testid="stSidebar"] * {
        color: #fee2e2 !important;
    }
    
    /* Section Containers */
    .section-container {
        background-color: #fff1f2;
        padding: 25px;
        border-radius: 15px;
        margin-bottom: 25px;
        box-shadow: 0 2px 10px rgba(0,0,0,0.05);
        border: 1px solid #fee2e2;
    }
    
    /* Button Styling */
    .stButton>button {
        background-color: #e93d5d;
        color: #fff1f2;
        border-radius: 10px;
        height: 3.5rem;
        width: 100%;
        font-weight: bold;
        border: none;
        transition: 0.3s ease;
    }
    .stButton>button:hover {
        background-color: #2d3748;
        color: #fee2e2;
        box-shadow: 0 4px 15px rgba(233, 61, 93, 0.3);
    }
    
    /* Text secondary */
    .secondary-text {
        color: #64748b;
    }
    
    /* Table Styling */
    .stDataFrame {
        background-color: #fff1f2;
        border: 1px solid #fee2e2;
        border-radius: 10px;
    }

    /* Input and Label Visibility Fixes */
    [data-testid="stWidgetLabel"] p {
        color: #2d3748 !important;
        font-weight: 600 !important;
    }
    
    input {
        color: #2d3748 !important;
    }
    
    div[data-baseweb="select"] * {
        color: #2d3748 !important;
    }

    /* Input background overrides */
    div[data-baseweb="input"] > div {
        background-color: #fff1f2 !important;
    }
    div[data-baseweb="select"] > div {
        background-color: #fff1f2 !important;
    }
    </style>
    """, unsafe_allow_html=True)

def get_connection():
    return sqlite3.connect(DB_PATH)

def fetch_stats():
    conn = get_connection()
    stats = {}
    stats['total_donors'] = pd.read_sql_query("SELECT COUNT(*) FROM users WHERE role LIKE '%Donor%'", conn).iloc[0,0]
    stats['active_bridges'] = pd.read_sql_query("SELECT COUNT(*) FROM bridges WHERE bridge_status = 1", conn).iloc[0,0]
    stats['total_donations'] = pd.read_sql_query("SELECT SUM(donations_till_date) FROM user_donation_stats", conn).iloc[0,0]
    conn.close()
    return stats

def fetch_donors(blood_group=None, city=None):
    conn = get_connection()
    query = "SELECT u.user_id, u.first_name, u.last_name, u.blood_group, u.city, u.area, u.reliability_score, s.last_donation_date FROM users u JOIN user_donation_stats s ON u.user_id = s.user_id WHERE u.status = 'active'"
    params = []
    if blood_group:
        query += " AND u.blood_group = ?"
        params.append(blood_group)
    if city:
        query += " AND u.city = ?"
        params.append(city)
    df = pd.read_sql_query(query, conn, params=params)
    conn.close()
    return df

def get_eligible_donors_for_bridge(blood_group, city, area):
    conn = get_connection()
    three_months_ago = (datetime.now() - timedelta(days=90)).strftime('%Y-%m-%d')
    query = """
    SELECT u.user_id, u.first_name, u.last_name, u.blood_group, u.city, u.area, u.reliability_score, s.last_donation_date
    FROM users u JOIN user_donation_stats s ON u.user_id = s.user_id
    WHERE u.blood_group = ? AND (s.last_donation_date IS NULL OR s.last_donation_date <= ?) AND u.status = 'active'
    """
    df = pd.read_sql_query(query, conn, params=(blood_group, three_months_ago))
    conn.close()
    
    def score_donor(row):
        score = row['reliability_score']
        if row['city'].lower() == city.lower():
            score += 1000
            if row['area'].lower() == area.lower():
                score += 500
        return score
    
    df['score'] = df.apply(score_donor, axis=1)
    return df.sort_values(by='score', ascending=False)

def create_bridge(patient_details, selected_donors_df):
    try:
        conn = get_connection()
        cursor = conn.cursor()
        bridge_id = uuid.uuid4().hex
        cursor.execute("""
            INSERT INTO bridges (bridge_id, bridge_status, bridge_gender, bridge_blood_group, quantity_required, status_of_bridge, frequency_in_days)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (bridge_id, 1, patient_details['gender'], patient_details['blood_group'], 1.0, 1, 30))
        
        for _, row in selected_donors_df.iterrows():
            cursor.execute("INSERT INTO user_bridges (user_id, bridge_id) VALUES (?, ?)", (row['user_id'], bridge_id))
        
        conn.commit()
        conn.close()
        return bridge_id
    except Exception as e:
        st.error(f"DB Error: {e}")
        return None

# Sidebar Navigation
with st.sidebar:
    st.image("https://cdn-icons-png.flaticon.com/512/822/822143.png", width=100)
    st.title("Thalessaviour Admin")
    st.markdown("---")
    page = st.radio("MAIN NAVIGATION", ["Dashboard Overview", "Donor Directory", "Bridge Assignment Agent"], label_visibility="collapsed")
    st.markdown("---")
    st.info("System Status: Online 🟢")

if page == "Dashboard Overview":
    st.markdown('<h1 class="main-header">🩸 System Overview</h1>', unsafe_allow_html=True)
    
    stats = fetch_stats()
    col1, col2, col3 = st.columns(3)
    col1.metric("Total Active Donors", f"{stats['total_donors']:,}", "Registered")
    col2.metric("Life-Saving Bridges", f"{stats['active_bridges']:,}", "Active")
    col3.metric("Cumulative Donations", f"{int(stats['total_donations'] or 0):,}", "Units")
    
    st.subheader("📊 Network Distribution Analysis")
    df_all = fetch_donors()
    
    c1, c2 = st.columns(2)
    with c1:
        fig_bg = px.pie(df_all, names='blood_group', title="Inventory by Blood Group", 
                        color_discrete_sequence=[f'#e93d5d', '#2d3748', '#64748b', '#fee2e2'])
        fig_bg.update_traces(textposition='inside', textinfo='percent+label')
        st.plotly_chart(fig_bg, use_container_width=True)
    with c2:
        city_data = df_all['city'].value_counts().reset_index().head(10)
        fig_city = px.bar(city_data, x='city', y='count', title="Top 10 Active Cities",
                          labels={'count': 'Donor Count', 'city': 'City'},
                          color='count', color_continuous_scale=['#fee2e2', '#e93d5d'])
        st.plotly_chart(fig_city, use_container_width=True)

elif page == "Donor Directory":
    st.markdown('<h1 class="main-header">🔍 Intelligence Directory</h1>', unsafe_allow_html=True)
    
    with st.container():
        col1, col2 = st.columns([1, 2])
        unique_bgs = [bg for bg in fetch_donors()['blood_group'].unique() if bg is not None]
        bg_filter = col1.selectbox("Filter Blood Group", ["All Types"] + sorted(unique_bgs))
        city_filter = col2.text_input("📍 Search by City or Area", placeholder="Enter location name...")
        
        df = fetch_donors(None if bg_filter == "All Types" else bg_filter, city_filter if city_filter else None)
        st.dataframe(df, use_container_width=True, height=500)
        st.markdown(f'<p class="secondary-text">Displaying {len(df)} active records</p>', unsafe_allow_html=True)

elif page == "Bridge Assignment Agent":
    st.markdown('<h1 class="main-header">🤖 AI Bridge Optimizer</h1>', unsafe_allow_html=True)
    
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.subheader("📋 Patient Profiling")
        with st.form("patient_form"):
            p_bg = st.selectbox("Blood Group Required", ["A Positive", "O Positive", "B Positive", "AB Positive", "A Negative", "O Negative", "B Negative", "AB Negative"])
            p_city = st.text_input("Target City", "Hyderabad")
            p_area = st.text_input("Target Area", "Gachibowli")
            p_gender = st.selectbox("Patient Gender", ["Male", "Female", "Other"])
            
            st.markdown("###")
            submit = st.form_submit_button("GENERATE OPTIMAL BRIDGE")
        
    with col2:
        if submit:
            with st.spinner("🚀 AI Agent is orchestrating donor data..."):
                df_eligible = get_eligible_donors_for_bridge(p_bg, p_city, p_area)
                
                if df_eligible.empty:
                    st.error("❌ CRITICAL: No eligible donors found in the network for this profile.")
                else:
                    top_10 = df_eligible.head(10)
                    
                    donor_info = ""
                    for i, (_, d) in enumerate(top_10.iterrows()):
                        donor_info += f"{i+1}. {d['first_name']} {d['last_name']}, {d['area']}, {d['city']}, Rel: {d['reliability_score']}\n"
                    
                    co = cohere.Client(COHERE_API_KEY)
                    prompt = f"Assign these 10 donors as a permanent 'Bridge' for a {p_bg} patient in {p_area}, {p_city}. Rank them and explain why this selection is optimal. Use markdown formatting. Donors:\n{donor_info}"
                    
                    try:
                        response = co.v2.chat(model=COHERE_MODEL, messages=[{"role": "user", "content": prompt}])
                        report = "".join([item.text for item in response.message.content if hasattr(item, 'text')])
                        
                        st.markdown('<div class="section-container">', unsafe_allow_html=True)
                        st.success("✅ Bridge Optimized and Secured")
                        st.markdown(report)
                        
                        bridge_id = create_bridge({'blood_group': p_bg, 'gender': p_gender}, top_10)
                        if bridge_id:
                            st.info(f"🔗 **System Update:** Bridge successfully synchronized. ID: `{bridge_id}`")
                        st.markdown('</div>', unsafe_allow_html=True)
                        
                    except Exception as e:
                        st.error(f"⚠️ AI Agent Communication Error: {e}")
                        st.dataframe(top_10)
        else:
            pass

