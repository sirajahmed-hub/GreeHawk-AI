# dashboard.py - FULL & FINAL VERSION (With Firebase Login/Signup)
import streamlit as st
import requests
import pandas as pd
import json
import os
import pyrebase
from datetime import datetime
import time
import firebase_admin
from firebase_admin import credentials, db as admin_db
import plotly.express as px
import plotly.graph_objects as go
import pydeck as pdk
from firebase_admin import credentials, firestore, initialize_app
from dotenv import load_dotenv
import cloudinary
import cloudinary.uploader

# ================= CLOUDINARY SETUP =================
load_dotenv()  # loads .env file automatically

cloudinary.config(
    cloud_name = os.getenv("CLOUDINARY_CLOUD_NAME"),
    api_key    = os.getenv("CLOUDINARY_API_KEY"),
    api_secret = os.getenv("CLOUDINARY_API_SECRET"),
    secure=True

)
DATASET_DIR = r"D:\Yolo11s_1280x_strch"
DATASET_CLASSES = ["plastic_bag", "plastic_wrapper"]
# ====================== CONFIG ======================
# MUST BE FIRST: Set page config before any other Streamlit calls
st.set_page_config(page_title="GreenHawk", layout="wide")

st.markdown("""
<style>
    /* Thin scrollbar for main page */
    ::-webkit-scrollbar {
        width: 6px;
        height: 6px;
    }
    
    ::-webkit-scrollbar-track {
        background: #f1f1f1;
        border-radius: 10px;
    }
    
    ::-webkit-scrollbar-thumb {
        background: #888;
        border-radius: 10px;
    }
    
    ::-webkit-scrollbar-thumb:hover {
        background: #555;
    }
    
    /* For Firefox */
    * {
        scrollbar-width: thin;
        scrollbar-color: #888 #f1f1f1;
    }
</style>
""", unsafe_allow_html=True)



# ====================== FIREBASE SETUP ======================
firebase_config = {
    "apiKey": os.getenv("FIREBASE_API_KEY") or (st.secrets.get("FIREBASE_API_KEY") if "FIREBASE_API_KEY" in st.secrets else ""),
    "authDomain": st.secrets.get("FIREBASE_AUTH_DOMAIN", "") if "FIREBASE_AUTH_DOMAIN" in st.secrets else "",
    "databaseURL": st.secrets.get("FIREBASE_DATABASE_URL", "") if "FIREBASE_DATABASE_URL" in st.secrets else "",
    "storageBucket": st.secrets.get("FIREBASE_STORAGE_BUCKET", "") if "FIREBASE_STORAGE_BUCKET" in st.secrets else "",
}

if not all(firebase_config.values()):
    st.error("Firebase configuration is missing from secrets.toml or environment variables. Please add FIREBASE_API_KEY, FIREBASE_AUTH_DOMAIN, FIREBASE_DATABASE_URL, FIREBASE_STORAGE_BUCKET.")
    st.stop()

firebase = pyrebase.initialize_app(firebase_config)
auth = firebase.auth()
db = firebase.database()

# Session state for user
if 'user' not in st.session_state:
    st.session_state.user = None
# ====================== FIREBASE ADMIN SDK FOR DETECTIONS ======================


# Initialize Admin SDK (separate from Pyrebase)
if not firebase_admin._apps:  # Prevent re-initialization error
    admin_cred = credentials.Certificate(dict(st.secrets["firebase"]))
    firebase_admin.initialize_app(admin_cred, {
        "databaseURL": "https://ai-trash-fyp-default-rtdb.firebaseio.com/"
    })
# ====================== GEMINI SETUP ======================
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY") or (st.secrets.get("GEMINI_API_KEY") if "GEMINI_API_KEY" in st.secrets else None)
if GEMINI_API_KEY:
    st.sidebar.success("Gemini Connected")
else:
    st.sidebar.warning("⚠️ GEMINI_API_KEY not set! Add it to .streamlit/secrets.toml")

# ====================== SERVER ENDPOINTS ======================
SERVER_BASE = "http://127.0.0.1:8000"
DETECTIONS_ENDPOINT = f"{SERVER_BASE}/detections"
LOCATION_ENDPOINT = f"{SERVER_BASE}/location"

# ====================== AUTHENTICATION PAGE ======================
import base64
from datetime import datetime


# Add this function at the top of your file
def get_base64_image(image_path):
    try:
        with open(image_path, "rb") as img_file:
            return base64.b64encode(img_file.read()).decode()
    except:
        return ""

# CRITICAL: Initialize session state FIRST before any UI rendering
if 'user' not in st.session_state:
    st.session_state.user = None

# Add global CSS that ALWAYS hides login elements when user is logged in
if st.session_state.user is not None:
    # User is logged in - IMMEDIATELY hide all login elements
    st.markdown("""
        <style>
        /* Forcefully remove all login page elements */
        .image-slider {
            display: none !important;
            visibility: hidden !important;
            opacity: 0 !important;
            width: 0 !important;
            height: 0 !important;
            position: absolute !important;
            left: -99999px !important;
            pointer-events: none !important;
        }
        .image-slider img {
            display: none !important;
            visibility: hidden !important;
            opacity: 0 !important;
        }
        .logo-container {
            display: none !important;
            visibility: hidden !important;
            opacity: 0 !important;
        }
                
        .block-container > div:first-child {
            margin-top: 0 !important;
            padding-top: 0 !important;
        }
                
        h1, h2, h3 {
            margin-top: 0 !important;
            padding-top: 0 !important;
        }
        [data-testid="stAppViewBlockContainer"] {
            padding-top: 0 rem !important;
        }
                
        /* Reset background color for dashboard */
        .main .block-container {
                
            background-color: transparent !important;
            max-width: 100% !important;
            padding: 0rem !important;
            margin: 0 auto !important;
            height: auto !important;
            overflow: visible !important;
            position: relative !important;
        }
        
        /* Show sidebar for dashboard */
        [data-testid="stSidebar"] {
            display: block !important;
        }
        /* Reset overflow for dashboard */
       /* Only hide scrollbar on LOGIN page, not dashboard */
        .login-page html, .login-page body, 
        .login-page [data-testid="stAppViewContainer"], 
        .login-page .main {
            overflow: hidden !important;
        }
        ::-webkit-scrollbar {
            display: block !important;
            width: auto !important;
        }
        /* Kill all animations */
        .image-slider *, .logo-container * {
            animation: none !important;
            transition: none !important;
        }
        </style>
    """, unsafe_allow_html=True)

# Now render the appropriate page based on login state
if st.session_state.user is None:
    # ============ LOGIN/SIGNUP PAGE ============
    # Hide sidebar and scrollbar on login/signup page
    st.markdown("""
        <style>
        [data-testid="stSidebar"] {
            display: none;
        }
        /* Hide scrollbar completely */
        ::-webkit-scrollbar {
            display: none !important;
            width: 0 !important;
            height: 0 !important;
        }
        html, body, [data-testid="stAppViewContainer"], .main {
            scrollbar-width: none !important;
            -ms-overflow-style: none !important;
            overflow: hidden !important;
        }
        /* Full height layout - POSITIONED ON LEFT */
        .main .block-container {
            max-width: 280px;
            padding-top: 2.5rem;
            padding-bottom: 2.5rem;
            padding-left: 3rem;
            margin-left: 0;
            margin-right: auto;
            height: 100vh;
            background-color: #E3F2FD;
            z-index: 10;
            position: relative;
        }
        .stTabs [data-baseweb="tab-list"] {
            gap: 14px;
            justify-content: center;
        }
        .stTabs [data-baseweb="tab"] {
            padding: 5px 14px;
            font-size: 18px;
        }
        /* Make input boxes SMALLER width */
        .stTextInput {
            max-width: 350px !important;
            margin-bottom: 10px !important;
        }
        .stTextInput > div {
            max-width: 350px !important;
            background-color: #FAF9EE !important;
        }
        .stTextInput > div > div {
            max-width: 350px !important;
        }
        .stTextInput > div > div > input {
            padding: 6px 10px !important;
            font-size: 16px !important;
            height: 36px !important;
            min-height: 36px !important;
            max-width: 350px !important;
            background-color: #FAF9EE !important;
            color: #000000 !important;
            -webkit-text-fill-color: #000000 !important;
        }
        .stTextInput > label {
            font-size: 25px !important;
            margin-bottom: 3px !important;
            font-weight: 500 !important;
        }
        /* Change eye icon background color to white */
        .stTextInput button {
            background-color: #FAF9EE !important;
            border: none !important;
        }
        /* Make buttons appropriate size */
        .stButton {
            margin-top: 10px !important;
            max-width: 250px !important;
        }
        .stButton > button {
            padding: 6px 18px !important;
            font-size: 14px !important;
            height: 36px !important;
            min-height: 36px !important;
            width: 100% !important;
            background-color: #B0DB9C !important;
        }
        /* Logo styling */
        .logo-container {
            text-align: center;
            margin-bottom: 2rem;
        }
        .logo-container img {
            max-width: 200px;
            height: auto;
        }
        /* Make headers appropriate size */
        h2 {
            font-size: 35px !important;
            margin-bottom: 0.7rem !important;
            margin-top: 0.5rem !important;
            text-align: center;
            color: #628141 !important;
        }
        /* Reduce spacing in tabs */
        .stTabs [data-baseweb="tab-panel"] {
            padding-top: 14px !important;
        }
        /* Ensure container restricts width */
        [data-testid="stVerticalBlock"] {
            max-width: 420px !important;
        }
        /* Role selector styling */
        .stRadio > label {
            font-size: 14px !important;
            font-weight: 500 !important;
            margin-bottom: 4px !important;
        }
        .stRadio > div {
            display: flex !important;
            flex-direction: row !important;
            gap: 12px !important;
        }
        .stRadio > div > label {
            background-color: #FAF9EE !important;
            border: 1.5px solid #B0DB9C !important;
            border-radius: 8px !important;
            padding: 5px 14px !important;
            font-size: 13px !important;
            cursor: pointer !important;
            transition: all 0.2s ease !important;
        }
        .stRadio > div > label:hover {
            background-color: #B0DB9C !important;
        }
        /* Image slider on RIGHT side - takes remaining space */
        .image-slider {
            position: fixed;
            right: 0;
            top: 0;
            width: calc(90% - 400px);
            height: 100vh;
            overflow: hidden;
            z-index: 1;
        }
        .image-slider img {
            width: 100%;
            height: 100%;
            object-fit: cover;
            position: absolute;
            top: 0;
            left: 0;
            opacity: 0;
            animation: slideShow 15s infinite;
        }
        .image-slider img:nth-child(1) { animation-delay: 0s; }
        .image-slider img:nth-child(2) { animation-delay: 5s; }
        .image-slider img:nth-child(3) { animation-delay: 10s; }
        @keyframes slideShow {
            0%  { opacity: 0; }
            3%  { opacity: 1; }
            30% { opacity: 1; }
            33% { opacity: 0; }
            100%{ opacity: 0; }
        }
        </style>
    """, unsafe_allow_html=True)

    # Convert your local images to base64
    img1_base64 = get_base64_image("images/d6.jpg")
    img2_base64 = get_base64_image("images/d2.jpg")
    img3_base64 = get_base64_image("images/d5.jpg")
    img4_base64 = get_base64_image("images/d3.jpg")

    # Convert logo to base64
    logo_base64 = get_base64_image("images/logo.png")

    # Add image slider HTML
    st.markdown(f"""
        <div class="image-slider">
            <img src="data:image/jpeg;base64,{img1_base64}" alt="Image 1">
            <img src="data:image/jpeg;base64,{img2_base64}" alt="Image 2">
            <img src="data:image/jpeg;base64,{img3_base64}" alt="Image 3">
            <img src="data:image/jpeg;base64,{img4_base64}" alt="Image 4">
        </div>
    """, unsafe_allow_html=True)

    # Display logo
    st.markdown(f"""
        <div class="logo-container">
            <img src="data:image/png;base64,{logo_base64}" alt="Logo">
        </div>
    """, unsafe_allow_html=True)

    login_tab, signup_tab = st.tabs(["Login", "Signup"])

    # ── ROLES ──────────────────────────────────────────────────────────────────────
    ROLES = ["Admin", "Field Manager"]

    # ── LOGIN TAB ─────────────────────────────────────────────────────────────────
    with login_tab:
        st.header("Login")

        email    = st.text_input("Email",    key="login_email")
        password = st.text_input("Password", type="password", key="login_password")

        # Role selector — user must pick the role they signed up with
        login_role = st.radio(
            "Login as",
            options=ROLES,
            horizontal=True,
            key="login_role"
        )

        if st.button("Login"):
            if not email or not password:
                st.error("Please enter your email and password.")
            else:
                try:
                    user = auth.sign_in_with_email_and_password(email, password)
                    uid  = user["localId"]

                    # Fetch the role that was stored at signup
                    user_data      = db.child("users").child(uid).get().val()
                    stored_role    = user_data.get("role") if user_data else None

                    if stored_role != login_role:
                        # Role mismatch — block login
                        st.error(
                            f"This account is registered as **{stored_role}**. "
                            f"Please select the correct role and try again."
                        )
                    else:
                        # Role matches — allow login
                        st.session_state.user      = user
                        st.session_state.user_role = stored_role
                        st.session_state.user_name = user_data.get("name", "")
                        st.success(f"Logged in successfully as {stored_role}!")
                        st.rerun()

                except Exception as e:
                    st.error("Invalid email or password. Please try again.")

        # ── FORGOT PASSWORD ───────────────────────────────────────────────────────────
        st.markdown("""
        <style>
             
            /* Your existing button CSS */
            div[data-testid="stButton"].forgot-btn > button {
                max-width: 100px !important;
                background-color: transparent !important;
                border: none !important;
                color: #628141 !important;
                font-size: 13px !important;
                padding: 0 !important;
                height: auto !important;
                min-height: auto !important;
                text-decoration: underline !important;
                cursor: pointer !important;
                box-shadow: none !important;
                margin-top: 0px !important;
            }

            /* New: Reduce width of input box inside forgot password expander */
            div[data-testid="stExpander"] div[data-testid="stTextInput"] {
                max-width: 350px !important;   /* ← Change this value */
                width: 100% !important;
            }
                    
            div[data-testid="stExpander"] {
            margin-right: 10px !important;
            width: 280px !important;
            
            margin: auto;
        } 
        </style>
        """, unsafe_allow_html=True)

        st.markdown("<div style='margin-top: 6px;'></div>", unsafe_allow_html=True)

        forgot_expander = st.expander("Forgot Password?")
        with forgot_expander:
            reset_email = st.text_input("Enter your registered email", key="reset_email")
            
            if st.button("Send Reset Email", key="reset_btn"):
                if not reset_email:
                    st.error("Please enter your email address.")
                else:
                    try:
                        auth.send_password_reset_email(reset_email)
                        st.success("Password reset email sent! Check your inbox (and spam folder).")
                    except Exception as e:
                        error_msg = str(e)
                        if "EMAIL_NOT_FOUND" in error_msg:
                            st.error("No account found with this email.")
                        else:
                            st.error("Failed to send reset email. Please try again.")            

    # ── SIGNUP TAB ────────────────────────────────────────────────────────────────
    with signup_tab:
        st.header("Signup")

        name     = st.text_input("Name",     key="signup_name")
        email    = st.text_input("Email",    key="signup_email")
        password = st.text_input("Password", type="password", key="signup_password")

        # Role selector — choose the role for this account
        signup_role = st.radio(
            "Register as",
            options=ROLES,
            horizontal=True,
            key="signup_role"
        )

        if st.button("Signup"):
            if name and email and password:
                try:
                    user = auth.create_user_with_email_and_password(email, password)
                    uid  = user["localId"]
                    signup_time = datetime.now().isoformat()

                    try:
                        db.child("users").child(uid).set({
                            "name":        name,
                            "email":       email,
                            "role":        signup_role,   # ← role saved to DB
                            "signup_time": signup_time
                        })
                    except Exception as db_error:
                        st.warning(f"User created but database save failed: {str(db_error)}")

                    st.session_state.user      = user
                    st.session_state.user_role = signup_role
                    st.session_state.user_name = name
                    st.success(f"Signed up successfully as {signup_role}!")
                    st.rerun()

                except Exception as e:
                    error_msg = str(e)
                    if "EMAIL_EXISTS" in error_msg:
                        st.error("This email is already registered. Please try logging in instead.")
                    elif "WEAK_PASSWORD" in error_msg:
                        st.error("Password is too weak. Please use at least 6 characters.")
                    elif "INVALID_EMAIL" in error_msg:
                        st.error("Invalid email format. Please check your email address.")
                    else:
                        st.error(f"Signup error: {error_msg}")
            else:
                st.error("Please fill all fields.")
else:
    # ============ DASHBOARD PAGE ============
    # User is logged in - show dashboard
    def render_title():
        import base64
        with open("images/logo.png", "rb") as f:
            logo_b64 = base64.b64encode(f.read()).decode()
        st.markdown(f"""
            <div style="display:flex;align-items:center;gap:12px;margin-bottom:0.5rem;">
                <img src="data:image/png;base64,{logo_b64}" style="height:100px;width:auto;"/>
                <h1 style="margin:0;padding:0;">GreenHawk Dashboard</h1>
            </div>
        """, unsafe_allow_html=True)
    render_title()
    st.sidebar.success(f"Welcome, {st.session_state.user['email']}")
    
    if st.sidebar.button("Logout"):
        st.session_state.user = None
        st.rerun()
    
    # Add your dashboard content here
    st.write("Dashboard content goes here...")
    st.write("Your AI Trash Detection features...")
    # ====================== SIDEBAR ======================
    st.sidebar.header("Mission CSV")
    mission_csv = st.sidebar.file_uploader("Upload CSV (name,lat,lon)", type=["csv"])


    # ====================== FETCH DETECTIONS ======================
    @st.cache_data(ttl=30)
    def fetch_detections(page=1, per_page=3):
        ref = admin_db.reference("detections")
        all_data = ref.get() or {}
        items = []
        for key, val in all_data.items():
            if isinstance(val, dict):
                clean = dict(val)      # ✅ keep ALL fields including "image" and "cloudinary_url"
                clean["id"] = key
                items.append(clean)
        items.sort(key=lambda x: x.get("timestamp", 0), reverse=True)
        total = len(items)
        start = (page - 1) * per_page
        return items[start:start + per_page], total    
        

    detections = fetch_detections()

    # ====================== GEMINI SUGGESTION FUNCTION ======================
    @st.cache_data(ttl=86400, show_spinner=False)  # Cache for 24 hours
    def gemini_suggestion(label: str) -> dict:
        if not GEMINI_API_KEY:
            return {"recyclable": "Set API Key", "percentage": "-", "level": "-", "new_products": "Gemini API Key not set"}

        # Use gemini-2.5-flash (latest, fastest model available)
        url = f"https://generativelanguage.googleapis.com/v1/models/gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
        
        prompt = f'''
        Trash item: "{label}"
        Give answer in JSON only with these keys:
        {{
          "recyclable": "Yes/No/Limited/Specialized",
          "percentage": "XX-YY%" or "Nearly 100%",
          "level": "High/Medium/Low",
          "new_products": "List 5-8 realistic products that can be made after recycling (Pakistan/global context)"
        }}
        '''
        
        payload = {
            "contents": [{
                "parts": [{"text": prompt}]
            }]
        }
        
        try:
            response = requests.post(url, json=payload, timeout=30)
            
            if response.status_code == 429:
                return {"recyclable": "Rate Limited", "percentage": "—", "level": "—", 
                        "new_products": "Free tier quota exceeded. Wait 1 min or upgrade API plan."}
            
            if response.status_code != 200:
                return {"recyclable": "API Error", "percentage": "?", "level": "?", 
                        "new_products": f"Error {response.status_code}: {response.text[:150]}"}
            
            data = response.json()
            
            # Extract text from response
            if "candidates" not in data or len(data["candidates"]) == 0:
                return {"recyclable": "Blocked", "percentage": "N/A", "level": "N/A", 
                        "new_products": "Response blocked by safety filters"}
            
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            text = text.strip().replace("```json", "").replace("```", "")
            
            return json.loads(text)
            
        except json.JSONDecodeError as e:
            return {"recyclable": "JSON Error", "percentage": "?", "level": "?", 
                    "new_products": f"Could not parse response: {str(e)[:50]}"}
        except requests.exceptions.Timeout:
            return {"recyclable": "Timeout", "percentage": "?", "level": "?", 
                    "new_products": "Request timed out"}
        except Exception as e:
            return {"recyclable": "Error", "percentage": "?", "level": "?", 
                    "new_products": str(e)[:100]}

    # ====================== TABS ======================
    user_role = st.session_state.get("user_role", "Field Manager")

    if user_role == "Admin":
        tab1,  tab2, tab3, tab4, tab6, tab7 = st.tabs([
            "Live Detections",  
            "Mission Planner",
            "Smart Recycling Guide", 
            "Statistics", 
            "Admin Map", 
            "Class Co-occurrence Matrix"
        ])
    else:
        # Field Manager sees only 3 tabs
        tab1, tab2, tab7 = st.tabs([
            "Live Detections", 
            "Mission Planner", 
            "Class Co-occurrence Matrix"
        ])
        # Set unused tabs to None
        tab3 = None
        tab4 = None
        tab6 = None

    # ==================== TAB 1: Live Detections ====================
   # ==================== TAB 1: Live Detections ====================
    with tab1:
        st.header("Live Detections")

        col_left, col_right = st.columns([1, 3])
        with col_left:
            if st.button("🔄 Refresh Detections"):
                st.rerun()

        # ── Pagination state ──────────────────────────────────────────────────
        PER_PAGE = 3
        if "detection_page" not in st.session_state:
            st.session_state.detection_page = 1

        detections, total = fetch_detections(
            page=st.session_state.detection_page,
            per_page=PER_PAGE
        )
        total_pages = max(1, -(-total // PER_PAGE))

        # ── Summary metrics ───────────────────────────────────────────────────
        all_data_ref = admin_db.reference("detections").get() or {}
        all_items = [
            {k: v for k, v in item.items() if k != "image"}
            for item in all_data_ref.values()
            if isinstance(item, dict)
        ]

        st.subheader("Summary")
        c1, c2, c3 = st.columns(3)

        c1.metric("Total Detections", len(all_items))

        from collections import Counter

        # Global labels (for Unique Types - keeping as it was)
        all_labels_flat = [
            lbl
            for d in all_items
            for lbl in (d.get("labels") or ([d.get("label")] if d.get("label") else []))
        ]
        c2.metric("Unique Types", len(set(all_labels_flat)))

        # ── MOST FREQUENT: Now shows for CURRENT PAGE only ─────────────────────
        page_labels_flat = [
            lbl
            for d in detections          # 'detections' = current page items
            for lbl in (d.get("labels") or ([d.get("label")] if d.get("label") else []))
        ]

        most_common = Counter(page_labels_flat).most_common(1)[0][0] if page_labels_flat else "N/A"

        c3.metric("Most Frequent", most_common)

        st.markdown("---")

        if total == 0:
            st.info("No detections yet. Run the detector to upload detections.")
        else:
            # ── Sort ──────────────────────────────────────────────────────────
            st.subheader("Sort & Filter")
            sort_option = st.selectbox(
                "Sort by:",
                ["Latest First", "Oldest First", "Label (A-Z)", "Label (Z-A)"],
                key="sort_select"
            )
            if sort_option == "Latest First":
                detections.sort(key=lambda x: x.get("timestamp", 0), reverse=True)
            elif sort_option == "Oldest First":
                detections.sort(key=lambda x: x.get("timestamp", 0))
            elif sort_option == "Label (A-Z)":
                detections.sort(key=lambda x: x.get("label", "").lower())
            elif sort_option == "Label (Z-A)":
                detections.sort(key=lambda x: x.get("label", "").lower(), reverse=True)

            # ── Detections table ──────────────────────────────────────────────
            st.subheader("Detections Table")
            table_data = []
            for d in detections:
                labels = d.get("labels", []) or ([d.get("label", "")] if d.get("label") else [])
                unique_labels = list(dict.fromkeys(labels))
                table_data.append({
                    "Labels": ", ".join(unique_labels) if unique_labels else "N/A",
                    "Count": len(unique_labels),
                    "Timestamp": d.get("timestamp", "")
                })
            st.dataframe(pd.DataFrame(table_data), use_container_width=True)

            # ── Delete controls ───────────────────────────────────────────────
            st.subheader("Detected Images")
            st.markdown("---")
            if user_role == "Admin": 
                delete_options_dict = {}
                for idx, d in enumerate(detections):
                    labels = d.get("labels", []) or ([d.get("label", "unknown")] if d.get("label") else ["unknown"])
                    label_text = ", ".join(list(dict.fromkeys(labels)))
                    display_name = f"Detection {(st.session_state.detection_page - 1) * PER_PAGE + idx + 1}: {label_text}"
                    delete_options_dict[display_name] = {"id": d.get("id"), "index": idx}
            
                selected_deletes = st.multiselect(
                    f"🗑️ Select detections to delete (showing page {st.session_state.detection_page}):",
                    list(delete_options_dict.keys()),
                    key="delete_select",
                    placeholder="Choose items to remove..."
                )

                col_del1, col_del2, col_del3 = st.columns([1, 1, 3])
                with col_del1:
                    if st.button("🗑️ Delete Selected", type="primary"):
                        if selected_deletes:
                            deleted_count = 0
                            errors = []
                            for sel in selected_deletes:
                                info = delete_options_dict[sel]
                                if info["id"]:
                                    try:
                                        admin_db.reference(f"detections/{info['id']}").delete()
                                        deleted_count += 1
                                    except Exception as e:
                                        errors.append(f"#{info['index']+1}: {e}")
                                else:
                                    errors.append(f"#{info['index']+1}: No ID found")
                            if deleted_count:
                                st.success(f"✅ Deleted {deleted_count} detection(s)!")
                            for err in errors:
                                st.error(f"❌ {err}")
                            if deleted_count:
                                time.sleep(1)
                                st.rerun()
                        else:
                            st.warning("⚠️ Please select at least one detection to delete.")

                with col_del2:
                    if st.button("🗑️ Delete All", type="secondary"):
                        if st.session_state.get("confirm_delete_all", False):
                            try:
                                admin_db.reference("detections").delete()
                                st.success("All detections deleted!")
                                st.session_state.confirm_delete_all = False
                                st.session_state.detection_page = 1
                                time.sleep(1)
                                st.rerun()
                            except Exception as e:
                                st.error(f"Error: {e}")
                        else:
                            st.session_state.confirm_delete_all = True
                            st.warning("⚠️ Click 'Delete All' again to confirm!")

                st.markdown("---")
            else:
                # Field Manager sees this instead
                st.info("🔒 View only mode — contact Admin to delete detections.")    

            # ── Cloudinary URL helpers ────────────────────────────────────────
            def get_thumbnail_url(url, width=500, height=340):
                """Grid thumbnail — cropped to fill card uniformly, fast CDN delivery."""
                if not url:
                    return ""
                return url.replace("/upload/", f"/upload/w_{width},h_{height},c_fill,q_auto,f_auto/")

            def get_full_url(url):
                """Modal image — full resolution, no crop, no size limit, high quality."""
                if not url:
                    return ""
                return url.replace("/upload/", "/upload/q_90,f_auto/")

            # ── EAGER LOADING: Pre-build all URLs before rendering ────────────
            eager_cards = []
            for idx, d in enumerate(detections, 1):
                cloudinary_url = d.get("cloudinary_url", "")
                img_b64        = d.get("image", "")

                labels        = d.get("labels", []) or ([d.get("label", "")] if d.get("label") else [])
                unique_labels = list(dict.fromkeys(labels))
                label         = ", ".join(unique_labels) if unique_labels else "N/A"
                global_idx    = (st.session_state.detection_page - 1) * PER_PAGE + idx

                if cloudinary_url:
                    thumb = get_thumbnail_url(cloudinary_url)
                    full  = get_full_url(cloudinary_url)
                    eager_cards.append({
                        "type":       "cloudinary",
                        "thumb":      thumb,
                        "full":       full,
                        "label":      label,
                        "labels_raw": labels,
                        "global_idx": global_idx,
                        "idx":        idx,
                    })
                elif img_b64:
                    data_uri = f"data:image/jpeg;base64,{img_b64}"
                    eager_cards.append({
                        "type":       "legacy",
                        "thumb":      data_uri,
                        "full":       data_uri,
                        "label":      label,
                        "labels_raw": labels,
                        "global_idx": global_idx,
                        "idx":        idx,
                    })
                else:
                    eager_cards.append({
                        "type":       "empty",
                        "thumb":      "",
                        "full":       "",
                        "label":      label,
                        "labels_raw": labels,
                        "global_idx": global_idx,
                        "idx":        idx,
                    })

            # ── Gallery HTML — Eager Loading ──────────────────────────────────
            gallery_html = """
            <style>
                * { box-sizing: border-box; }
                body { margin: 0 !important; padding: 0 !important; }

                /* ── Modal ── */
                .modal {
                    display: none;
                    position: fixed;
                    inset: 0;
                    z-index: 999;
                    background: rgba(0,0,0,0.92);
                    align-items: center;
                    justify-content: center;
                }
                .modal.open { display: flex; }
                .modal-wrapper {
                    width: 100%; height: 100%;
                    display: flex; align-items: center; justify-content: center;
                }
                .modal-content {
                    max-width: 90vw; max-height: 90vh;
                    object-fit: contain;
                    border-radius: 6px;
                    transform-origin: center center;
                    transition: transform 0.1s ease;
                    cursor: grab; user-select: none;
                }
                .modal-content.grabbing { cursor: grabbing; }
                .close {
                    position: fixed; top: 15px; right: 35px;
                    color: #f1f1f1; font-size: 40px; font-weight: bold;
                    cursor: pointer; z-index: 1000; line-height: 1;
                }
                .zoom-controls {
                    position: fixed; bottom: 20px; left: 50%;
                    transform: translateX(-50%);
                    display: flex; gap: 10px; z-index: 1000;
                }
                .zoom-btn {
                    background: rgba(255,255,255,0.15); color: white;
                    border: 1px solid rgba(255,255,255,0.3); border-radius: 8px;
                    padding: 8px 18px; font-size: 20px; cursor: pointer;
                    transition: background 0.2s;
                }
                .zoom-btn:hover { background: rgba(255,255,255,0.3); }
                .zoom-label {
                    background: rgba(255,255,255,0.15); color: white;
                    border-radius: 8px; padding: 8px 14px; font-size: 14px;
                    display: flex; align-items: center;
                    min-width: 60px; justify-content: center;
                }

                /* ── Gallery grid ── */
                .gallery-container {
                    display: grid;
                    grid-template-columns: repeat(3, 1fr);
                    gap: 20px; width: 100%;
                }
                @media(max-width:1200px){ .gallery-container{ grid-template-columns: repeat(2,1fr); } }
                @media(max-width:768px) { .gallery-container{ grid-template-columns: 1fr; } }

                /* ── Card ── */
                .image-card {
                    background: white; border-radius: 12px; overflow: hidden;
                    box-shadow: 0 4px 12px rgba(0,0,0,.08);
                    transition: transform 0.3s, box-shadow 0.3s;
                    position: relative;
                }
                .image-card:hover {
                    transform: translateY(-5px);
                    box-shadow: 0 8px 24px rgba(0,0,0,.15);
                }

                /* ── Fixed aspect ratio wrapper ── */
                .img-wrap {
                    position: relative;
                    width: 100%;
                    padding-top: 68%;
                    overflow: hidden;
                    background: #f0f0f0;
                    cursor: pointer;
                }

                .img-wrap img {
                    position: absolute;
                    inset: 0;
                    width: 100%; height: 100%;
                    object-fit: cover;
                    opacity: 1;
                    transition: transform 0.3s;
                }
                .img-wrap:hover img { transform: scale(1.04); }

                /* badges */
                .image-number {
                    position: absolute; top: 10px; left: 10px;
                    background: rgba(25,118,210,.9); color: white;
                    padding: 5px 12px; border-radius: 20px;
                    font-weight: bold; font-size: 13px; z-index: 5;
                    pointer-events: none;
                }
                .badge-cdn {
                    position: absolute; top: 10px; right: 10px;
                    background: rgba(34,197,94,.85); color: white;
                    font-size: 10px; font-weight: 700; padding: 3px 8px;
                    border-radius: 20px; z-index: 5; pointer-events: none;
                }
                .badge-legacy {
                    position: absolute; top: 10px; right: 10px;
                    background: rgba(234,179,8,.85); color: #1a1a1a;
                    font-size: 10px; font-weight: 700; padding: 3px 8px;
                    border-radius: 20px; z-index: 5; pointer-events: none;
                }
                .card-body {
                    padding: 12px; background: #f8f9fa;
                }
                .card-label {
                    color: #333;
                    font-size: 15px;
                    font-weight: bold;
                    margin-bottom: 6px;
                    display: block;
                }
                .card-counts {
                    display: flex;
                    flex-wrap: wrap;
                    gap: 5px;
                    margin-top: 6px;
                }
                .count-chip {
                    background: #e8f0fe;
                    color: #1a56db;
                    font-size: 12px;
                    font-weight: 600;
                    padding: 3px 10px;
                    border-radius: 20px;
                    border: 1px solid #c3d3fc;
                }
                .count-total {
                    margin-top: 6px;
                    font-size: 12px;
                    color: #666;
                }

                .anomaly-chip {
                    background: #fff0f0 !important;
                    color: #c0392b !important;
                    border: 1px solid #f5b7b1 !important;
                }
                .anomaly-banner {
                    background: #c0392b;
                    color: white;
                    font-size: 12px;
                    font-weight: 700;
                    padding: 4px 10px;
                    border-radius: 6px;
                    margin-bottom: 8px;
                    display: inline-block;
                    letter-spacing: 0.5px;
                }
                .anomaly-card-body {
                    background: #fff5f5 !important;
                    border-top: 3px solid #c0392b;
                }
            </style>

            <!-- Modal -->
            <div id="imageModal" class="modal">
                <span class="close" id="closeBtn">&times;</span>
                <div class="modal-wrapper" id="modalWrapper">
                    <img class="modal-content" id="modalImg" src="" alt="detection"/>
                </div>
                <div class="zoom-controls">
                    <button class="zoom-btn" id="zoomOut">−</button>
                    <div class="zoom-label" id="zoomLabel">100%</div>
                    <button class="zoom-btn" id="zoomIn">+</button>
                    <button class="zoom-btn" id="zoomReset">Reset</button>
                </div>
            </div>
            """

            # ── EAGER PRELOAD HINTS ───────────────────────────────────────────
            preload_tags = ""
            for card in eager_cards:
                if card["thumb"]:
                    preload_tags += f'<link rel="preload" as="image" href="{card["thumb"]}">\n'

            gallery_html += preload_tags

            # ── Open grid ─────────────────────────────────────────────────────
            gallery_html += "<div class='gallery-container'>\n"

            for card in eager_cards:
                gidx       = card["global_idx"]
                idx        = card["idx"]
                label      = card["label"]
                ctype      = card["type"]
                thumb      = card["thumb"]
                full       = card["full"]
                labels_raw = card["labels_raw"]

                # ── Per-object count chips ────────────────────────────────────
                obj_counts     = Counter(labels_raw)
                total_obj      = len(labels_raw)
                chips_html     = ""
                has_anomaly = any("ANOMALY" in lbl for lbl in labels_raw)
                for obj_name, obj_count in obj_counts.items():
                    if "ANOMALY" in obj_name:
                        chips_html += f"<span class='count-chip anomaly-chip'>🚨 {obj_name}: {obj_count}</span>"
                    else:
                        chips_html += f"<span class='count-chip'>🏷️ {obj_name}: {obj_count}</span>"

                anomaly_banner = "<div class='anomaly-banner'>🚨 ANOMALY DETECTED</div>" if has_anomaly else ""
                card_body_class = "anomaly-card-body" if has_anomaly else ""

                card_body_html = f"""
                <div class='card-body {card_body_class}'>
                    {anomaly_banner}
                    <span class='card-label'>{label}</span>
                    <div class='card-counts'>{chips_html}</div>
                    <div class='count-total'>🔢 Total objects in frame: <b>{total_obj}</b></div>
                </div>
                """

                if ctype == "cloudinary":
                    gallery_html += f"""
                    <div class='image-card'>
                        <div class='img-wrap' onclick="openModal('{full}')">
                            <img
                                src='{thumb}'
                                alt='{label}'
                                onerror="this.style.display='none';"
                            />
                            <div class='image-number'>#{gidx}</div>
                            <div class='badge-cdn'>⚡ CDN</div>
                        </div>
                        {card_body_html}
                    </div>
                    """

                elif ctype == "legacy":
                    gallery_html += f"""
                    <div class='image-card'>
                        <div class='img-wrap' onclick="openModal('{full}')">
                            <img
                                src='{thumb}'
                                alt='{label}'
                                style='object-fit:contain;'
                            />
                            <div class='image-number'>#{gidx}</div>
                            <div class='badge-legacy'>⚠️ Legacy</div>
                        </div>
                        {card_body_html}
                    </div>
                    """

                else:  # empty
                    gallery_html += f"""
                    <div class='image-card'>
                        <div class='img-wrap'>
                            <div style='position:absolute;inset:0;display:flex;
                                        align-items:center;justify-content:center;
                                        color:#bbb;font-size:14px;'>
                                No Image
                            </div>
                            <div class='image-number'>#{gidx}</div>
                        </div>
                        {card_body_html}
                    </div>
                    """

            gallery_html += """
            </div>

            <script>
                var scale = 1, translateX = 0, translateY = 0;
                var isDragging = false, startX, startY, lastTouchDist = null;

                var modal     = document.getElementById('imageModal');
                var img       = document.getElementById('modalImg');
                var zoomLabel = document.getElementById('zoomLabel');

                function openModal(src) {
                    img.src = src;
                    modal.classList.add('open');
                    resetZoom();
                }

                function closeModal() {
                    modal.classList.remove('open');
                    img.src = '';
                    resetZoom();
                }

                function resetZoom() {
                    scale = 1; translateX = 0; translateY = 0;
                    applyTransform();
                }

                function applyTransform() {
                    img.style.transform =
                        'translate(' + translateX + 'px,' + translateY + 'px) scale(' + scale + ')';
                    zoomLabel.textContent = Math.round(scale * 100) + '%';
                }

                function clampTranslate() {
                    var maxX = Math.max(0, (scale - 1) * img.offsetWidth  / 2);
                    var maxY = Math.max(0, (scale - 1) * img.offsetHeight / 2);
                    translateX = Math.min(Math.max(translateX, -maxX), maxX);
                    translateY = Math.min(Math.max(translateY, -maxY), maxY);
                }

                document.getElementById('zoomIn').onclick    = function(){ scale=Math.min(scale+0.25,5); clampTranslate(); applyTransform(); };
                document.getElementById('zoomOut').onclick   = function(){ scale=Math.max(scale-0.25,0.5); clampTranslate(); applyTransform(); };
                document.getElementById('zoomReset').onclick = resetZoom;
                document.getElementById('closeBtn').onclick  = closeModal;

                document.getElementById('modalWrapper').onclick = function(e){
                    if (e.target === this) closeModal();
                };

                img.addEventListener('wheel', function(e){
                    e.preventDefault();
                    scale = Math.min(Math.max(scale + (e.deltaY > 0 ? -0.15 : 0.15), 0.5), 5);
                    clampTranslate(); applyTransform();
                });

                img.addEventListener('mousedown', function(e){
                    e.preventDefault(); isDragging = true;
                    startX = e.clientX; startY = e.clientY;
                    img.classList.add('grabbing');
                });
                document.addEventListener('mousemove', function(e){
                    if (!isDragging) return;
                    translateX += e.clientX - startX;
                    translateY += e.clientY - startY;
                    startX = e.clientX; startY = e.clientY;
                    clampTranslate(); applyTransform();
                });
                document.addEventListener('mouseup', function(){
                    isDragging = false; img.classList.remove('grabbing');
                });

                img.addEventListener('touchstart', function(e){
                    if (e.touches.length === 2)
                        lastTouchDist = Math.hypot(
                            e.touches[0].clientX - e.touches[1].clientX,
                            e.touches[0].clientY - e.touches[1].clientY);
                });
                img.addEventListener('touchmove', function(e){
                    e.preventDefault();
                    if (e.touches.length === 2) {
                        var dist = Math.hypot(
                            e.touches[0].clientX - e.touches[1].clientX,
                            e.touches[0].clientY - e.touches[1].clientY);
                        if (lastTouchDist) {
                            scale = Math.min(Math.max(scale * (dist / lastTouchDist), 0.5), 5);
                            clampTranslate(); applyTransform();
                        }
                        lastTouchDist = dist;
                    }
                }, { passive: false });
                img.addEventListener('touchend', function(){ lastTouchDist = null; });

                document.addEventListener('keydown', function(e){
                    if (!modal.classList.contains('open')) return;
                    if (e.key === 'Escape') closeModal();
                    if (e.key === '+' || e.key === '='){ scale=Math.min(scale+0.25,5); clampTranslate(); applyTransform(); }
                    if (e.key === '-'){ scale=Math.max(scale-0.25,0.5); clampTranslate(); applyTransform(); }
                    if (e.key === '0') resetZoom();
                });
            </script>
            """

            st.components.v1.html(gallery_html, height=400, scrolling=True)

            # ── Pagination controls ───────────────────────────────────────────
            st.markdown("---")
            pg_col1, pg_col2, pg_col3 = st.columns([1, 2, 1])

            with pg_col1:
                if st.button("◀ Previous", disabled=st.session_state.detection_page <= 1):
                    st.session_state.detection_page -= 1
                    st.rerun()

            with pg_col2:
                st.markdown(
                    f"<p style='text-align:center;padding-top:8px;'>Page "
                    f"<b>{st.session_state.detection_page}</b> of <b>{total_pages}</b> "
                    f"({total} total)</p>",
                    unsafe_allow_html=True
                )

            with pg_col3:
                if st.button("Next ▶", disabled=st.session_state.detection_page >= total_pages):
                    st.session_state.detection_page += 1
                    st.rerun()
    # ==================== TAB 2: Mission Planner (NEW VERSION) ====================
    
    with tab2:
        
        st.header("Mission Planner — Live Tracking + Mission Planning")

        st.markdown("### 🎯 Drone Range Settings")
        col_range, col_speed = st.columns([1, 1])
        with col_range:
            selected_range = st.selectbox(
                "Select Drone Range:",
                options=[1, 2, 4, 5, 8, 10, 12],
                index=3,
                format_func=lambda x: f"{x} km",
                key="drone_range_selector"
            )
        with col_speed:
            drone_speed = st.selectbox(
                "Drone Speed:",
                options=[10, 15, 20, 25, 30],
                index=1,
                format_func=lambda x: f"{x} m/s",
                key="drone_speed_selector"
            )
        st.markdown("---")

        csv_waypoints = []
        if mission_csv:
            try:
                dfm = pd.read_csv(mission_csv)
                if {"lat", "lon"}.issubset(dfm.columns):
                    for i, r in dfm.iterrows():
                        csv_waypoints.append({"name": str(r.get("name", f"pt{i+1}")), "lat": float(r["lat"]), "lon": float(r["lon"])})
                elif {"latitude", "longitude"}.issubset(dfm.columns):
                    for i, r in dfm.iterrows():
                        csv_waypoints.append({"name": str(r.get("name", f"pt{i+1}")), "lat": float(r["latitude"]), "lon": float(r["longitude"])})
                else:
                    st.sidebar.error("CSV must have columns (name,lat,lon) or (name,latitude,longitude)")
            except Exception as e:
                st.sidebar.error(f"CSV parse error: {e}")

        initial_detections_tab2, _ = fetch_detections()
        mission_points_json = json.dumps(csv_waypoints)
        detections_json = json.dumps(initial_detections_tab2)

        firebase_api_key = st.secrets.get("FIREBASE_API_KEY", "")
        firebase_db_url  = st.secrets.get("FIREBASE_DATABASE_URL", "")

        mission_html = f"""
        <!doctype html>
        <html>
        <head>
        <meta charset="utf-8"/>
        <meta name="viewport" content="width=device-width,initial-scale=1" />
        <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
        <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
        <style>
            body{{margin:0;padding:0;font-family:Arial,Helvetica,sans-serif;background:transparent;color:white;}}
            #map{{height:100vh;border-radius:0;margin:0;}}
            .controls{{position:absolute;top:10px;left:50%;transform:translateX(-50%);z-index:1001;background:rgba(255,255,255,0.5);padding:6px 10px;border-radius:8px;display:flex;flex-wrap:wrap;gap:4px;justify-content:center;max-width:95vw;}}
            .controls button{{margin:2px;padding:6px 8px;border-radius:6px;border:none;cursor:pointer;font-weight:700;font-size:12px;color:white;background:#1976d2;}}
            .controls button.warn{{background:#d32f2f;}}
            .controls button.success{{background:#4caf50;}}
            .controls label{{display:flex;align-items:center;gap:4px;color:black;font-weight:600;font-size:12px;}}
            #status{{font-size:11px;color:black;width:100%;text-align:center;}}
            .panel{{position:absolute;right:10px;top:10px;z-index:1001;background:rgba(255,255,255,0.5);color:black;padding:12px;border-radius:8px;width:300px;max-height:70vh;overflow-y:auto;}}
            .small{{font-size:12px;color:black;}}
            .wp-item{{padding:8px;margin:4px 0;border-radius:6px;background:rgba(200,200,200,0.5);backdrop-filter:blur(4px);border:1px solid rgba(0,0,0,0.1);cursor:move;}}
            .wp-item.dragging{{opacity:0.5;}}
            .wp-item.out-of-range{{background:rgba(255,0,0,0.15);border:1px solid #d32f2f;}}
            .stats-box{{background:rgba(25,118,210,0.1);backdrop-filter:blur(6px);padding:8px;margin:8px 0;border-radius:6px;border-left:4px solid #1976d2;}}
            .warning-box{{background:rgba(211,47,47,0.1);backdrop-filter:blur(6px);padding:8px;margin:8px 0;border-radius:6px;border-left:4px solid #d32f2f;color:#d32f2f;font-weight:600;}}
            .settings-panel{{position:absolute;top:60px;left:50%;transform:translateX(-50%);z-index:1002;background:white;color:#222;border-radius:10px;padding:16px 20px;box-shadow:0 4px 20px rgba(0,0,0,0.25);width:360px;max-width:95vw;display:none;}}
            .settings-panel.open{{display:block;}}
            .settings-panel h4{{margin:0 0 12px 0;color:#1976d2;font-size:15px;}}
            .settings-row{{display:flex;align-items:center;justify-content:space-between;margin-bottom:10px;gap:8px;}}
            .settings-row label{{font-size:13px;font-weight:600;color:#444;white-space:nowrap;}}
            .settings-row select{{flex:1;padding:6px 8px;border-radius:6px;border:1.5px solid #bbb;font-size:13px;outline:none;}}
            .settings-apply{{width:100%;padding:8px;background:#1976d2;color:white;border:none;border-radius:7px;cursor:pointer;font-weight:700;font-size:13px;margin-top:4px;}}
            .settings-apply:hover{{background:#1256a0;}}
            .settings-info{{font-size:11px;color:#888;margin-top:8px;text-align:center;}}
            .delete-mission-box{{background:rgba(211,47,47,0.08);border:1.5px solid #d32f2f;border-radius:8px;padding:10px 12px;margin-top:10px;display:none;}}
            .delete-mission-box.visible{{display:block;}}
            .btn-delete-mission{{width:100%;padding:8px;background:#d32f2f;color:white;border:none;border-radius:7px;cursor:pointer;font-weight:700;font-size:13px;margin-top:6px;}}
            .btn-delete-mission:hover{{background:#b71c1c;}}
            .mission-status-box{{background:rgba(25,118,210,0.08);border:1.5px solid #1976d2;border-radius:8px;padding:10px 12px;margin-top:10px;display:none;}}
            .mission-status-box.visible{{display:block;}}
            .status-update-btn{{width:100%;padding:7px;border:none;border-radius:7px;cursor:pointer;font-weight:700;font-size:12px;margin-top:5px;color:white;}}
            .dialog-overlay{{display:none;position:absolute;top:0;left:0;width:100%;min-height:100%;background:rgba(0,0,0,0.6);z-index:9999;align-items:flex-start;justify-content:center;overflow-y:auto;padding:16px 8px;box-sizing:border-box;}}
            .dialog-overlay.open{{display:flex;}}
            .dialog-box{{background:#fff;color:#222;border-radius:14px;padding:16px 18px;width:480px;max-width:95vw;max-height:80vh;overflow-y:auto;box-shadow:0 8px 40px rgba(0,0,0,0.3);margin:auto;display:flex;flex-direction:column;}}
            .dialog-box h3{{margin:0 0 18px 0;color:#1976d2;font-size:20px;}}
            .dialog-field{{margin-bottom:14px;}}
            .dialog-field label{{display:block;font-weight:600;font-size:13px;margin-bottom:5px;color:#444;}}
            .dialog-field input,.dialog-field select{{width:100%;padding:8px 10px;border-radius:7px;border:1.5px solid #bbb;font-size:14px;box-sizing:border-box;outline:none;transition:border 0.2s;}}
            .dialog-field input:focus,.dialog-field select:focus{{border-color:#1976d2;}}
            .dialog-field input[readonly]{{background:#f0f7ff;border-color:#90caf9;color:#555;cursor:default;}}
            .dialog-section-title{{font-size:13px;font-weight:700;color:#1976d2;padding:8px 0 4px 0;border-bottom:1px solid #e0e0e0;margin-bottom:10px;}}
            .dialog-two-col{{display:grid;grid-template-columns:1fr 1fr;gap:12px;}}
            .dialog-actions{{display:flex;gap:10px;margin-top:auto;justify-content:flex-end;flex-wrap:wrap;padding-top:12px;border-top:1px solid #eee;}}
            .dialog-actions button{{padding:9px 22px;border-radius:8px;border:none;cursor:pointer;font-weight:700;font-size:14px;}}
            .btn-save{{background:#1976d2;color:white;}}
            .btn-save:hover{{background:#1256a0;}}
            .btn-cancel{{background:#eee;color:#444;}}
            .btn-cancel:hover{{background:#ddd;}}
            .dialog-success{{display:none;color:#155724;background:#d4edda;padding:10px;border-radius:7px;margin-top:10px;text-align:center;font-weight:600;}}
            .auto-calc-hint{{font-size:11px;color:#888;margin-top:3px;font-style:italic;}}
            .status-dialog-overlay{{display:none;position:absolute;top:0;left:0;width:100%;min-height:100%;background:rgba(0,0,0,0.6);z-index:10000;justify-content:center;overflow-y:auto;padding:16px 8px;box-sizing:border-box;}}
            .status-dialog-overlay.open{{display:flex;}}
            .status-dialog-box{{background:#fff;color:#222;border-radius:14px;padding:16px 18px;width:460px;max-width:95vw;max-height:80vh;overflow-y:auto;box-shadow:0 8px 40px rgba(0,0,0,0.3);margin:8px auto;display:block;}}
            .status-dialog-box h3{{margin:0 0 6px 0;color:#1976d2;font-size:18px;}}
            .status-dialog-box p{{font-size:13px;color:#666;margin:0 0 14px 0;}}
            .phase-section{{background:#f8f9fa;border-radius:10px;padding:14px 16px;margin-bottom:14px;border:1.5px solid #e0e0e0;display:block;width:100%;box-sizing:border-box;}}
            .phase-section.active-phase{{border-color:#1976d2;background:#f0f7ff;}}
            .phase-title{{font-size:14px;font-weight:700;color:#333;margin-bottom:10px;display:flex;align-items:center;gap:6px;}}
            .status-option{{display:flex;align-items:center;gap:10px;padding:10px 12px;border-radius:8px;border:2px solid #e0e0e0;margin-bottom:8px;cursor:pointer;transition:all 0.2s;width:100%;box-sizing:border-box;position:relative;z-index:1;}}
            .status-option:hover{{border-color:#1976d2;background:#f0f7ff;}}
            .status-option.sel-grey{{border-color:#9e9e9e;background:#f5f5f5;}}
            .status-option.sel-blue{{border-color:#1976d2;background:#e3f2fd;}}
            .status-option.sel-orange{{border-color:#ff9800;background:#fff8e1;}}
            .status-option.sel-green{{border-color:#4caf50;background:#f1f8e9;}}
            .status-dot{{width:12px;height:12px;border-radius:50%;flex-shrink:0;}}
            .status-option-text b{{font-size:13px;}}
            .status-option-text small{{display:block;color:#777;font-size:11px;}}
            .duration-field{{margin:8px 0 0 0;padding:10px;background:#fff;border-radius:8px;border:1px solid #e0e0e0;}}
            .duration-field label{{font-size:12px;font-weight:600;color:#444;display:block;margin-bottom:5px;}}
            .duration-field input{{width:100%;padding:7px 10px;border-radius:6px;border:1.5px solid #bbb;font-size:13px;box-sizing:border-box;outline:none;}}
            .duration-field input:focus{{border-color:#1976d2;}}
            .duration-auto-hint{{font-size:11px;color:#1976d2;margin-top:4px;font-style:italic;}}
            .locked-notice{{background:#fff3e0;border:1px solid #ffb74d;border-radius:7px;padding:8px 12px;font-size:12px;color:#e65100;font-weight:600;}}
            .btn-status-save{{background:#1976d2;color:white;padding:10px 28px;border:none;border-radius:8px;cursor:pointer;font-weight:700;font-size:14px;}}
            .btn-status-cancel{{background:#eee;color:#444;padding:10px 20px;border:none;border-radius:8px;cursor:pointer;font-weight:700;font-size:14px;}}
            .status-msg{{display:none;padding:8px;border-radius:7px;margin-top:8px;text-align:center;font-weight:600;font-size:13px;}}
            @media(max-width:640px){{
                #map{{height:55vh;}}
                .controls{{top:6px;padding:4px 6px;background:transparent;flex-direction:row;flex-wrap:nowrap;overflow-x:auto;gap:4px;left:37px;transform:none;width:100%;max-width:100%;border-radius:0;justify-content:flex-start;}}
                .controls button{{padding:5px 7px;font-size:11px;white-space:nowrap;flex-shrink:0;}}
                .controls label{{white-space:nowrap;flex-shrink:0;}}
                .panel{{position:fixed;bottom:0;left:0;right:0;top:auto;width:100%;max-height:42vh;border-radius:14px 14px 0 0;box-shadow:0 -4px 16px rgba(0,0,0,0.18);overflow-y:auto;padding:10px 14px;box-sizing:border-box;}}
                .panel::before{{content:'';display:block;width:36px;height:4px;background:#ccc;border-radius:2px;margin:0 auto 10px;}}
                .settings-panel{{top:55px;}}
                .dialog-overlay{{padding:8px !important;}}
                .dialog-box{{width:100% !important;max-width:100% !important;max-height:75vh !important;overflow-y:auto !important;border-radius:10px !important;padding:14px !important;margin:0 !important;display:flex !important;flex-direction:column !important;}}
                .dialog-actions button{{padding:10px 16px !important;font-size:15px !important;min-height:44px !important;}}
                .btn-save{{flex:1 !important;}}
                .btn-cancel{{flex:1 !important;}}
                .dialog-field input,.dialog-field select{{font-size:16px !important;padding:10px !important;min-height:44px !important;}}
                .dialog-section-title{{font-size:12px !important;padding:6px 0 3px 0 !important;}}
                .dialog-two-col{{grid-template-columns:1fr !important;}}
                .status-dialog-overlay{{padding:8px !important;}}
                .status-dialog-box{{width:100% !important;max-width:100% !important;max-height:75vh !important;overflow-y:auto !important;border-radius:10px !important;padding:14px !important;margin:0 !important;display:flex !important;flex-direction:column !important;}}


            }}
            @media(min-width:641px) and (max-width:1024px){{
                #map{{height:94vh;}}
                .panel{{width:260px;}}
                
            }}
            
        </style>
        </head>
        <body>
        <div id="map"></div>
        <div class="controls">
            <button id="locate">📍 Locate Me</button>
            <button id="start">🔴 Start Tracking</button>
            <button id="stop" class="warn">⏹ Stop Tracking</button>
            <button id="add_clicked">➕ Add Clicked as Waypoint</button>
            <button id="gen" class="success">🧭 Generate Mission</button>
            <button id="optimize" class="success">🎯 Optimize Route</button>
            <button id="settings_btn" style="background:#7b1fa2;">⚙️ Range & Speed</button>
            <button id="clear" class="warn">🗑 Clear Mission</button>
            <label><input id="sat" type="checkbox"> Satellite View</label>
            <div id="status" class="small" style="margin-top:6px;"></div>
        </div>

        <!-- Settings Panel -->
        <div class="settings-panel" id="settingsPanel">
            <h4>⚙️ Drone Range & Speed Settings</h4>
            <div class="settings-row">
                <label>Drone Range:</label>
                <select id="live_range">
                    <option value="1000">1 km</option>
                    <option value="2000">2 km</option>
                    <option value="4000">4 km</option>
                    <option value="5000" selected>5 km</option>
                    <option value="8000">8 km</option>
                    <option value="10000">10 km</option>
                    <option value="12000">12 km</option>
                </select>
            </div>
            <div class="settings-row">
                <label>Drone Speed:</label>
                <select id="live_speed">
                    <option value="10">10 m/s</option>
                    <option value="15" selected>15 m/s</option>
                    <option value="20">20 m/s</option>
                    <option value="25">25 m/s</option>
                    <option value="30">30 m/s</option>
                </select>
            </div>
            <button class="settings-apply" id="apply_settings">✅ Apply & Update Map</button>
            <div class="settings-info" id="settings_info">Current: Range 5 km | Speed 15 m/s</div>
        </div>

        <div class="panel">
            <h3 style="margin:0 0 6px 0;">Mission Waypoints</h3>
            <div id="mission_stats" class="stats-box"></div>
            <div id="range_warning"></div>
            <div id="wp_list" class="small"></div>
            <div style="margin-top:8px;"><b>Clicked:</b> <span id="clicked_info">None</span></div>
            <div style="margin-top:8px;"><b>Live Location:</b> <span id="live_info">No data</span></div>
            <div style="margin-top:8px;"><small>Click map to add waypoint. Drag waypoints in list to reorder. Markers are draggable on map too!</small></div>
            <div class="delete-mission-box" id="deleteMissionBox">
                <div style="font-size:12px;font-weight:700;color:#d32f2f;">🗑️ Last Saved Mission</div>
                <div style="font-size:11px;color:#555;margin:3px 0;" id="saved_mission_label">—</div>
                <button class="btn-delete-mission" id="delete_mission_btn">🗑️ Delete This Mission</button>
            </div>
            <div class="mission-status-box" id="missionStatusBox">
                <div style="font-size:12px;font-weight:700;color:#1976d2;">📋 Update Mission Status</div>
                <div style="font-size:11px;color:#555;margin:3px 0;" id="current_status_label">Status: Pending</div>
                <button class="status-update-btn" id="open_status_dialog_btn" style="background:#1976d2;">🔄 Change Status</button>
            </div>
        </div>

        <!-- Mission Save Dialog -->
        <div class="dialog-overlay" id="missionDialog">
            <div class="dialog-box">
                <h3>🧭 Save Mission Details</h3>
                <div class="dialog-field">
                    <label>Operator Name</label>
                    <input type="text" id="dlg_operator" placeholder="Enter operator name..." />
                </div>

                <div class="dialog-section-title">🚁 Drone Flight Settings</div>
                <div class="dialog-two-col">
                    <div class="dialog-field">
                        <label>Drone Range</label>
                        <select id="dlg_range">
                            <option value="1000">1 km</option>
                            <option value="2000">2 km</option>
                            <option value="4000">4 km</option>
                            <option value="5000" selected>5 km</option>
                            <option value="8000">8 km</option>
                            <option value="10000">10 km</option>
                            <option value="12000">12 km</option>
                        </select>
                    </div>
                    <div class="dialog-field">
                        <label>Drone Speed</label>
                        <select id="dlg_speed">
                            <option value="10">10 m/s</option>
                            <option value="15" selected>15 m/s</option>
                            <option value="20">20 m/s</option>
                            <option value="25">25 m/s</option>
                            <option value="30">30 m/s</option>
                        </select>
                    </div>
                </div>
                <div class="dialog-field">
                    <label>🕐 Estimated Drone Flight Duration (minutes)</label>
                    <input type="number" id="dlg_drone_duration" placeholder="Auto-calculated from distance & speed" min="1" max="999" />
                    <div class="auto-calc-hint" id="drone_calc_hint"></div>
                </div>

                <div class="dialog-section-title">🗑️ Trash Collection Settings</div>
                <div class="dialog-field">
                    <label>Trash Team Speed (km/h)</label>
                    <select id="dlg_trash_speed">
                        <option value="2">2 km/h (Very Slow — heavy load)</option>
                        <option value="3" selected>3 km/h (Slow — normal collection)</option>
                        <option value="4">4 km/h (Moderate)</option>
                        <option value="5">5 km/h (Fast)</option>
                        <option value="6">6 km/h (Very Fast)</option>
                    </select>
                </div>
                <div class="dialog-field">
                    <label>🕐 Estimated Trash Collection Duration (minutes)</label>
                    <input type="number" id="dlg_trash_duration" placeholder="Auto-calculated from distance & speed" min="1" max="999" />
                    <div class="auto-calc-hint" id="trash_calc_hint"></div>
                </div>

                <div class="dialog-section-title">📍 Location</div>
                <div class="dialog-field">
                    <label>Present Location (auto-fetched)</label>
                    <input type="text" id="dlg_location" placeholder="Fetching location..." readonly style="background:#f5f5f5;"/>
                </div>
                <div class="dialog-field">
                    <label>Select Area <span style="font-size:11px;color:#888;">(optional — auto-location used if not selected)</span></label>
                    <select id="dlg_area">
                        <option value="">-- Use Auto-fetched Location --</option>
                        <optgroup label="━━ Karachi Central ━━">
                            <option>Saddar, Karachi</option>
                            <option>Garden, Karachi</option>
                            <option>Ranchore Line, Karachi</option>
                            <option>Soldier Bazaar, Karachi</option>
                            <option>Jamshed Town, Karachi</option>
                        </optgroup>
                        <optgroup label="━━ Karachi East ━━">
                            <option>Gulshan-e-Iqbal, Karachi</option>
                            <option>Gulistan-e-Johar, Karachi</option>
                            <option>PECHS, Karachi</option>
                            <option>Bahadurabad, Karachi</option>
                            <option>Nazimabad, Karachi</option>
                            <option>North Nazimabad, Karachi</option>
                            <option>Federal B Area, Karachi</option>
                            <option>Buffer Zone, Karachi</option>
                            <option>New Karachi, Karachi</option>
                            <option>Liaquatabad, Karachi</option>
                        </optgroup>
                        <optgroup label="━━ Karachi South ━━">
                            <option>Clifton, Karachi</option>
                            <option>Defence (DHA), Karachi</option>
                            <option>Bath Island, Karachi</option>
                            <option>Boat Basin, Karachi</option>
                            <option>Kemari, Karachi</option>
                            <option>Lyari, Karachi</option>
                            <option>Keamari, Karachi</option>
                        </optgroup>
                        <optgroup label="━━ Karachi West ━━">
                            <option>Orangi Town, Karachi</option>
                            <option>Site Area, Karachi</option>
                            <option>Baldia Town, Karachi</option>
                            <option>Mominabad, Karachi</option>
                            <option>Manghopir, Karachi</option>
                        </optgroup>
                        <optgroup label="━━ Karachi Malir / East Outskirts ━━">
                            <option>Malir, Karachi</option>
                            <option>Landhi, Karachi</option>
                            <option>Korangi, Karachi</option>
                            <option>Shah Faisal Colony, Karachi</option>
                            <option>Model Colony, Karachi</option>
                            <option>Bin Qasim Town, Karachi</option>
                        </optgroup>
                        <optgroup label="━━ Other Areas ━━">
                            <option value="__other__">Other (use auto-fetched location)</option>
                        </optgroup>
                    </select>
                </div>

                <div id="dlg_delete_section" style="display:none;background:#fff5f5;border:1.5px solid #d32f2f;border-radius:8px;padding:10px 12px;margin-top:4px;">
                    <div style="font-size:12px;font-weight:700;color:#d32f2f;">🗑️ Previously Saved Mission</div>
                    <div style="font-size:11px;color:#555;margin:3px 0;" id="dlg_saved_label">—</div>
                    <button type="button" id="dlg_delete_btn" style="width:100%;padding:7px;background:#d32f2f;color:white;border:none;border-radius:7px;cursor:pointer;font-weight:700;font-size:13px;margin-top:6px;">🗑️ Delete This Mission</button>
                </div>

                <div id="dlg_success" class="dialog-success">✅ Mission saved successfully!</div>
                <div class="dialog-actions">
                    <button class="btn-cancel" id="dlg_cancel">Cancel</button>
                    <button class="btn-save" id="dlg_save">💾 Save Mission</button>
                </div>
            </div>
        </div>

        <!-- Status Update Dialog -->
        <div class="status-dialog-overlay" id="statusDialog">
            <div class="status-dialog-box">
                <h3>📋 Update Mission Status</h3>
                <p>Update the current phase of the mission. Trash collection phase unlocks only after drone flight is completed.</p>

                <!-- Phase 1: Drone Flight -->
                <div class="phase-section" id="phase1_section">
                    <div class="phase-title">🚁 Phase 1 — Drone Flight</div>
                    <div class="status-option" id="opt_pending"      onclick="selectDroneStatus('Pending')">
                        <div class="status-dot" style="background:#9e9e9e;"></div>
                        <div class="status-option-text"><b>⏳ Pending</b><small>Not started yet.</small></div>
                    </div>
                    <div class="status-option" id="opt_drone_flight" onclick="selectDroneStatus('Drone Flight')">
                        <div class="status-dot" style="background:#1976d2;"></div>
                        <div class="status-option-text"><b>🚁 Drone Flight</b><small>Drone is flying and detecting trash.</small></div>
                    </div>
                    <div class="status-option" id="opt_drone_done"   onclick="selectDroneStatus('Drone Completed')">
                        <div class="status-dot" style="background:#4caf50;"></div>
                        <div class="status-option-text"><b>✅ Drone Completed</b><small>Detection flight finished.</small></div>
                    </div>
                    <div class="duration-field" id="drone_dur_field" style="display:none;">
                        <label>⏱️ Estimated Drone Flight Duration (minutes)</label>
                        <input type="number" id="status_drone_duration" placeholder="e.g. 30" min="1" max="999"/>
                        <div class="duration-auto-hint" id="drone_status_hint"></div>
                    </div>
                </div>

                <!-- Phase 2: Trash Collection -->
                <div class="phase-section" id="phase2_section">
                    <div class="phase-title">🗑️ Phase 2 — Trash Collection</div>
                    <div id="phase2_locked" class="locked-notice" style="display:none;">
                        🔒 Complete drone flight first to unlock trash collection.
                    </div>
                    <div id="phase2_options">
                        <div class="status-option" id="opt_trash_progress" onclick="selectTrashStatus('Trash Collection In Progress')">
                            <div class="status-dot" style="background:#ff9800;"></div>
                            <div class="status-option-text"><b>🗑️ Trash Collection In Progress</b><small>Ground team is collecting trash.</small></div>
                        </div>
                        <div class="status-option" id="opt_trash_done" onclick="selectTrashStatus('Completed')">
                            <div class="status-dot" style="background:#4caf50;"></div>
                            <div class="status-option-text"><b>✅ Completed</b><small>All trash collected. Mission done.</small></div>
                        </div>
                        <div class="duration-field" id="trash_dur_field" style="display:none;">
                            <label>⏱️ Estimated Trash Collection Duration (minutes)</label>
                            <input type="number" id="status_trash_duration" placeholder="e.g. 45" min="1" max="999"/>
                            <div class="duration-auto-hint" id="trash_status_hint"></div>
                        </div>
                    </div>
                </div>

                <div class="status-msg" id="status_dialog_msg"></div>
                <div style="display:flex;gap:10px;margin-top:18px;justify-content:flex-end;">
                    <button class="btn-status-cancel" id="status_dialog_cancel">Cancel</button>
                    <button class="btn-status-save"   id="status_dialog_save">💾 Save Status</button>
                </div>
            </div>
        </div>

        <script>
        const CSV_POINTS        = {mission_points_json};
        const DETECTIONS        = {detections_json};
        const LOCATION_ENDPOINT = "{LOCATION_ENDPOINT}";
        const FIREBASE_DB_URL   = "{firebase_db_url}";

        let DRONE_RANGE_METERS = {selected_range * 1000};
        let AVERAGE_SPEED_MPS  = {drone_speed};

        const map = L.map('map', {{preferCanvas:true}}).setView([24.8607,67.0011], 14);
        const osm = L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{attribution:'© OpenStreetMap contributors'}});
        osm.addTo(map);
        const esri = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{{z}}/{{y}}/{{x}}');

        const wpLayer=L.layerGroup().addTo(map),routeLayer=L.layerGroup().addTo(map);
        const clickLayer=L.layerGroup().addTo(map),detectionsLayer=L.layerGroup().addTo(map);
        const liveLayer=L.layerGroup().addTo(map),rangeLayer=L.layerGroup().addTo(map);

        let waypoints=[],clicked=null,clickedMarker=null,watchId=null;
        let liveMarker=null,livePathCoords=[],livePath=L.polyline([],{{color:'red',weight:3}}).addTo(map);
        let totalDistance=0,totalTime=0,draggedIndex=null;
        let currentLat=null,currentLon=null,currentLocationName='Unknown';
        let lastSavedMissionKey=null,lastSavedMissionLabel='';
        let currentMissionStatus='Pending';
        let selectedDroneStatus='Pending', selectedTrashStatus=null;
        let statusPollInterval=null;

        // ── Saved duration cache (set when mission is saved) ────────────────────
        let savedDroneDurationMins = null;
        let savedTrashDurationMins = null;

        // ── Auto-calculate duration helpers ────────────────────────────────────
        function recalcDroneDuration() {{
            if (totalDistance > 0) {{
                const spd = parseInt(document.getElementById('dlg_speed').value) || AVERAGE_SPEED_MPS;
                const mins = Math.ceil((totalDistance / spd) / 60);
                document.getElementById('dlg_drone_duration').value = mins;
                document.getElementById('drone_calc_hint').innerText =
                    '⚡ Auto-calculated: ' + (totalDistance/1000).toFixed(2) + ' km ÷ ' + spd + ' m/s ≈ ' + mins + ' min';
            }}
        }}

        function recalcTrashDuration() {{
            if (totalDistance > 0) {{
                const speedKmh = parseFloat(document.getElementById('dlg_trash_speed').value) || 3;
                const speedMs  = speedKmh / 3.6;
                const mins = Math.ceil((totalDistance / speedMs) / 60);
                document.getElementById('dlg_trash_duration').value = mins;
                document.getElementById('trash_calc_hint').innerText =
                    '⚡ Auto-calculated: ' + (totalDistance/1000).toFixed(2) + ' km ÷ ' + speedKmh + ' km/h ≈ ' + mins + ' min';
            }}
        }}

        document.getElementById('dlg_speed').onchange = function() {{
            recalcDroneDuration();
        }};

        document.getElementById('dlg_trash_speed').onchange = function() {{
            recalcTrashDuration();
        }};

        // ── Settings Panel ──────────────────────────────────────────────────────
        document.getElementById('settings_btn').onclick=function(e){{
            e.stopPropagation();
            document.getElementById('settingsPanel').classList.toggle('open');
        }};
        document.addEventListener('click',function(e){{
            const panel=document.getElementById('settingsPanel');
            if(!panel.contains(e.target)&&e.target.id!=='settings_btn')
                panel.classList.remove('open');
        }});
        document.getElementById('apply_settings').onclick=function(){{
            const newRange=parseInt(document.getElementById('live_range').value);
            const newSpeed=parseInt(document.getElementById('live_speed').value);
            DRONE_RANGE_METERS=newRange; AVERAGE_SPEED_MPS=newSpeed;
            document.getElementById('dlg_range').value=String(newRange);
            document.getElementById('dlg_speed').value=String(newSpeed);
            document.getElementById('settings_info').innerText='Current: Range '+(newRange/1000)+' km | Speed '+newSpeed+' m/s';
            let start;
            if(liveMarker){{const p=liveMarker.getLatLng();start=[p.lat,p.lng];}}
            else if(waypoints.length>0){{start=[waypoints[0].lat,waypoints[0].lon];}}
            if(start) checkRange(start[0],start[1]);
            if(waypoints.length>0) drawMission();
            document.getElementById('settingsPanel').classList.remove('open');
            document.getElementById('status').innerText='✅ Updated: Range '+(newRange/1000)+' km | Speed '+newSpeed+' m/s';
            setTimeout(()=>document.getElementById('status').innerText='',3000);
        }};

        // ── Status dialog helpers ───────────────────────────────────────────────
        function clearDroneSelections(){{
            ['opt_pending','opt_drone_flight','opt_drone_done'].forEach(id=>{{
                document.getElementById(id).className='status-option';
            }});
        }}
        function clearTrashSelections(){{
            ['opt_trash_progress','opt_trash_done'].forEach(id=>{{
                document.getElementById(id).className='status-option';
            }});
        }}

        function selectDroneStatus(s){{
            selectedDroneStatus=s;
            clearDroneSelections();
            if(s==='Pending')          document.getElementById('opt_pending').className='status-option sel-grey';
            if(s==='Drone Flight')     document.getElementById('opt_drone_flight').className='status-option sel-blue';
            if(s==='Drone Completed')  document.getElementById('opt_drone_done').className='status-option sel-green';

            const durField = document.getElementById('drone_dur_field');
            if(s==='Drone Flight') {{
                durField.style.display = 'block';
                // Always auto-calculate from distance + speed first
                const spd = parseInt(document.getElementById('dlg_speed').value) || AVERAGE_SPEED_MPS;
                let autoMins = null;
                if(totalDistance > 0) {{
                    autoMins = Math.ceil((totalDistance / spd) / 60);
                }}
                // Use auto-calc, fall back to saved duration
                const finalMins = autoMins || savedDroneDurationMins;
                if(finalMins) {{
                    document.getElementById('status_drone_duration').value = finalMins;
                    document.getElementById('drone_status_hint').innerText =
                        autoMins
                        ? '⚡ Auto-calculated: ' + (totalDistance/1000).toFixed(2) + ' km ÷ ' + spd + ' m/s ≈ ' + finalMins + ' min'
                        : '⚡ Auto-filled from saved mission: ' + finalMins + ' min';
                }}
            }} else {{
                durField.style.display = 'none';
            }}

            const isDroneComplete=(s==='Drone Completed');
            document.getElementById('phase2_locked').style.display=isDroneComplete?'none':'block';
            document.getElementById('phase2_options').style.display=isDroneComplete?'block':'none';
            if(!isDroneComplete){{ selectedTrashStatus=null; clearTrashSelections(); }}
        }}
        window.selectDroneStatus=selectDroneStatus;

        function selectTrashStatus(s){{
            selectedTrashStatus=s;
            clearTrashSelections();
            if(s==='Trash Collection In Progress') document.getElementById('opt_trash_progress').className='status-option sel-orange';
            if(s==='Completed')                    document.getElementById('opt_trash_done').className='status-option sel-green';

            const durField = document.getElementById('trash_dur_field');
            if(s==='Trash Collection In Progress') {{
                durField.style.display = 'block';
                // Always auto-calculate from distance + trash speed first
                const trashSpeedKmh = parseFloat(document.getElementById('dlg_trash_speed').value) || 3;
                const trashSpeedMs  = trashSpeedKmh / 3.6;
                let autoMins = null;
                if(totalDistance > 0) {{
                    autoMins = Math.ceil((totalDistance / trashSpeedMs) / 60);
                }}
                // Use auto-calc, fall back to saved duration
                const finalMins = autoMins || savedTrashDurationMins;
                if(finalMins) {{
                    document.getElementById('status_trash_duration').value = finalMins;
                    document.getElementById('trash_status_hint').innerText =
                        autoMins
                        ? '⚡ Auto-calculated: ' + (totalDistance/1000).toFixed(2) + ' km ÷ ' + trashSpeedKmh + ' km/h ≈ ' + finalMins + ' min'
                        : '⚡ Auto-filled from saved mission: ' + finalMins + ' min';
                }}
            }} else {{
                durField.style.display = 'none';
            }}
        }}
        window.selectTrashStatus=selectTrashStatus;

        document.getElementById('open_status_dialog_btn').onclick=function(){{
            if(!lastSavedMissionKey){{alert('No active mission. Save a mission first.');return;}}
            const s=currentMissionStatus;
            if(s==='Pending')                         selectDroneStatus('Pending');
            else if(s==='Drone Flight')               selectDroneStatus('Drone Flight');
            else if(s==='Drone Completed')            selectDroneStatus('Drone Completed');
            else if(s==='Trash Collection In Progress'){{
                selectDroneStatus('Drone Completed');
                selectTrashStatus('Trash Collection In Progress');
            }}
            else if(s==='Completed'){{
                selectDroneStatus('Drone Completed');
                selectTrashStatus('Completed');
            }}
            document.getElementById('status_dialog_msg').style.display='none';
            document.getElementById('statusDialog').classList.add('open');
        }};
        document.getElementById('status_dialog_cancel').onclick=function(){{
            document.getElementById('statusDialog').classList.remove('open');
        }};

        document.getElementById('status_dialog_save').onclick=async function(){{
            if(!lastSavedMissionKey) return;

            let finalStatus=selectedDroneStatus;
            if(selectedDroneStatus==='Drone Completed'&&selectedTrashStatus){{
                finalStatus=selectedTrashStatus;
            }}

            const updateData={{status:finalStatus}};

            if(finalStatus==='Drone Flight'){{
                const dur=parseInt(document.getElementById('status_drone_duration').value);
                if(!dur||dur<1){{alert('Enter estimated drone flight duration.');return;}}
                updateData.drone_start_time=Date.now();
                updateData.drone_estimated_duration_minutes=dur;
                updateData.drone_actual_end_time=null;
            }}
            if(finalStatus==='Drone Completed'){{
                updateData.drone_actual_end_time=Date.now();
                updateData.drone_completion_percentage=100;
            }}
            if(finalStatus==='Trash Collection In Progress'){{
                const dur=parseInt(document.getElementById('status_trash_duration').value);
                if(!dur||dur<1){{alert('Enter estimated trash collection duration.');return;}}
                updateData.trash_start_time=Date.now();
                updateData.trash_estimated_duration_minutes=dur;
                updateData.trash_actual_end_time=null;
            }}
            if(finalStatus==='Completed'){{
                updateData.trash_actual_end_time=Date.now();
                updateData.trash_completion_percentage=100;
            }}
            if(finalStatus==='Pending'){{
                updateData.drone_start_time=null;
                updateData.drone_actual_end_time=null;
                updateData.drone_completion_percentage=0;
                updateData.trash_start_time=null;
                updateData.trash_actual_end_time=null;
                updateData.trash_completion_percentage=0;
            }}

            try{{
                const res=await fetch(FIREBASE_DB_URL+'/teams/'+lastSavedMissionKey+'.json',{{
                    method:'PATCH',
                    headers:{{'Content-Type':'application/json'}},
                    body:JSON.stringify(updateData)
                }});
                if(res.ok){{
                    currentMissionStatus=finalStatus;
                    document.getElementById('current_status_label').innerText='Status: '+finalStatus;
                    const btn=document.getElementById('open_status_dialog_btn');
                    if(finalStatus==='Pending')                         btn.style.background='#9e9e9e';
                    else if(finalStatus==='Drone Flight')               btn.style.background='#1976d2';
                    else if(finalStatus==='Drone Completed')            btn.style.background='#4caf50';
                    else if(finalStatus==='Trash Collection In Progress') btn.style.background='#ff9800';
                    else if(finalStatus==='Completed')                  btn.style.background='#4caf50';

                    if(finalStatus==='Completed') hideDeleteOptions();

                    const msg=document.getElementById('status_dialog_msg');
                    msg.style.display='block';
                    msg.style.background='#d4edda';
                    msg.style.color='#155724';
                    msg.innerText='✅ Status updated to "'+finalStatus+'" successfully!';
                    setTimeout(()=>{{
                        msg.style.display='none';
                        document.getElementById('statusDialog').classList.remove('open');
                    }},1500);
                }}else{{
                    alert('Error updating status.');
                }}
            }}catch(ex){{alert('Network error: '+ex.message);}}
        }};

        // ── Polling ─────────────────────────────────────────────────────────────
        function startStatusPolling(missionKey){{
            if(statusPollInterval) clearInterval(statusPollInterval);
            statusPollInterval=setInterval(async()=>{{
                if(!missionKey){{clearInterval(statusPollInterval);return;}}
                try{{
                    const res=await fetch(FIREBASE_DB_URL+'/teams/'+missionKey+'.json');
                    if(!res.ok) return;
                    const data=await res.json();
                    if(!data){{
                        clearInterval(statusPollInterval);
                        hideDeleteOptions();hideMissionStatusBox();
                        return;
                    }}
                    if(data.status&&data.status!==currentMissionStatus){{
                        currentMissionStatus=data.status;
                        document.getElementById('current_status_label').innerText='Status: '+data.status;
                        if(data.status==='Completed'){{clearInterval(statusPollInterval);hideDeleteOptions();}}
                    }}
                }}catch(e){{}}
            }},15000);
        }}

        function hideDeleteOptions(){{
            lastSavedMissionKey=null;
            document.getElementById('deleteMissionBox').classList.remove('visible');
            document.getElementById('dlg_delete_section').style.display='none';
            document.getElementById('saved_mission_label').innerText='—';
            document.getElementById('dlg_saved_label').innerText='—';
        }}
        function hideMissionStatusBox(){{
            document.getElementById('missionStatusBox').classList.remove('visible');
        }}

        // ── Map helpers ─────────────────────────────────────────────────────────
        function calcDistance(lat1,lon1,lat2,lon2){{
            const R=6371e3,φ1=lat1*Math.PI/180,φ2=lat2*Math.PI/180;
            const Δφ=(lat2-lat1)*Math.PI/180,Δλ=(lon2-lon1)*Math.PI/180;
            const a=Math.sin(Δφ/2)**2+Math.cos(φ1)*Math.cos(φ2)*Math.sin(Δλ/2)**2;
            return R*2*Math.atan2(Math.sqrt(a),Math.sqrt(1-a));
        }}
        function formatTime(s){{
            if(s<60) return s.toFixed(0)+'s';
            if(s<3600) return (s/60).toFixed(1)+' min';
            return (s/3600).toFixed(1)+' hrs';
        }}
        function checkRange(sLat,sLon){{
            rangeLayer.clearLayers();
            let out=[];
            L.circle([sLat,sLon],{{radius:DRONE_RANGE_METERS,color:'#1976d2',fillColor:'#1976d2',fillOpacity:0.1,weight:2,dashArray:'5,10'}}).addTo(rangeLayer);
            waypoints.forEach((wp,i)=>{{
                const d=calcDistance(sLat,sLon,wp.lat,wp.lon);
                wp.distanceFromStart=d;
                if(d>DRONE_RANGE_METERS){{
                    out.push({{index:i,name:wp.name,distance:d}});
                    if(wp.marker) wp.marker.setIcon(L.icon({{iconUrl:'data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNSIgaGVpZ2h0PSI0MSI+PHBhdGggZmlsbD0iI2QzMmYyZiIgZD0iTTEyLjUgMEMyMCAzIDE5IDggMTkgMTJjMCA4LTYuNSAxOS02LjUgMTlTNiAyMCA2IDEyYzAtNC0xLTktNi41LTEyeiIvPjwvc3ZnPg==',iconSize:[25,41],iconAnchor:[12,41]}}));
                }}else{{
                    if(wp.marker) wp.marker.setIcon(new L.Icon.Default());
                }}
            }});
            const w=document.getElementById('range_warning');
            if(out.length){{
                w.innerHTML='<div class="warning-box">⚠️ '+out.length+' waypoint(s) out of range!<br>'+out.map(x=>'<small>• '+x.name+': '+(x.distance/1000).toFixed(2)+'km</small>').join('<br>')+'</div>';
            }}else{{
                w.innerHTML='<div style="color:green;padding:4px;">✅ All waypoints within range</div>';
            }}
            return out;
        }}
        function dijkstraOptimize(start){{
            if(!waypoints.length) return [];
            const n=waypoints.length,visited=new Array(n).fill(false),order=[];
            let cur=start;
            for(let i=0;i<n;i++){{
                let minD=Infinity,minI=-1;
                for(let j=0;j<n;j++){{
                    if(!visited[j]){{
                        const d=calcDistance(cur.lat,cur.lon,waypoints[j].lat,waypoints[j].lon);
                        if(d<minD){{minD=d;minI=j;}}
                    }}
                }}
                if(minI!==-1){{visited[minI]=true;order.push(minI);cur=waypoints[minI];}}
            }}
            return order;
        }}
        document.getElementById('optimize').onclick=function(){{
            if(!waypoints.length) return alert('Add waypoints first');
            let start;
            if(liveMarker){{const p=liveMarker.getLatLng();start={{lat:p.lat,lon:p.lng}};}}
            else{{const c=map.getCenter();start={{lat:c.lat,lon:c.lng}};}}
            const order=dijkstraOptimize(start);
            waypoints=order.map(i=>waypoints[i]);
            wpLayer.clearLayers();
            waypoints.forEach((wp,i)=>{{
                const mk=L.marker([wp.lat,wp.lon],{{draggable:true}}).addTo(wpLayer).bindPopup(i+1+'. '+wp.name);
                mk.on('dragend',function(e){{wp.lat=e.target.getLatLng().lat;wp.lon=e.target.getLatLng().lng;refreshPanel();}});
                wp.marker=mk;
            }});
            refreshPanel();drawMission();alert('Route optimized!');
        }};

        if(CSV_POINTS&&CSV_POINTS.length){{
            CSV_POINTS.forEach(p=>{{
                try{{
                    const mk=L.marker([p.lat,p.lon],{{draggable:true}}).addTo(wpLayer).bindPopup(p.name||'WP');
                    mk.on('dragend',function(e){{
                        const idx=waypoints.findIndex(w=>w.marker===mk);
                        if(idx!==-1){{waypoints[idx].lat=e.target.getLatLng().lat;waypoints[idx].lon=e.target.getLatLng().lng;refreshPanel();}}
                    }});
                    waypoints.push({{name:p.name||'wp',lat:p.lat,lon:p.lon,marker:mk}});
                }}catch(e){{}}
            }});
            if(waypoints.length) checkRange(waypoints[0].lat,waypoints[0].lon);
        }}

        function drawDetections(arr){{
            detectionsLayer.clearLayers();
            (arr||[]).forEach(d=>{{
                try{{
                    const lat=d.lat!==undefined?d.lat:d.latitude;
                    const lon=d.lon!==undefined?d.lon:d.longitude;
                    if(lat==null||lon==null) return;
                    L.circleMarker([lat,lon],{{radius:6,color:'green'}}).addTo(detectionsLayer)
                    .bindPopup('<b>'+(d.label||'item')+'</b><br>'+lat.toFixed(6)+', '+lon.toFixed(6));
                }}catch(e){{}}
            }});
        }}
        drawDetections(DETECTIONS);

        function refreshPanel(){{
            const el=document.getElementById('wp_list');
            el.innerHTML='';
            waypoints.forEach((w,i)=>{{
                const oor=w.distanceFromStart&&w.distanceFromStart>DRONE_RANGE_METERS;
                const div=document.createElement('div');
                div.className='wp-item'+(oor?' out-of-range':'');
                div.draggable=true;div.dataset.index=i;
                div.innerHTML=`<div style="display:flex;justify-content:space-between;align-items:center;">
                    <div><b>${{i+1}}.</b> ${{w.name}} ${{oor?'<span style="color:#d32f2f;">⚠️</span>':''}}
                    <br><small>${{w.lat.toFixed(6)}}, ${{w.lon.toFixed(6)}}</small></div>
                    <div>
                    <button onclick="zoomTo(${{w.lat}},${{w.lon}})" style="margin-right:6px;padding:6px;background:#4caf50;border:none;border-radius:6px;color:white;cursor:pointer;">Zoom</button>
                    <button onclick="removeWP(${{i}})" style="padding:6px;background:#f44336;border:none;border-radius:6px;color:white;cursor:pointer;">Remove</button>
                    </div></div>`;
                div.addEventListener('dragstart',function(){{draggedIndex=parseInt(this.dataset.index);this.classList.add('dragging');}});
                div.addEventListener('dragend',function(){{this.classList.remove('dragging');}});
                div.addEventListener('dragover',function(e){{e.preventDefault();}});
                div.addEventListener('drop',function(e){{
                    e.preventDefault();
                    const di=parseInt(this.dataset.index);
                    if(draggedIndex!==null&&draggedIndex!==di){{
                        const item=waypoints.splice(draggedIndex,1)[0];
                        waypoints.splice(di,0,item);
                        wpLayer.clearLayers();
                        waypoints.forEach((wp,idx)=>{{
                            const mk=L.marker([wp.lat,wp.lon],{{draggable:true}}).addTo(wpLayer).bindPopup(idx+1+'. '+wp.name);
                            mk.on('dragend',function(e){{wp.lat=e.target.getLatLng().lat;wp.lon=e.target.getLatLng().lng;refreshPanel();}});
                            wp.marker=mk;
                        }});
                        refreshPanel();drawMission();
                    }}
                }});
                el.appendChild(div);
            }});
        }}

        window.zoomTo=function(lat,lon){{map.panTo([lat,lon],{{animate:true,duration:0.4}});}};
        window.removeWP=function(i){{
            try{{map.removeLayer(waypoints[i].marker);}}catch(e){{}}
            waypoints.splice(i,1);refreshPanel();drawMission();
        }};

        async function reverseGeocode(lat,lon){{
            try{{
                const r=await fetch('https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat='+lat+'&lon='+lon);
                if(r.ok){{const j=await r.json();return j.display_name||('WP '+lat.toFixed(6));}}
            }}catch(e){{}}
            return 'Waypoint';
        }}

        map.on('click',async function(e){{
            clicked={{lat:e.latlng.lat,lon:e.latlng.lng}};
            const name=await reverseGeocode(clicked.lat,clicked.lon);
            clicked.name=name;
            const mk=L.marker([clicked.lat,clicked.lon],{{draggable:true}}).addTo(wpLayer).bindPopup(name||'Waypoint');
            mk.on('dragend',function(e){{
                const idx=waypoints.findIndex(w=>w.marker===mk);
                if(idx!==-1){{waypoints[idx].lat=e.target.getLatLng().lat;waypoints[idx].lon=e.target.getLatLng().lng;refreshPanel();}}
            }});
            waypoints.push({{name:name||'Waypoint',lat:clicked.lat,lon:clicked.lon,marker:mk}});
            document.getElementById('clicked_info').innerText=clicked.lat.toFixed(6)+', '+clicked.lon.toFixed(6)+' — '+name;
            refreshPanel();
            let start;
            if(liveMarker){{const p=liveMarker.getLatLng();start=[p.lat,p.lng];}}
            else if(waypoints.length>0){{start=[waypoints[0].lat,waypoints[0].lon];}}
            if(start) checkRange(start[0],start[1]);
        }});

        document.getElementById('add_clicked').onclick=function(){{alert('Click anywhere on the map to add a waypoint!');}};

        async function postLoc(lat,lon){{
            try{{
                await fetch(LOCATION_ENDPOINT,{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{lat:lat,lon:lon}})}});
            }}catch(e){{}}
        }}

        document.getElementById('locate').onclick=function(){{
            if(!navigator.geolocation) return alert('Geolocation not supported');
            navigator.geolocation.getCurrentPosition(function(pos){{
                const lat=pos.coords.latitude,lon=pos.coords.longitude;
                currentLat=lat;currentLon=lon;
                if(!liveMarker){{
                    liveMarker=L.circleMarker([lat,lon],{{radius:8,color:'#0b69ff',fillColor:'#3b82f6',fillOpacity:1,weight:3}}).addTo(liveLayer).bindPopup('You (located)').openPopup();
                }}else liveMarker.setLatLng([lat,lon]);
                livePathCoords.push([lat,lon]);livePath.setLatLngs(livePathCoords);
                document.getElementById('live_info').innerText=lat.toFixed(6)+', '+lon.toFixed(6);
                postLoc(lat,lon);map.panTo([lat,lon],{{animate:true,duration:0.4}});checkRange(lat,lon);
                reverseGeocode(lat,lon).then(name=>{{currentLocationName=name;}});
            }},function(err){{alert('Locate error: '+(err.message||err.code));}},{{enableHighAccuracy:true,timeout:10000}});
        }};

        document.getElementById('start').onclick=function(){{
            if(!navigator.geolocation) return alert('Geolocation not supported');
            if(watchId) return alert('Tracking already running');
            watchId=navigator.geolocation.watchPosition(function(pos){{
                const lat=pos.coords.latitude,lon=pos.coords.longitude;
                currentLat=lat;currentLon=lon;
                if(!liveMarker){{
                    liveMarker=L.circleMarker([lat,lon],{{radius:8,color:'#0b69ff',fillColor:'#3b82f6',fillOpacity:1,weight:3}}).addTo(liveLayer).bindPopup('You (live)').openPopup();
                }}else liveMarker.setLatLng([lat,lon]);
                livePathCoords.push([lat,lon]);livePath.setLatLngs(livePathCoords);
                document.getElementById('live_info').innerText=lat.toFixed(6)+', '+lon.toFixed(6);
                postLoc(lat,lon);
                const c=map.getCenter(),dl=Math.abs(c.lat-lat),dln=Math.abs(c.lng-lon);
                if(dl>0.0003||dln>0.0003) map.panTo([lat,lon],{{animate:true,duration:0.3}});
                checkRange(lat,lon);
                reverseGeocode(lat,lon).then(name=>{{currentLocationName=name;}});
            }},function(err){{console.log('watch err',err);}},{{enableHighAccuracy:true,maximumAge:500,timeout:10000}});
        }};

        document.getElementById('stop').onclick=function(){{
            if(watchId){{navigator.geolocation.clearWatch(watchId);watchId=null;alert('Live tracking stopped');}}
            else alert('No active live tracking');
        }};

        document.getElementById('sat').onchange=function(e){{
            if(e.target.checked) map.addLayer(esri); else map.removeLayer(esri);
        }};

        async function getOSRMRoute(aLat,aLon,bLat,bLon){{
            try{{
                const url='https://router.project-osrm.org/route/v1/driving/'+aLon+','+aLat+';'+bLon+','+bLat+'?overview=full&geometries=geojson';
                const r=await fetch(url);
                if(!r.ok) return null;
                const j=await r.json();
                return {{coords:j.routes[0].geometry.coordinates.map(c=>[c[1],c[0]]),distance:j.routes[0].distance,duration:j.routes[0].duration}};
            }}catch(e){{return null;}}
        }}

        async function drawMission(){{
            routeLayer.clearLayers();
            if(!waypoints.length) return;
            let start;
            if(liveMarker){{const p=liveMarker.getLatLng();start=[p.lat,p.lng];}}
            else{{start=[waypoints[0].lat,waypoints[0].lon];}}
            let prev=start,allCoords=[prev];
            totalDistance=0;totalTime=0;
            for(let i=0;i<waypoints.length;i++){{
                const wp=waypoints[i];
                const res=await getOSRMRoute(prev[0],prev[1],wp.lat,wp.lon);
                if(res&&res.coords&&res.coords.length>1){{
                    L.polyline(res.coords,{{color:'#2196f3',weight:4,opacity:0.8}}).addTo(routeLayer);
                    allCoords=allCoords.concat(res.coords);
                    totalDistance+=res.distance;totalTime+=res.duration;
                }}else{{
                    const sl=[prev,[wp.lat,wp.lon]];
                    const d=calcDistance(prev[0],prev[1],wp.lat,wp.lon);
                    L.polyline(sl,{{color:'#2196f3',weight:4,opacity:0.8}}).addTo(routeLayer);
                    allCoords=allCoords.concat(sl);totalDistance+=d;totalTime+=d/AVERAGE_SPEED_MPS;
                }}
                L.circleMarker([wp.lat,wp.lon],{{radius:7,color:'#1976d2',fillColor:'#ffffff',fillOpacity:1,weight:2}})
                .addTo(routeLayer).bindPopup('<b>'+(i+1)+'. '+wp.name+'</b><br>Distance: '+(totalDistance/1000).toFixed(2)+'km');
                prev=[wp.lat,wp.lon];
            }}
            if(allCoords.length>1) L.polyline(allCoords,{{color:'#1976d2',weight:2,opacity:0.6}}).addTo(routeLayer);
            const trashSpeedKmh=parseFloat(document.getElementById('dlg_trash_speed').value)||3;
            const trashSpeedMs=trashSpeedKmh/3.6;
            const trashTimeEst=totalDistance/trashSpeedMs;
            document.getElementById('mission_stats').innerHTML=
                '<b>📊 Mission Stats</b><br>'+
                '<small>📏 Distance: '+(totalDistance/1000).toFixed(2)+' km</small><br>'+
                '<small>🚁 Drone ETA: '+formatTime(totalTime)+' @ '+AVERAGE_SPEED_MPS+' m/s</small><br>'+
                '<small>🗑️ Collection ETA: '+formatTime(trashTimeEst)+' @ '+trashSpeedKmh+' km/h</small><br>'+
                '<small>📍 Waypoints: '+waypoints.length+'</small>';
            if(allCoords.length){{try{{map.fitBounds(allCoords,{{padding:[50,50]}});}}catch(e){{}}}}
        }}

        // REPLACE the entire gen onclick:
        document.getElementById('gen').onclick = async function() {{
            if(!waypoints.length) return alert('Add waypoints first');

            document.getElementById('status').innerText = '⏳ Calculating route...';

            // ── Wait for drawMission to finish so totalDistance is ready ──
            await drawMission();
            // ──────────────────────────────────────────────────────────────

            document.getElementById('status').innerText = '';

            document.getElementById('dlg_range').value = String(DRONE_RANGE_METERS);
            document.getElementById('dlg_speed').value  = String(AVERAGE_SPEED_MPS);

            if(lastSavedMissionKey) {{
                document.getElementById('dlg_delete_section').style.display = 'block';
                document.getElementById('dlg_saved_label').innerText = lastSavedMissionLabel;
            }} else {{
                document.getElementById('dlg_delete_section').style.display = 'none';
            }}

            const locField = document.getElementById('dlg_location');
            if(currentLat !== null && currentLon !== null) {{
                locField.value = currentLocationName + ' (' + currentLat.toFixed(6) + ', ' + currentLon.toFixed(6) + ')';
            }} else {{
                locField.value = 'Location not available — click "Locate Me" first';
            }}

            // Auto-calculate durations AFTER drawMission so totalDistance is correct
            recalcDroneDuration();
            recalcTrashDuration();

            document.getElementById('dlg_success').style.display = 'none';
            document.getElementById('missionDialog').classList.add('open');
        }};

        document.getElementById('dlg_cancel').onclick=function(){{
            document.getElementById('missionDialog').classList.remove('open');
        }};

        document.getElementById('dlg_save').onclick=async function(){{
            if(!FIREBASE_DB_URL||FIREBASE_DB_URL.trim()===''||FIREBASE_DB_URL==='None'){{
                alert('Firebase URL is not set in secrets.toml.');return;
            }}
            const operator=document.getElementById('dlg_operator').value.trim();
            const range=document.getElementById('dlg_range').value;
            const droneSpeed=parseInt(document.getElementById('dlg_speed').value);
            const trashSpeed=parseFloat(document.getElementById('dlg_trash_speed').value);
            const droneDuration=parseInt(document.getElementById('dlg_drone_duration').value)||null;
            const trashDuration=parseInt(document.getElementById('dlg_trash_duration').value)||null;
            const location=document.getElementById('dlg_location').value;
            const areaRaw = document.getElementById('dlg_area').value;
            // If no area selected OR "Other" selected → use auto-fetched location name
            const area = (areaRaw && areaRaw !== '__other__')
                ? areaRaw
                : currentLocationName || '';
            if(!operator){{alert('Please enter Operator Name');return;}}

            // ── Cache durations for Status dialog auto-fill ───────────────────
            savedDroneDurationMins = droneDuration;
            savedTrashDurationMins = trashDuration;
            // ─────────────────────────────────────────────────────────────────

            const missionData={{
                operatorName:   operator,
                droneRange:     parseInt(range),
                droneSpeed:     droneSpeed,
                trashTeamSpeed: trashSpeed,
                presentLocation: location,
                selectedArea:   area,
                status:         'Pending',
                drone_start_time: null,
                drone_estimated_duration_minutes: droneDuration,
                drone_actual_end_time: null,
                drone_completion_percentage: 0,
                trash_start_time: null,
                trash_estimated_duration_minutes: trashDuration,
                trash_actual_end_time: null,
                trash_completion_percentage: 0,
                waypoints:      waypoints.map(w=>({{name:w.name,lat:w.lat,lon:w.lon}})),
                totalDistance:  parseFloat((totalDistance/1000).toFixed(3)),
                timestamp:      Date.now(),
                lat:            currentLat,
                lon:            currentLon
            }};

            try{{
                const res=await fetch(FIREBASE_DB_URL+'/teams.json',{{
                    method:'POST',
                    headers:{{'Content-Type':'application/json'}},
                    body:JSON.stringify(missionData)
                }});
                if(res.ok){{
                    const json=await res.json();
                    lastSavedMissionKey=json.name;
                    currentMissionStatus='Pending';
                    lastSavedMissionLabel=operator+' — '+(area||'No area')+' ('+(totalDistance/1000).toFixed(2)+' km)';
                    document.getElementById('saved_mission_label').innerText=lastSavedMissionLabel;
                    document.getElementById('deleteMissionBox').classList.add('visible');
                    document.getElementById('dlg_saved_label').innerText=lastSavedMissionLabel;
                    document.getElementById('current_status_label').innerText='Status: Pending';
                    document.getElementById('open_status_dialog_btn').style.background='#9e9e9e';
                    document.getElementById('missionStatusBox').classList.add('visible');
                    document.getElementById('dlg_success').style.display='block';
                    setTimeout(()=>{{
                        document.getElementById('missionDialog').classList.remove('open');
                        document.getElementById('dlg_operator').value='';
                        document.getElementById('dlg_area').value='';
                        document.getElementById('dlg_drone_duration').value='';
                        document.getElementById('dlg_trash_duration').value='';
                        document.getElementById('dlg_success').style.display='none';
                    }},1500);
                    drawMission();
                    startStatusPolling(lastSavedMissionKey);
                }}else{{
                    const errText=await res.text();
                    alert('Firebase error '+res.status+': '+errText);
                }}
            }}catch(ex){{
                alert('Network error: '+ex.message);
            }}
        }};

        async function deleteMissionFromDB(){{
            if(!lastSavedMissionKey){{alert('No saved mission to delete.');return;}}
            if(!confirm('Are you sure you want to delete this mission?')) return;
            try{{
                const res=await fetch(FIREBASE_DB_URL+'/teams/'+lastSavedMissionKey+'.json',{{method:'DELETE'}});
                if(res.ok){{
                    clearInterval(statusPollInterval);statusPollInterval=null;
                    hideDeleteOptions();hideMissionStatusBox();
                    savedDroneDurationMins=null;
                    savedTrashDurationMins=null;
                    document.getElementById('status').innerText='✅ Mission deleted.';
                    setTimeout(()=>document.getElementById('status').innerText='',3000);
                }}else{{alert('Error deleting.');}}
            }}catch(ex){{alert('Network error: '+ex.message);}}
        }}
        document.getElementById('delete_mission_btn').onclick=deleteMissionFromDB;
        document.getElementById('dlg_delete_btn').onclick=deleteMissionFromDB;

        document.getElementById('clear').onclick=function(){{
            routeLayer.clearLayers();rangeLayer.clearLayers();
            try{{wpLayer.clearLayers();}}catch(e){{}}
            waypoints.forEach(w=>{{try{{map.removeLayer(w.marker)}}catch(e){{}} }});
            waypoints=[];
            if(clickedMarker){{try{{map.removeLayer(clickedMarker)}}catch(e){{}} clickedMarker=null;}}
            clicked=null;totalDistance=0;totalTime=0;
            document.getElementById('mission_stats').innerHTML='';
            document.getElementById('range_warning').innerHTML='';
            refreshPanel();
        }};

        refreshPanel();
        </script>
        </body>
        </html>
        """

        st.components.v1.html(mission_html, height=730, scrolling=False)
    # ==================== TAB 3: Smart Recycling Guide (Gemini AI) ====================
        if tab3 is not None:  
            with tab3:
                st.header("Smart Recycling Guide – Powered by Google Gemini AI")

                if not detections:
                    st.info("No Trash Detection Yet.")
                else:
                    labels_count = {}
                    for d in detections:
                        # Try to get labels as a list (new format)
                        labels = d.get("labels", [])
                        
                        # If no labels list, try single label (old format)
                        if not labels:
                            lbl = d.get("label", "unknown")
                            if lbl:
                                labels = [lbl]  # Convert to list for consistent handling
                        
                        # Count each label
                        for lbl in labels:
                            labels_count[lbl] = labels_count.get(lbl, 0) + 1

                    rows = []
                    prog = st.progress(0)
                    total_items = len(labels_count)
                    
                    # Info and Save button in columns
                    col_info, col_save = st.columns([3, 1])
                    with col_info:
                        st.info(f"⏳ Generating AI suggestions for {total_items} unique item types...")
                    
                    for i, (label, count) in enumerate(labels_count.items()):
                        suggestion = gemini_suggestion(label)
                        # Ensure all values are strings to avoid Arrow conversion errors
                        new_products = suggestion.get("new_products", "—")
                        if not isinstance(new_products, str):
                            new_products = str(new_products)
                        
                        rows.append({
                            "Detected Item": label.replace("_", " ").title(),
                            "Count": count,
                            "Recyclable?": str(suggestion.get("recyclable", "—")),
                            "Recyclability %": str(suggestion.get("percentage", "—")),
                            "Level": str(suggestion.get("level", "—")),
                            "Possible New Products": new_products
                        })
                        prog.progress((i + 1) / total_items)
                        # Increased delay to 5 seconds to be extra safe (12 requests per minute)
                        # if i < total_items - 1:  # Don't wait after last item
                        #     time.sleep(5)
                    prog.empty()

                    df = pd.DataFrame(rows)

                    # Save button on the right
                    with col_save:
                        st.markdown("<br>", unsafe_allow_html=True)  # Add spacing to align with info box
                        if st.button("💾 Save to Database", type="primary", use_container_width=True):
                            try:
                                # Convert dataframe to dictionary format
                                timestamp = int(time.time())
                                report_data = {
                                    "timestamp": timestamp,
                                    "generated_at": datetime.now().isoformat(),
                                    "total_items": total_items,
                                    "data": df.to_dict(orient='records')  # Convert to list of dictionaries
                                }
                                
                                # Save to Firebase under "recycling_reports" node
                                admin_db.reference("recycling_reports").push(report_data)
                                
                                st.success("✅ Report saved to database successfully!")
                            except Exception as e:
                                st.error(f"❌ Error saving to database: {e}")

                    # Styling
                    def highlight_level(val):
                        if "High" in val: return "background-color: #d4edda; color: #155724"
                        if "Medium" in val: return "background-color: #fff3cd; color: #856404"
                        if "Low" in val: return "background-color: #f8d7da; color: #721c24"
                        return ""

                    # # Add custom CSS for thin scrollbar
                    # st.markdown("""
                    #     <style>
                    #     /* Thin scrollbar for dataframe */
                    #     div[data-testid="stDataFrame"] ::-webkit-scrollbar {
                    #         width: 6px;
                    #         height: 6px;
                    #     }
                    #     div[data-testid="stDataFrame"] ::-webkit-scrollbar-track {
                    #         background: #f1f1f1;
                    #         border-radius: 10px;
                    #     }
                    #     div[data-testid="stDataFrame"] ::-webkit-scrollbar-thumb {
                    #         background: #888;
                    #         border-radius: 10px;
                    #     }
                    #     div[data-testid="stDataFrame"] ::-webkit-scrollbar-thumb:hover {
                    #         background: #555;
                    #     }
                    #     /* For Firefox */
                    #     div[data-testid="stDataFrame"] {
                    #         scrollbar-width: thin;
                    #         scrollbar-color: #888 #f1f1f1;
                    #     }
                    #     </style>
                    # """, unsafe_allow_html=True)

                    st.dataframe(
                        df.style.map(highlight_level, subset=["Level"])
                            .set_properties(**{"text-align": "left", "font-size": "15px"}),
                        use_container_width=True
                    )

                    st.success("These All Suggestions are generated by AI!")
                    csv_data = df.to_csv(index=False).encode()
                    st.download_button("Download Report (CSV)", csv_data, "recycling_guide.csv", "text/csv")
# ```

# **What's added:**

# ✅ **Green "💾 Save to Database" button** - Top right, next to the processing info
# ✅ **Saves to Firebase** - Under `recycling_reports/` node
# ✅ **Complete data saved:**
#   - Timestamp
#   - Generation date/time
#   - Total items count
#   - Full table data (all rows and columns)

# **Firebase structure:**
# ```
# recycling_reports/
#   ├── -abc123xyz/
#   │   ├── timestamp: 1737825600
#   │   ├── generated_at: "2026-01-25T14:30:00"
#   │   ├── total_items: 2
#   │   └── data: [
#   │       {
#   │         "Detected Item": "Cup",
#   │         "Count": 5,
#   │         "Recyclable?": "Yes",
#   │         "Recyclability %": "90-95%",
#   │         "Level": "High",
#   │         "Possible New Products": "..."
#   │       },
#   │       ...
#   │     ]

            
            # st.success("These All Suggestions are generated by AI!")
            # csv_data = df.to_csv(index=False).encode()
            # st.download_button("Download Report (CSV)", csv_data, "recycling_guide.csv", "text/csv")
    
  # ==================== TAB 4: Statistics ====================
    # ==================== TAB 4: Statistics ====================
    # ==================== TAB 4: Statistics ====================
        if tab4 is not None:    
            with tab4:
                st.header("📊 Recycling Statistics & Reports")
                
                st.markdown("""
                <style>
                /* Fix Tab 4 scrolling issues */
                [data-testid="stExpander"] {
                    overflow: visible !important;
                }
                
                [data-testid="stExpander"] > div {
                    overflow: visible !important;
                }
                
                .streamlit-expanderContent {
                    overflow: visible !important;
                }
                
                /* Fix Plotly charts causing scrollbar */
                .js-plotly-plot {
                    overflow: visible !important;
                }
                
                /* Prevent chart container from creating scrollbar */
                div[data-testid="stPlotlyChart"] {
                    overflow: visible !important;
                }
                </style>
            """, unsafe_allow_html=True)
                # Lazy loading - Only fetch when needed
                if 'reports_loaded' not in st.session_state:
                    st.session_state.reports_loaded = False
                    st.session_state.all_reports = []
                
                # Fetch all reports from Firebase - with better caching
                @st.cache_data(ttl=300, show_spinner=False)
                def fetch_reports():
                    try:
                        ref = admin_db.reference("recycling_reports")
                        data = ref.get()
                        if not data:
                            return []
                        # Convert to list with IDs
                        reports = []
                        for key, value in data.items():
                            value['id'] = key
                            reports.append(value)
                        # Sort by timestamp (newest first)
                        reports.sort(key=lambda x: x.get('timestamp', 0), reverse=True)
                        return reports
                    except Exception as e:
                        st.error(f"Error fetching reports: {e}")
                        return []
                
                # Show loading state initially
                if not st.session_state.reports_loaded:
                    with st.spinner("Loading reports..."):
                        st.session_state.all_reports = fetch_reports()
                        st.session_state.reports_loaded = True
                
                all_reports = st.session_state.all_reports
                
                # Refresh button to reload data
                col_refresh, col_spacer = st.columns([1, 5])
                with col_refresh:
                    if st.button("🔄 Refresh", key="refresh_reports_btn"):
                        st.cache_data.clear()
                        st.session_state.reports_loaded = False
                        st.rerun()
                
                if not all_reports:
                    st.info("📭 No reports saved yet. Go to 'Smart Recycling Guide' tab and click 'Save to Database'.")
                else:
                    # Sorting options at the top
                    st.subheader("Filter Reports")
                    col_sort1, col_sort2, col_sort3 = st.columns(3)
                    
                    with col_sort1:
                        filter_type = st.selectbox("Filter by:", ["All", "Day", "Month", "Year"], key="filter_type_select")
                    
                    filtered_reports = all_reports.copy()
                    
                    if filter_type == "Day":
                        with col_sort2:
                            selected_date = st.date_input("Select Date:", datetime.now(), key="day_picker")
                        filtered_reports = [
                            r for r in all_reports 
                            if datetime.fromtimestamp(r.get('timestamp', 0)).date() == selected_date
                        ]
                    
                    elif filter_type == "Month":
                        with col_sort2:
                            selected_month = st.selectbox("Select Month:", 
                                ["January", "February", "March", "April", "May", "June", 
                                "July", "August", "September", "October", "November", "December"],
                                key="month_select")
                            month_num = ["January", "February", "March", "April", "May", "June", 
                                        "July", "August", "September", "October", "November", "December"].index(selected_month) + 1
                        with col_sort3:
                            selected_year = st.number_input("Year:", min_value=2020, max_value=2030, value=datetime.now().year, key="month_year_input")
                        filtered_reports = [
                            r for r in all_reports 
                            if datetime.fromtimestamp(r.get('timestamp', 0)).month == month_num 
                            and datetime.fromtimestamp(r.get('timestamp', 0)).year == selected_year
                        ]
                    
                    elif filter_type == "Year":
                        with col_sort2:
                            selected_year = st.number_input("Select Year:", min_value=2020, max_value=2030, value=datetime.now().year, key="year_input")
                        filtered_reports = [
                            r for r in all_reports 
                            if datetime.fromtimestamp(r.get('timestamp', 0)).year == selected_year
                        ]
                    
                    st.markdown("---")
                    
                    if not filtered_reports:
                        st.warning("No reports found for the selected filter.")
                    else:
                        # Pagination setup
                        reports_per_page = 3
                        total_reports = len(filtered_reports)
                        total_pages = max(1, (total_reports + reports_per_page - 1) // reports_per_page)
                        
                        # Initialize page number in session state
                        if 'stats_page' not in st.session_state:
                            st.session_state.stats_page = 1
                        
                        # Ensure page number is within bounds
                        st.session_state.stats_page = max(1, min(st.session_state.stats_page, total_pages))
                        
                        # Calculate start and end indices
                        start_idx = (st.session_state.stats_page - 1) * reports_per_page
                        end_idx = min(start_idx + reports_per_page, total_reports)
                        
                        # Display current page reports
                        page_reports = filtered_reports[start_idx:end_idx]
                        
                        st.write(f"**Showing {start_idx + 1}-{end_idx} of {total_reports} reports**")
                        
                        # Initialize expanded state
                        if 'expanded_report' not in st.session_state:
                            st.session_state.expanded_report = None
                        
                        # Display reports
                        for idx, report in enumerate(page_reports):
                            report_id = report.get('id', '')
                            timestamp = report.get('timestamp', 0)
                            generated_at = report.get('generated_at', '')
                            total_items = report.get('total_items', 0)
                            data = report.get('data', [])
                            
                            # Format date
                            try:
                                dt = datetime.fromtimestamp(timestamp)
                                date_str = dt.strftime("%B %d, %Y at %H:%M:%S")
                            except:
                                date_str = generated_at
                            
                            # Check if this report is expanded
                            is_expanded = (st.session_state.expanded_report == report_id)
                            
                            # Report card container
                            with st.container():
                                st.markdown(f"""
                                    <div style='background: white; padding: 20px; border-radius: 12px; 
                                                box-shadow: 0 4px 12px rgba(0,0,0,0.1); margin-bottom: 20px;'>
                                        <h3 style='color: #1976d2; margin: 0 0 10px 0;'>📄 Report #{start_idx + idx + 1}</h3>
                                        <p style='margin: 5px 0; color: #555;'><strong>Generated:</strong> {date_str}</p>
                                        <p style='margin: 5px 0; color: #555;'><strong>Items Detected:</strong> {total_items}</p>
                                    </div>
                                """, unsafe_allow_html=True)
                                
                                # View Details button
                                col_btn1, col_btn2 = st.columns([1, 5])
                                with col_btn1:
                                    if is_expanded:
                                        if st.button("🔼 Hide Details", key=f"hide_{report_id}"):
                                            st.session_state.expanded_report = None
                                            st.rerun()
                                    else:
                                        if st.button("🔽 View Details", key=f"view_{report_id}", type="primary"):
                                            st.session_state.expanded_report = report_id
                                            st.rerun()
                                
                                # Expanded view - Only render if expanded
                                if is_expanded:
                                    with st.spinner("Loading charts..."):
                                        st.markdown("---")
                                        
                                        # Prepare data for charts
                                        if data:
                                            df_report = pd.DataFrame(data)
                                            
                                            # Create columns for side-by-side charts
                                            chart_col1, chart_col2 = st.columns(2)
                                            
                                            with chart_col1:
                                                st.subheader("📊 Item Distribution")
                                                pie_data = df_report[['Detected Item', 'Count']].copy()
                                                
                                                fig_pie = px.pie(
                                                    pie_data, 
                                                    values='Count', 
                                                    names='Detected Item',
                                                    color_discrete_sequence=px.colors.qualitative.Set3,
                                                    hole=0.3
                                                )
                                                fig_pie.update_traces(textposition='inside', textinfo='percent+label')
                                                fig_pie.update_layout(
                                                    showlegend=True,
                                                    height=350,
                                                    margin=dict(t=0, b=0, l=0, r=0)
                                                )
                                                st.plotly_chart(fig_pie, use_container_width=True, key=f"pie_{report_id}")
                                            
                                            with chart_col2:
                                                st.subheader("📈 Recyclability Levels Distribution")

                                                level_order  = ["High", "Medium", "Low"]
                                                level_counts = df_report['Level'].value_counts().reindex(level_order, fill_value=0).reset_index()
                                                level_counts.columns = ['Level', 'Count']

                                                fig_bar = go.Figure()

                                                fig_bar.add_trace(go.Bar(
                                                    x=level_counts['Level'],
                                                    y=level_counts['Count'],
                                                    marker_color=['#28a745', '#ffc107', '#dc3545'],  # green, yellow, red
                                                    text=level_counts['Count'],
                                                    textposition='outside',
                                                    textfont=dict(size=14, color='#333'),
                                                    hovertemplate='Level: %{x}<br>Count: %{y}<extra></extra>'
                                                ))

                                                fig_bar.update_layout(
                                                    title_text="Distribution Across Recyclability Levels",
                                                    title_x=0.5,
                                                    title_font_size=18,
                                                    xaxis_title="Recyclability Level",
                                                    yaxis_title="Number of Items",
                                                    height=400,
                                                    margin=dict(t=60, b=60, l=50, r=30),
                                                    showlegend=False,
                                                    plot_bgcolor='rgba(0,0,0,0)',
                                                    paper_bgcolor='rgba(0,0,0,0)',
                                                    xaxis=dict(showgrid=False, zeroline=False),
                                                    yaxis=dict(
                                                        gridcolor='rgba(200,200,200,0.4)',
                                                        zerolinecolor='rgba(200,200,200,0.4)'
                                                    )
                                                )

                                                st.plotly_chart(fig_bar, use_container_width=True, key=f"bar_{report_id}")

                                                st.caption("Bar chart shows how many items fall into each recyclability category")
                                            
                                            st.subheader("📋 Full Report Data")
                                            st.dataframe(df_report, use_container_width=True, hide_index=True)
                                        else:
                                            st.warning("No data available in this report.")
                                
                                st.markdown("<br>", unsafe_allow_html=True)
                        
                        # Pagination controls
                        st.markdown("---")
                        col_prev, col_page_info, col_next = st.columns([1, 2, 1])
                        
                        with col_prev:
                            if st.button("⬅️ Previous", disabled=(st.session_state.stats_page == 1), key="prev_page_btn"):
                                st.session_state.stats_page -= 1
                                st.session_state.expanded_report = None
                                st.rerun()
                        
                        with col_page_info:
                            st.markdown(f"<h4 style='text-align: center;'>Page {st.session_state.stats_page} of {total_pages}</h4>", unsafe_allow_html=True)
                        
                        with col_next:
                            if st.button("Next ➡️", disabled=(st.session_state.stats_page == total_pages), key="next_page_btn"):
                                st.session_state.stats_page += 1
                                st.session_state.expanded_report = None
                                st.rerun()


    # Tab 6
    # ==================== TAB 6: Admin Map ====================
        if tab6 is not None:
            with tab6:
                st.header("🗺️ Admin Map — Team Live Tracking")

                @st.cache_data(ttl=15, show_spinner=False)
                def fetch_teams():
                    try:
                        ref = admin_db.reference("teams")
                        data = ref.get() or {}
                        teams = []
                        for key, val in data.items():
                            if isinstance(val, dict):
                                val["id"] = key
                                teams.append(val)
                        teams.sort(key=lambda x: x.get("timestamp", 0), reverse=True)
                        return teams
                    except Exception as e:
                        return []

                col_r1, col_r2 = st.columns([1, 5])
                with col_r1:
                    if st.button("🔄 Refresh", key="tab6_refresh"):
                        st.cache_data.clear()
                        st.rerun()

                all_teams = fetch_teams()
                working_teams = [t for t in all_teams if t.get("status", "") != "Completed"]

                firebase_db_url_t6 = st.secrets.get("FIREBASE_DATABASE_URL", "")

                working_json = json.dumps([
                    {
                        "id":     t.get("id", ""),
                        "name":   t.get("operatorName", "Unknown"),
                        "lat":    t.get("lat") or 24.8607,
                        "lon":    t.get("lon") or 67.0011,
                        "area":   t.get("selectedArea", ""),
                        "range":  t.get("droneRange", 5000),
                        "droneSpeed":     t.get("droneSpeed", 15),
                        "trashTeamSpeed": t.get("trashTeamSpeed", 3),
                        "status": t.get("status", "Pending"),
                        "distance": t.get("totalDistance", 0),
                        "totalDistance": t.get("totalDistance", 0),
                        "drone_start_time":                 t.get("drone_start_time"),
                        "drone_estimated_duration_minutes": t.get("drone_estimated_duration_minutes"),
                        "drone_actual_end_time":            t.get("drone_actual_end_time"),
                        "trash_start_time":                 t.get("trash_start_time"),
                        "trash_estimated_duration_minutes": t.get("trash_estimated_duration_minutes"),
                        "trash_actual_end_time":            t.get("trash_actual_end_time"),
                    }
                    for t in working_teams
                    if t.get("lat") is not None
                ])

                STATUS_COLORS = {
                    "Pending":                      "#9e9e9e",
                    "Drone Flight":                 "#1976d2",
                    "Drone Completed":              "#4caf50",
                    "Trash Collection In Progress": "#ff9800",
                    "Completed":                    "#4caf50"
                }

                tab6_map_html = f"""
                <!doctype html>
                <html>
                <head>
                <meta charset="utf-8"/>
                <meta name="viewport" content="width=device-width,initial-scale=1"/>
                <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
                <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
                <style>
                    *{{box-sizing:border-box;margin:0;padding:0;}}
                    body{{font-family:Arial,Helvetica,sans-serif;background:transparent;}}
                    #map{{height:100vh;width:100%;}}
                    .search-bar{{position:absolute;top:10px;left:50%;transform:translateX(-50%);z-index:1001;background:white;border-radius:8px;box-shadow:0 2px 12px rgba(0,0,0,0.2);display:flex;gap:6px;padding:6px 10px;width:360px;max-width:95vw;}}
                    .search-bar input{{flex:1;border:1.5px solid #ddd;border-radius:6px;padding:7px 10px;font-size:14px;outline:none;}}
                    .search-bar button{{background:#1976d2;color:white;border:none;border-radius:6px;padding:7px 14px;cursor:pointer;font-weight:700;font-size:13px;}}
                    .sat-toggle{{position:absolute;top:10px;right:10px;z-index:1001;background:white;border-radius:8px;padding:6px 10px;box-shadow:0 2px 8px rgba(0,0,0,0.2);display:flex;align-items:center;gap:6px;font-size:13px;font-weight:600;}}
                    .popup-box{{min-width:240px;font-family:Arial,sans-serif;font-size:12px;}}
                    .status-badge{{display:inline-block;padding:3px 10px;border-radius:12px;font-size:11px;font-weight:700;color:white;margin:3px 0;}}
                    .delayed-badge{{display:inline-block;background:#d32f2f;color:white;font-size:10px;font-weight:700;padding:2px 6px;border-radius:6px;margin-left:4px;}}
                    .phase-label{{font-size:11px;font-weight:700;color:#555;margin:5px 0 2px 0;}}
                    .prog-bg{{background:#e0e0e0;border-radius:4px;height:7px;overflow:hidden;margin-bottom:3px;}}
                    .prog-fill{{height:100%;border-radius:4px;}}
                </style>
                </head>
                <body>
                <div id="map"></div>
                <div class="search-bar">
                    <input id="area_search" type="text" placeholder="🔍 Search area on map..." />
                    <button id="search_btn">Search</button>
                </div>
                <div class="sat-toggle">
                    <input type="checkbox" id="sat_toggle"> Satellite
                </div>
                <script>
                const FIREBASE_URL = "{firebase_db_url_t6}";

                const map=L.map('map',{{preferCanvas:true}}).setView([24.8607,67.0011],12);
                const osm=L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png',{{attribution:'© OpenStreetMap contributors'}});
                osm.addTo(map);
                const esri=L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{{z}}/{{y}}/{{x}}');
                document.getElementById('sat_toggle').onchange=function(e){{
                    if(e.target.checked) map.addLayer(esri); else map.removeLayer(esri);
                }};

                const STATUS_COLORS={{
                    'Pending':'#9e9e9e',
                    'Drone Flight':'#1976d2',
                    'Drone Completed':'#4caf50',
                    'Trash Collection In Progress':'#ff9800',
                    'Completed':'#4caf50'
                }};

                function calcPhase(t){{
                    const now=Date.now();
                    // Drone phase
                    let dronePct=0,droneDelayed=false,droneRemMs=null;
                    if(t.status==='Pending'){{
                        dronePct=0;
                    }}else if(t.status==='Drone Flight'&&t.drone_start_time&&t.drone_estimated_duration_minutes){{
                        const elapsed=now-t.drone_start_time;
                        const estMs=t.drone_estimated_duration_minutes*60000;
                        dronePct=Math.min(100,Math.round((elapsed/estMs)*100));
                        droneDelayed=elapsed>estMs;
                        droneRemMs=estMs-elapsed;
                    }}else if(['Drone Completed','Trash Collection In Progress','Completed'].includes(t.status)){{
                        dronePct=100;
                    }}

                    // Trash phase
                    let trashPct=0,trashDelayed=false,trashRemMs=null;
                    if(t.status==='Trash Collection In Progress'&&t.trash_start_time&&t.trash_estimated_duration_minutes){{
                        const elapsed=now-t.trash_start_time;
                        const estMs=t.trash_estimated_duration_minutes*60000;
                        trashPct=Math.min(100,Math.round((elapsed/estMs)*100));
                        trashDelayed=elapsed>estMs;
                        trashRemMs=estMs-elapsed;
                    }}else if(t.status==='Completed'){{
                        trashPct=100;
                    }}

                    return {{dronePct,droneDelayed,droneRemMs,trashPct,trashDelayed,trashRemMs}};
                }}

                function fmt(ms){{
                    if(ms===null) return '—';
                    const abs=Math.abs(ms);
                    const h=Math.floor(abs/3600000),m=Math.floor((abs%3600000)/60000),s=Math.floor((abs%60000)/1000);
                    const str=h>0?h+'h '+m+'m '+s+'s':m>0?m+'m '+s+'s':s+'s';
                    return ms<0?'-'+str:str;
                }}

                function buildPopup(t){{
                    const col=STATUS_COLORS[t.status]||'#9e9e9e';
                    const {{dronePct,droneDelayed,droneRemMs,trashPct,trashDelayed,trashRemMs}}=calcPhase(t);
                    const droneBarCol=droneDelayed?'#d32f2f':'#1976d2';
                    const trashBarCol=trashDelayed?'#d32f2f':'#ff9800';

                    let droneTimer='';
                    if(t.status==='Drone Flight'){{
                        droneTimer=droneDelayed
                            ?'<small style="color:#d32f2f;">⚠️ Overdue: '+fmt(droneRemMs)+'</small><br>'
                            :'<small style="color:#1565c0;">⏱ Remaining: '+fmt(droneRemMs)+'</small><br>';
                    }}else if(dronePct===100){{
                        droneTimer='<small style="color:#2e7d32;">✅ Drone done</small><br>';
                    }}

                    let trashTimer='';
                    if(t.status==='Trash Collection In Progress'){{
                        trashTimer=trashDelayed
                            ?'<small style="color:#d32f2f;">⚠️ Overdue: '+fmt(trashRemMs)+'</small><br>'
                            :'<small style="color:#e65100;">⏱ Remaining: '+fmt(trashRemMs)+'</small><br>';
                    }}else if(trashPct===100){{
                        trashTimer='<small style="color:#2e7d32;">✅ Collection done</small><br>';
                    }}else if(t.status!=='Trash Collection In Progress'&&dronePct<100){{
                        trashTimer='<small style="color:#999;">⏳ Waiting for drone...</small><br>';
                    }}

                    return `<div class="popup-box">
                        <b>&#128119; ${{t.name}}</b><br>
                        <span class="status-badge" style="background:${{col}};">${{t.status}}</span>
                        ${{droneDelayed||trashDelayed?'<span class="delayed-badge">DELAYED</span>':''}}
                        <br>
                        <small>&#128205; ${{t.area||'N/A'}} | &#128207; ${{t.distance}} km</small><br>
                        <small>&#128225; ${{(t.range/1000).toFixed(1)}} km | &#9889; Drone ${{t.droneSpeed}}m/s | &#128694; ${{t.trashTeamSpeed}}km/h</small>
                        <div class="phase-label">&#128641; Drone Flight — ${{dronePct}}%</div>
                        <div class="prog-bg"><div class="prog-fill" style="width:${{dronePct}}%;background:${{droneBarCol}};"></div></div>
                        ${{droneTimer}}
                        <div class="phase-label">&#128465; Trash Collection — ${{trashPct}}%</div>
                        <div class="prog-bg"><div class="prog-fill" style="width:${{trashPct}}%;background:${{trashBarCol}};"></div></div>
                        ${{trashTimer}}
                    </div>`;
                }}

                const markerMap={{}};
                const teamDataMap={{}};

                function renderTeams(teams){{
                    const ids=new Set(teams.map(t=>t.id));
                    for(const id in markerMap){{
                        if(!ids.has(id)){{
                            try{{map.removeLayer(markerMap[id].dot);}}catch(e){{}}
                            try{{map.removeLayer(markerMap[id].circle);}}catch(e){{}}
                            delete markerMap[id];
                        }}
                    }}
                    teams.forEach(t=>{{
                        teamDataMap[t.id]=t;
                        const col=STATUS_COLORS[t.status]||'#9e9e9e';
                        if(markerMap[t.id]){{
                            markerMap[t.id].dot.setLatLng([t.lat,t.lon]);
                            markerMap[t.id].dot.setStyle({{color:col,fillColor:col}});
                            markerMap[t.id].dot.setPopupContent(buildPopup(t));
                        }}else{{
                            const circle=L.circle([t.lat,t.lon],{{radius:t.range||5000,color:'#1976d2',fillColor:'#1976d2',fillOpacity:0.08,weight:2,dashArray:'6,10'}}).addTo(map);
                            const dot=L.circleMarker([t.lat,t.lon],{{radius:11,color:col,fillColor:col,fillOpacity:1,weight:3}}).addTo(map);
                            dot.bindPopup(buildPopup(t));
                            markerMap[t.id]={{dot,circle}};
                        }}
                    }});
                    if(teams.length){{
                        try{{map.fitBounds(teams.map(t=>[t.lat,t.lon]),{{padding:[60,60]}});}}catch(e){{}}
                    }}
                }}

                let allTeams={working_json};
                renderTeams(allTeams);

                async function fetchLiveTeams(){{
                    try{{
                        const res=await fetch(FIREBASE_URL+'/teams.json');
                        if(!res.ok) return;
                        const data=await res.json();
                        if(!data) return;
                        const teams=Object.entries(data)
                            .filter(([k,v])=>v&&typeof v==='object'&&v.lat!=null&&v.status!=='Completed')
                            .map(([k,v])=>{{return {{
                                id:k,name:v.operatorName||'Unknown',lat:v.lat,lon:v.lon,
                                area:v.selectedArea||'',range:v.droneRange||5000,
                                droneSpeed:v.droneSpeed||15,trashTeamSpeed:v.trashTeamSpeed||3,
                                status:v.status||'Pending',distance:v.totalDistance||0,
                                drone_start_time:v.drone_start_time||null,
                                drone_estimated_duration_minutes:v.drone_estimated_duration_minutes||null,
                                drone_actual_end_time:v.drone_actual_end_time||null,
                                trash_start_time:v.trash_start_time||null,
                                trash_estimated_duration_minutes:v.trash_estimated_duration_minutes||null,
                                trash_actual_end_time:v.trash_actual_end_time||null,
                            }}}});
                        allTeams=teams;
                        renderTeams(teams);
                    }}catch(e){{}}
                }}
                setInterval(fetchLiveTeams,10000);

                // Refresh popup timers every second
                setInterval(()=>{{
                    for(const id in markerMap){{
                        const t=teamDataMap[id];
                        if(t) markerMap[id].dot.setPopupContent(buildPopup(t));
                    }}
                }},1000);

                document.getElementById('search_btn').onclick=async function(){{
                    const q=document.getElementById('area_search').value.trim();
                    if(!q) return;
                    try{{
                        const r=await fetch('https://nominatim.openstreetmap.org/search?format=json&q='+encodeURIComponent(q)+'&limit=1');
                        const j=await r.json();
                        if(j.length>0){{
                            map.setView([parseFloat(j[0].lat),parseFloat(j[0].lon)],14,{{animate:true}});
                            L.popup().setLatLng([parseFloat(j[0].lat),parseFloat(j[0].lon)]).setContent('<b>📍 '+j[0].display_name.split(',')[0]+'</b>').openOn(map);
                        }}else alert('Area not found.');
                    }}catch(e){{alert('Search error: '+e.message);}}
                }};
                document.getElementById('area_search').addEventListener('keydown',function(e){{
                    if(e.key==='Enter') document.getElementById('search_btn').click();
                }});
                </script>
                </body>
                </html>
                """

                st.components.v1.html(tab6_map_html, height=500, scrolling=False)
                st.markdown("---")
                st.subheader("📋 Team Records")

                col_s1, col_s2 = st.columns(2)
                with col_s1:
                    search_name = st.text_input("🔍 Search by Leader Name", key="tab6_name_search", placeholder="e.g. Ahmed")
                with col_s2:
                    search_area = st.text_input("📍 Search by Location/Area", key="tab6_area_search", placeholder="e.g. Clifton")

                team_records_html = f"""
                <!doctype html><html><head><meta charset="utf-8"/>
                <style>
                    *{{box-sizing:border-box;margin:0;padding:0;font-family:Arial,Helvetica,sans-serif;}}
                    body{{background:transparent;padding:8px 0;}}
                    .card{{background:white;border-radius:12px;padding:18px 22px;box-shadow:0 3px 12px rgba(0,0,0,0.08);margin-bottom:16px;border-left:5px solid #9e9e9e;}}
                    .card-header{{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px;}}
                    .card-name{{font-size:18px;font-weight:700;color:#222;}}
                    .status-badge{{display:inline-block;padding:3px 12px;border-radius:12px;font-size:12px;font-weight:700;color:white;margin-left:8px;}}
                    .delayed-badge{{display:inline-block;background:#d32f2f;color:white;font-size:11px;font-weight:700;padding:2px 8px;border-radius:8px;margin-left:6px;animation:pulse 1.5s infinite;}}
                    @keyframes pulse{{0%,100%{{opacity:1;}}50%{{opacity:0.5;}}}}
                    .card-meta{{display:flex;gap:16px;flex-wrap:wrap;margin-bottom:12px;}}
                    .card-meta span{{font-size:13px;color:#555;}}
                    .phase-block{{background:#f8f9fa;border-radius:8px;padding:10px 12px;margin-bottom:8px;border:1px solid #e0e0e0;}}
                    .phase-block.drone{{border-left:3px solid #1976d2;}}
                    .phase-block.trash{{border-left:3px solid #ff9800;}}
                    .phase-block.locked{{border-left:3px solid #bdbdbd;opacity:0.6;}}
                    .phase-title{{font-size:13px;font-weight:700;color:#333;margin-bottom:6px;}}
                    .prog-label{{display:flex;justify-content:space-between;font-size:11px;color:#666;margin-bottom:3px;}}
                    .prog-bg{{background:#e0e0e0;border-radius:6px;height:8px;overflow:hidden;margin-bottom:5px;}}
                    .prog-fill{{height:100%;border-radius:6px;transition:width 1s linear;}}
                    .timer-box{{display:flex;align-items:center;gap:6px;font-size:13px;font-weight:600;padding:6px 10px;border-radius:7px;margin-top:4px;}}
                    .timer-box.drone-running{{background:#e3f2fd;color:#1565c0;border:1px solid #90caf9;}}
                    .timer-box.drone-overdue{{background:#ffebee;color:#c62828;border:1px solid #ef9a9a;}}
                    .timer-box.trash-running{{background:#fff8e1;color:#e65100;border:1px solid #ffcc02;}}
                    .timer-box.trash-overdue{{background:#ffebee;color:#c62828;border:1px solid #ef9a9a;}}
                    .timer-box.done{{background:#e8f5e9;color:#2e7d32;border:1px solid #a5d6a7;}}
                    .timer-box.pending{{background:#f5f5f5;color:#757575;border:1px solid #e0e0e0;}}
                    .timer-box.locked{{background:#f5f5f5;color:#bdbdbd;border:1px solid #e0e0e0;}}
                    .live-dot{{width:8px;height:8px;border-radius:50%;flex-shrink:0;}}
                    .live-dot.blue{{background:#1976d2;animation:blink 1s infinite;}}
                    .live-dot.orange{{background:#ff9800;animation:blink 1s infinite;}}
                    .live-dot.red{{background:#d32f2f;animation:blink 0.5s infinite;}}
                    .live-dot.green{{background:#4caf50;}}
                    .live-dot.grey{{background:#9e9e9e;}}
                    @keyframes blink{{0%,100%{{opacity:1;}}50%{{opacity:0.2;}}}}
                    .no-results{{text-align:center;padding:40px;color:#888;font-size:15px;}}
                    .btn-delete-record{{background:#d32f2f;color:white;border:none;border-radius:7px;padding:6px 14px;cursor:pointer;font-weight:700;font-size:12px;margin-top:8px;}}
                    .btn-delete-record:hover{{background:#b71c1c;}}
                    .delete-confirm{{display:none;background:#fff5f5;border:1.5px solid #d32f2f;border-radius:8px;padding:10px;margin-top:8px;}}
                    .delete-confirm p{{font-size:12px;color:#d32f2f;font-weight:600;margin-bottom:8px;}}
                    .delete-confirm-btns{{display:flex;gap:8px;}}
                    .btn-confirm-yes{{background:#d32f2f;color:white;border:none;border-radius:6px;padding:6px 16px;cursor:pointer;font-weight:700;font-size:12px;}}
                    .btn-confirm-no{{background:#eee;color:#444;border:none;border-radius:6px;padding:6px 16px;cursor:pointer;font-weight:700;font-size:12px;}}
                </style>
                </head>
                <body>
                <div id="cards_container"><div class="no-results">&#9203; Loading...</div></div>
                <script>
                const FIREBASE_URL  = "{firebase_db_url_t6}";
                const FILTER_NAME   = "{search_name.lower()}";
                const FILTER_AREA   = "{search_area.lower()}";

                const STATUS_COLORS={{
                    'Pending':'#9e9e9e','Drone Flight':'#1976d2',
                    'Drone Completed':'#4caf50',
                    'Trash Collection In Progress':'#ff9800','Completed':'#4caf50'
                }};

                let teamsData={{}};

                function calcPhase(t){{
                    const now=Date.now();
                    let dronePct=0,droneDelayed=false,droneRemMs=null;
                    if(['Drone Completed','Trash Collection In Progress','Completed'].includes(t.status)){{
                        dronePct=100;
                    }}else if(t.status==='Drone Flight'&&t.drone_start_time&&t.drone_estimated_duration_minutes){{
                        const el=now-t.drone_start_time,estMs=t.drone_estimated_duration_minutes*60000;
                        dronePct=Math.min(100,Math.round((el/estMs)*100));
                        droneDelayed=el>estMs; droneRemMs=estMs-el;
                    }}
                    let trashPct=0,trashDelayed=false,trashRemMs=null;
                    if(t.status==='Completed'){{
                        trashPct=100;
                    }}else if(t.status==='Trash Collection In Progress'&&t.trash_start_time&&t.trash_estimated_duration_minutes){{
                        const el=now-t.trash_start_time,estMs=t.trash_estimated_duration_minutes*60000;
                        trashPct=Math.min(100,Math.round((el/estMs)*100));
                        trashDelayed=el>estMs; trashRemMs=estMs-el;
                    }}
                    return {{dronePct,droneDelayed,droneRemMs,trashPct,trashDelayed,trashRemMs}};
                }}

                function fmt(ms){{
                    if(ms===null||ms===undefined) return '—';
                    const abs=Math.abs(ms);
                    const h=Math.floor(abs/3600000),m=Math.floor((abs%3600000)/60000),s=Math.floor((abs%60000)/1000);
                    const str=h>0?h+'h '+m+'m '+s+'s':m>0?m+'m '+s+'s':s+'s';
                    return ms<0?'&#8722;'+str:str;
                }}

                function fmtDate(ts){{
                    if(!ts) return 'N/A';
                    return new Date(ts).toLocaleString('en-GB',{{day:'2-digit',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'}});
                }}

                // ── Delete a record ──────────────────────────────────────────────────
                window.showDeleteConfirm = function(id) {{
                    document.getElementById('del_confirm_'+id).style.display='block';
                }};
                window.hideDeleteConfirm = function(id) {{
                    document.getElementById('del_confirm_'+id).style.display='none';
                }};
                window.deleteRecord = async function(id) {{
                    try {{
                        const res = await fetch(FIREBASE_URL+'/teams/'+id+'.json', {{method:'DELETE'}});
                        if(res.ok) {{
                            delete teamsData[id];
                            const card = document.getElementById('card_'+id);
                            if(card) card.remove();
                            if(!Object.keys(teamsData).length)
                                document.getElementById('cards_container').innerHTML='<div class="no-results">&#128240; No records found.</div>';
                        }} else {{
                            alert('Error deleting record.');
                        }}
                    }} catch(e) {{
                        alert('Network error: '+e.message);
                    }}
                }};

                function buildCard(t){{
                    const col=STATUS_COLORS[t.status]||'#9e9e9e';
                    const {{dronePct,droneDelayed,droneRemMs,trashPct,trashDelayed,trashRemMs}}=calcPhase(t);
                    const anyDelayed=droneDelayed||trashDelayed;
                    const droneBarCol=droneDelayed?'#d32f2f':'#1976d2';
                    const trashBarCol=trashDelayed?'#d32f2f':'#ff9800';
                    const dtStr=fmtDate(t.timestamp);

                    // REPLACE WITH:
                    const distRaw = parseFloat(t.totalDistance) > 0
                        ? parseFloat(t.totalDistance)
                        : parseFloat(t.distance) > 0
                        ? parseFloat(t.distance)
                        : 0;
                    const dist = distRaw > 0 ? distRaw.toFixed(2) : '—';
                    const rngRaw  = t.droneRange ?? t.range ?? 0;
                    const rngKm   = rngRaw ? (rngRaw/1000).toFixed(1) : '0.0';

                    let droneTimerHTML='';
                    if(t.status==='Pending'){{
                        droneTimerHTML=`<div class="timer-box pending"><div class="live-dot grey"></div>&#9203; Not started</div>`;
                    }}else if(t.status==='Drone Flight'){{
                        if(droneDelayed){{
                            droneTimerHTML=`<div class="timer-box drone-overdue"><div class="live-dot red"></div>&#9888; Overdue by: <span id="dtimer_${{t.id}}" style="font-size:15px;font-weight:800;">${{fmt(droneRemMs)}}</span></div>`;
                        }}else{{
                            droneTimerHTML=`<div class="timer-box drone-running"><div class="live-dot blue"></div>&#8987; Remaining: <span id="dtimer_${{t.id}}" style="font-size:15px;font-weight:800;">${{fmt(droneRemMs)}}</span></div>`;
                        }}
                    }}else{{
                        const endStr=t.drone_actual_end_time?fmtDate(t.drone_actual_end_time):'—';
                        droneTimerHTML=`<div class="timer-box done"><div class="live-dot green"></div>&#10003; Completed at: ${{endStr}}</div>`;
                    }}

                    let trashTimerHTML='';
                    const trashLocked=!['Drone Completed','Trash Collection In Progress','Completed'].includes(t.status);
                    if(trashLocked){{
                        trashTimerHTML=`<div class="timer-box locked"><div class="live-dot grey"></div>&#128274; Locked — waiting for drone</div>`;
                    }}else if(t.status==='Drone Completed'){{
                        trashTimerHTML=`<div class="timer-box pending"><div class="live-dot grey"></div>&#9203; Ready to start</div>`;
                    }}else if(t.status==='Trash Collection In Progress'){{
                        if(trashDelayed){{
                            trashTimerHTML=`<div class="timer-box trash-overdue"><div class="live-dot red"></div>&#9888; Overdue by: <span id="ttimer_${{t.id}}" style="font-size:15px;font-weight:800;">${{fmt(trashRemMs)}}</span></div>`;
                        }}else{{
                            trashTimerHTML=`<div class="timer-box trash-running"><div class="live-dot orange"></div>&#8987; Remaining: <span id="ttimer_${{t.id}}" style="font-size:15px;font-weight:800;">${{fmt(trashRemMs)}}</span></div>`;
                        }}
                    }}else if(t.status==='Completed'){{
                        const endStr=t.trash_actual_end_time?fmtDate(t.trash_actual_end_time):'—';
                        trashTimerHTML=`<div class="timer-box done"><div class="live-dot green"></div>&#10003; Completed at: ${{endStr}}</div>`;
                    }}

                    // ── Area: use selectedArea, fall back to presentLocation ──
                    const areaDisplay = (t.selectedArea && t.selectedArea.trim() && t.selectedArea!=='Other')
                        ? t.selectedArea
                        : (t.presentLocation || t.selectedArea || 'N/A');

                    return `
                    <div class="card" id="card_${{t.id}}" style="border-left-color:${{col}};">
                        <div class="card-header">
                            <div>
                                <span class="card-name">&#128119; ${{t.operatorName||t.name||'Unknown'}}</span>
                                <span class="status-badge" style="background:${{col}};">${{t.status}}</span>
                                ${{anyDelayed?'<span class="delayed-badge">&#9888; DELAYED</span>':''}}
                            </div>
                            <small style="color:#888;">${{dtStr}}</small>
                        </div>
                        <div class="card-meta">
                            <span>&#128205; <b>Area:</b> ${{areaDisplay}}</span>
                            <span>&#128207; <b>Distance:</b> ${{dist}} km</span>
                            <span>&#128225; <b>Range:</b> ${{rngKm}} km</span>
                        </div>
                        <div class="phase-block drone">
                            <div class="phase-title">&#128641; Phase 1 — Drone Flight
                                <span style="font-size:11px;font-weight:400;color:#888;margin-left:6px;">@ ${{t.droneSpeed||15}} m/s</span>
                            </div>
                            <div class="prog-label">
                                <span>Progress</span>
                                <span id="dpct_${{t.id}}">${{dronePct}}%${{droneDelayed?' &#128308;':''}}</span>
                            </div>
                            <div class="prog-bg">
                                <div class="prog-fill" id="dbar_${{t.id}}" style="width:${{dronePct}}%;background:${{droneBarCol}};"></div>
                            </div>
                            ${{droneTimerHTML}}
                        </div>
                        <div class="phase-block ${{trashLocked?'locked':'trash'}}">
                            <div class="phase-title">&#128465; Phase 2 — Trash Collection
                                <span style="font-size:11px;font-weight:400;color:#888;margin-left:6px;">@ ${{t.trashTeamSpeed||3}} km/h</span>
                            </div>
                            <div class="prog-label">
                                <span>Progress</span>
                                <span id="tpct_${{t.id}}">${{trashPct}}%${{trashDelayed?' &#128308;':''}}</span>
                            </div>
                            <div class="prog-bg">
                                <div class="prog-fill" id="tbar_${{t.id}}" style="width:${{trashPct}}%;background:${{trashBarCol}};"></div>
                            </div>
                            ${{trashTimerHTML}}
                        </div>
                        <button class="btn-delete-record" onclick="showDeleteConfirm('${{t.id}}')">&#128465; Delete Record</button>
                        <div class="delete-confirm" id="del_confirm_${{t.id}}">
                            <p>&#9888; Are you sure you want to permanently delete this mission record?</p>
                            <div class="delete-confirm-btns">
                                <button class="btn-confirm-yes" onclick="deleteRecord('${{t.id}}')">Yes, Delete</button>
                                <button class="btn-confirm-no"  onclick="hideDeleteConfirm('${{t.id}}')">Cancel</button>
                            </div>
                        </div>
                    </div>`;
                }}

                function renderCards(){{
                    const container=document.getElementById('cards_container');
                    const teams=Object.values(teamsData);
                    const filtered=teams.filter(t=>{{
                        const nm=!FILTER_NAME||(t.operatorName||t.name||'').toLowerCase().includes(FILTER_NAME);
                        const ar=!FILTER_AREA||(t.selectedArea||t.area||'').toLowerCase().includes(FILTER_AREA)||(t.presentLocation||'').toLowerCase().includes(FILTER_AREA);
                        return nm&&ar;
                    }});
                    const order={{'Drone Flight':0,'Trash Collection In Progress':1,'Drone Completed':2,'Pending':3,'Completed':4}};
                    filtered.sort((a,b)=>(order[a.status]??5)-(order[b.status]??5));
                    if(!filtered.length){{container.innerHTML='<div class="no-results">&#128240; No records found.</div>';return;}}
                    container.innerHTML=filtered.map(buildCard).join('');
                }}

                function tickTimers(){{
                    Object.values(teamsData).forEach(t=>{{
                        const {{dronePct,droneDelayed,droneRemMs,trashPct,trashDelayed,trashRemMs}}=calcPhase(t);
                        const dTimer=document.getElementById('dtimer_'+t.id);
                        const dBar=document.getElementById('dbar_'+t.id);
                        const dPct=document.getElementById('dpct_'+t.id);
                        if(dTimer) dTimer.innerHTML=fmt(droneRemMs);
                        if(dBar){{dBar.style.width=dronePct+'%';dBar.style.background=droneDelayed?'#d32f2f':'#1976d2';}}
                        if(dPct) dPct.innerHTML=dronePct+'%'+(droneDelayed?' &#128308;':'');
                        const tTimer=document.getElementById('ttimer_'+t.id);
                        const tBar=document.getElementById('tbar_'+t.id);
                        const tPct=document.getElementById('tpct_'+t.id);
                        if(tTimer) tTimer.innerHTML=fmt(trashRemMs);
                        if(tBar){{tBar.style.width=trashPct+'%';tBar.style.background=trashDelayed?'#d32f2f':'#ff9800';}}
                        if(tPct) tPct.innerHTML=trashPct+'%'+(trashDelayed?' &#128308;':'');
                    }});
                }}

                async function fetchTeams(){{
                    try{{
                        const res=await fetch(FIREBASE_URL+'/teams.json');
                        if(!res.ok) return;
                        const data=await res.json();
                        if(!data){{teamsData={{}};renderCards();return;}}
                        teamsData={{}};
                        Object.entries(data).forEach(([k,v])=>{{
                            if(v&&typeof v==='object') teamsData[k]={{
                                ...v,
                                id:k,
                                totalDistance: parseFloat(v.totalDistance||v.distance||0)||0,
                                droneRange:    parseInt(v.droneRange||v.range||0)||0,}};
                        }});
                        renderCards();
                    }}catch(e){{console.error('Firebase fetch error:',e);}}
                }}

                fetchTeams();
                setInterval(fetchTeams,10000);
                setInterval(tickTimers,1000);
                </script>
                </body></html>
                """
                st.components.v1.html(team_records_html, height=900, scrolling=True)

    with tab7:
        st.header("🔢 Class Co-occurrence Matrix")
        st.markdown("Shows how often two trash classes appear together in the same detection image.")

        # ── Fetch all detections ───────────────────────────────────────────────
        @st.cache_data(ttl=60, show_spinner=False)
        def fetch_all_detections_for_matrix():
            try:
                ref = admin_db.reference("detections")
                data = ref.get() or {}
                records = []
                for key, val in data.items():
                    if isinstance(val, dict):
                        val["id"] = key
                        records.append(val)
                return records
            except Exception as e:
                st.error(f"Error fetching detections: {e}")
                return []

        @st.cache_data(ttl=60, show_spinner=False)
        def fetch_saved_matrices():
            try:
                ref = admin_db.reference("confusion_matrices")
                data = ref.get() or {}
                matrices = []
                for key, val in data.items():
                    if isinstance(val, dict):
                        val["id"] = key
                        matrices.append(val)
                matrices.sort(key=lambda x: x.get("timestamp", 0), reverse=True)
                return matrices
            except Exception as e:
                return []

        # ── Controls row ───────────────────────────────────────────────────────
        col_ref, col_space = st.columns([1, 5])
        with col_ref:
            if st.button("🔄 Refresh", key="tab7_refresh"):
                st.cache_data.clear()
                st.rerun()

        all_detections = fetch_all_detections_for_matrix()

        if not all_detections:
            st.info("No detections found. Run the detector first to generate data.")
        else:
            # ── Build label sets per image ─────────────────────────────────────
            image_label_sets = []
            for d in all_detections:
                labels = d.get("labels", []) or ([d.get("label")] if d.get("label") else [])
                labels = [l.strip().replace("_", " ").title() for l in labels if l]
                unique = list(dict.fromkeys(labels))
                if unique:
                    image_label_sets.append(unique)

            # ── Get all unique classes ─────────────────────────────────────────
            all_classes = sorted(set(
                lbl for label_set in image_label_sets for lbl in label_set
            ))

            total_images   = len(image_label_sets)
            total_classes  = len(all_classes)
            total_labels   = sum(len(s) for s in image_label_sets)

            # ── Metrics ───────────────────────────────────────────────────────
            m1, m2, m3 = st.columns(3)
            m1.metric("📸 Total Images Analysed", total_images)
            m2.metric("🏷️ Unique Classes Found",  total_classes)
            m3.metric("🔖 Total Label Instances", total_labels)
            st.markdown("---")

            # ── Build co-occurrence matrix ─────────────────────────────────────
            import numpy as np
            from itertools import combinations

            n = len(all_classes)
            class_idx = {c: i for i, c in enumerate(all_classes)}
            matrix = np.zeros((n, n), dtype=int)

            for label_set in image_label_sets:
                # Diagonal: how many images this class appears in
                for lbl in label_set:
                    i = class_idx[lbl]
                    matrix[i][i] += 1
                # Off-diagonal: co-occurrence count
                for a, b in combinations(label_set, 2):
                    i, j = class_idx[a], class_idx[b]
                    matrix[i][j] += 1
                    matrix[j][i] += 1

            # ── Class frequency for bar chart ──────────────────────────────────
            class_counts = {c: int(matrix[class_idx[c]][class_idx[c]]) for c in all_classes}
            sorted_classes = sorted(class_counts, key=class_counts.get, reverse=True)

            # ── Tabs inside tab7 ──────────────────────────────────────────────
            inner_tab1, inner_tab2, inner_tab3 = st.tabs([
                "🔥 Co-occurrence Heatmap",
                "📊 Class Frequency",
                "💾 Saved Matrices"
            ])

            # ══════════════════════════════════════════════════════════════════
            # INNER TAB 1 — Heatmap
            # ══════════════════════════════════════════════════════════════════
            with inner_tab1:
                st.subheader("📊 Detection Analysis Matrix")
                st.caption(
                    "Co-occurrence & confidence breakdown · "
                    "Built from Firebase detections · "
                    "No ground truth required."
                )

                if n == 0:
                    st.warning("No detections found yet.")
                else:
                    CLASS_NAMES = DATASET_CLASSES
                    def normalize(name):
                        return name.strip().replace("_", " ").title()
                    CLASS_NAMES_NORM = [normalize(c) for c in CLASS_NAMES]
                    nc = len(CLASS_NAMES_NORM)
                    class_idx = {normalize(c): i for i, c in enumerate(CLASS_NAMES)}

                    # ── Build matrices from Firebase ──────────────────────────
                    cooccur     = np.zeros((nc, nc), dtype=int)
                    conf_buckets = {c: {"low": 0, "mid": 0, "high": 0}
                                    for c in CLASS_NAMES_NORM}
                    total_detections_per_class = {c: 0 for c in CLASS_NAMES_NORM}
                    avg_conf_per_class         = {c: [] for c in CLASS_NAMES_NORM}

                    for d in all_detections:
                        raw_labels = d.get("labels", [])
                        confs      = d.get("confidences", [])
                        labels     = [normalize(l) for l in raw_labels if l]

                        # Co-occurrence matrix
                        for i, li in enumerate(labels):
                            for j, lj in enumerate(labels):
                                if li in class_idx and lj in class_idx:
                                    cooccur[class_idx[li]][class_idx[lj]] += 1

                        # Confidence buckets
                        for k, li in enumerate(labels):
                            if li not in class_idx:
                                continue
                            total_detections_per_class[li] += 1
                            conf = confs[k] if k < len(confs) else None
                            if conf is None:
                                continue
                            avg_conf_per_class[li].append(conf)
                            if conf < 0.5:
                                conf_buckets[li]["low"]  += 1
                            elif conf < 0.8:
                                conf_buckets[li]["mid"]  += 1
                            else:
                                conf_buckets[li]["high"] += 1

                    # ── Summary metrics ───────────────────────────────────────
                    total_images = len(all_detections)
                    total_objs   = sum(d.get("count", 0) for d in all_detections)
                    avg_per_img  = round(total_objs / max(total_images, 1), 2)

                    ma, mb, mc, md = st.columns(4)
                    ma.metric("📸 Total Images",         total_images)
                    mb.metric("🗑️ Total Objects Found",  total_objs)
                    mc.metric("📦 Avg Objects/Image",    avg_per_img)
                    md.metric("🏷️ Classes Tracked",      nc)

                    st.markdown("---")

                    # ── Per-class metrics table ───────────────────────────────
                    st.markdown("#### 🎯 Per-Class Detection Summary")
                    summary_data = {
                        "Class": CLASS_NAMES_NORM,
                        "Total Detections": [total_detections_per_class[c] for c in CLASS_NAMES_NORM],
                        "Avg Confidence":   [
                            round(sum(avg_conf_per_class[c]) / len(avg_conf_per_class[c]), 3)
                            if avg_conf_per_class[c] else 0
                            for c in CLASS_NAMES_NORM
                        ],
                        "🔴 Low (<0.5)":    [conf_buckets[c]["low"]  for c in CLASS_NAMES_NORM],
                        "🟡 Mid (0.5-0.8)": [conf_buckets[c]["mid"]  for c in CLASS_NAMES_NORM],
                        "🟢 High (>0.8)":   [conf_buckets[c]["high"] for c in CLASS_NAMES_NORM],
                    }
                    st.dataframe(
                        pd.DataFrame(summary_data),
                        use_container_width=True,
                        hide_index=True
                    )

                    st.markdown("---")

                    # ── HTML Heatmaps ─────────────────────────────────────────
                    # Normalize co-occurrence row-wise
                    norm_co = np.zeros((nc, nc), dtype=float)
                    for i in range(nc):
                        row_total = cooccur[i].sum()
                        if row_total > 0:
                            norm_co[i] = cooccur[i] / row_total

                    # Confidence matrix (classes × 3 buckets)
                    conf_matrix = np.array([
                        [conf_buckets[c]["low"],
                        conf_buckets[c]["mid"],
                        conf_buckets[c]["high"]]
                        for c in CLASS_NAMES_NORM
                    ], dtype=int)

                    norm_conf = np.zeros_like(conf_matrix, dtype=float)
                    for i in range(nc):
                        row_total = conf_matrix[i].sum()
                        if row_total > 0:
                            norm_conf[i] = conf_matrix[i] / row_total

                    cooccur_json    = json.dumps(cooccur.tolist())
                    norm_co_json    = json.dumps(norm_co.tolist())
                    conf_json       = json.dumps(conf_matrix.tolist())
                    norm_conf_json  = json.dumps(norm_conf.tolist())
                    classes_json    = json.dumps(CLASS_NAMES_NORM)
                    summary_json    = json.dumps(summary_data)

                    heatmap_html = f"""
                    <!doctype html><html><head><meta charset="utf-8"/>
                    <style>
                        *{{box-sizing:border-box;margin:0;padding:0;
                        font-family:'Segoe UI',Arial,sans-serif;}}
                        body{{background:transparent;padding:12px;overflow-x:auto;}}

                        h3{{color:#c9b8f0;font-size:14px;font-weight:700;
                        letter-spacing:1px;margin:20px 0 10px;text-transform:uppercase;}}

                        .matrix-outer{{
                            background:linear-gradient(135deg,#1a0533 0%,#2d1b69 50%,#1a0533 100%);
                            border-radius:16px;padding:28px;
                            box-shadow:0 8px 32px rgba(108,63,197,0.4);
                            display:inline-block;margin-bottom:10px;
                        }}
                        .axis-label{{
                            text-align:center;font-size:12px;font-weight:700;
                            color:#c9b8f0;letter-spacing:1px;margin:6px 0;
                        }}
                        table{{border-collapse:separate;border-spacing:5px;}}
                        th.col-header{{
                            writing-mode:vertical-rl;text-orientation:mixed;
                            transform:rotate(180deg);height:110px;
                            vertical-align:bottom;text-align:left;
                            padding-bottom:8px;font-size:12px;font-weight:700;
                            color:#c9b8f0;white-space:nowrap;
                        }}
                        th.row-header{{
                            text-align:right;min-width:140px;font-size:12px;
                            font-weight:700;color:#c9b8f0;
                            padding-right:14px;white-space:nowrap;
                        }}
                        th.corner{{
                            color:#7c6f9f;font-size:11px;text-align:right;
                            padding-right:14px;padding-bottom:8px;vertical-align:bottom;
                        }}
                        td{{
                            width:120px;height:90px;text-align:center;
                            vertical-align:middle;border-radius:10px;
                            cursor:default;transition:transform 0.15s,box-shadow 0.15s;
                            position:relative;
                        }}
                        td:hover{{
                            transform:scale(1.06);
                            box-shadow:0 6px 20px rgba(0,0,0,0.5);z-index:10;
                        }}
                        td.diag{{outline:3px solid rgba(255,255,255,0.5);outline-offset:3px;}}
                        .cell-norm{{font-size:20px;font-weight:800;display:block;}}
                        .cell-raw{{font-size:11px;opacity:0.85;display:block;margin-top:2px;}}
                        .cell-tag{{
                            font-size:10px;font-weight:700;
                            background:rgba(255,255,255,0.2);border-radius:4px;
                            padding:1px 5px;display:inline-block;margin-top:3px;
                        }}
                        .tooltip{{
                            position:fixed;background:rgba(20,5,50,0.97);color:white;
                            padding:12px 16px;border-radius:12px;font-size:12px;
                            pointer-events:none;display:none;z-index:9999;line-height:1.7;
                            border:1px solid rgba(155,89,182,0.5);
                            box-shadow:0 4px 24px rgba(0,0,0,0.6);max-width:260px;
                        }}
                        .tip-val{{font-size:20px;font-weight:800;color:#f7ca18;
                                display:block;margin:4px 0;}}
                        .tip-sub{{font-size:11px;color:#c9b8f0;}}
                        .legend{{display:flex;gap:16px;margin-top:14px;
                                flex-wrap:wrap;align-items:center;}}
                        .legend-item{{display:flex;align-items:center;gap:6px;
                                    font-size:11px;color:#c9b8f0;}}
                        .legend-box{{width:16px;height:16px;border-radius:4px;}}

                        /* Metric cards */
                        .cards-row{{display:flex;gap:14px;margin-top:20px;flex-wrap:wrap;}}
                        .card{{
                            background:rgba(255,255,255,0.06);
                            border:1px solid rgba(155,89,182,0.3);
                            border-radius:12px;padding:14px 18px;min-width:150px;flex:1;
                        }}
                        .card-title{{font-size:13px;font-weight:700;color:#c9b8f0;
                                    margin-bottom:10px;border-bottom:1px solid rgba(155,89,182,0.3);
                                    padding-bottom:6px;}}
                        .card-row{{display:flex;justify-content:space-between;
                                font-size:12px;color:#9b8fc0;margin:4px 0;}}
                        .card-val{{font-weight:700;color:white;}}
                        .good{{color:#2ecc71;}} .warn{{color:#f39c12;}} .bad{{color:#e74c3c;}}
                    </style>
                    </head><body>
                    <div class="tooltip" id="tip"></div>

                    <!-- ① CO-OCCURRENCE MATRIX -->
                    <h3>🔁 Class Co-occurrence Matrix</h3>
                    <p style="color:#9b8fc0;font-size:12px;margin-bottom:10px;">
                        How often each trash class appears in the same image.
                        Diagonal = appeared alone or multiple times same class.
                    </p>
                    <div class="axis-label">→ Also Detected</div>
                    <div class="matrix-outer">
                        <table id="co_table"></table>
                        <div class="legend">
                            <div class="legend-item">
                                <div class="legend-box" style="background:#2ecc71;
                                    outline:2px solid rgba(255,255,255,0.4);outline-offset:2px;"></div>
                                Diagonal = same class co-occurrence
                            </div>
                            <div class="legend-item">
                                <div class="legend-box" style="background:#9b59b6;"></div>
                                Off-diagonal = mixed detection
                            </div>
                        </div>
                    </div>
                    <div class="axis-label" style="margin-top:6px;">↑ Detected Class</div>

                    <!-- ② CONFIDENCE MATRIX -->
                    <h3 style="margin-top:28px;">🎯 Confidence Breakdown Matrix</h3>
                    <p style="color:#9b8fc0;font-size:12px;margin-bottom:10px;">
                        Distribution of detection confidence levels per class.
                        High confidence = model is certain. Low = uncertain detection.
                    </p>
                    <div class="axis-label">→ Confidence Level</div>
                    <div class="matrix-outer">
                        <table id="conf_table"></table>
                        <div class="legend">
                            <div class="legend-item">
                                <div class="legend-box" style="background:#e74c3c;"></div>
                                Low (&lt;0.5) — uncertain
                            </div>
                            <div class="legend-item">
                                <div class="legend-box" style="background:#f39c12;"></div>
                                Mid (0.5–0.8) — moderate
                            </div>
                            <div class="legend-item">
                                <div class="legend-box" style="background:#2ecc71;"></div>
                                High (&gt;0.8) — confident
                            </div>
                        </div>
                    </div>
                    <div class="axis-label" style="margin-top:6px;">↑ Detected Class</div>

                    <!-- ③ METRIC CARDS -->
                    <div class="cards-row" id="cards_row"></div>

                    <script>
                    const COOCCUR   = {cooccur_json};
                    const NORM_CO   = {norm_co_json};
                    const CONF      = {conf_json};
                    const NORM_CONF = {norm_conf_json};
                    const CLASSES   = {classes_json};
                    const nc        = CLASSES.length;
                    const tip       = document.getElementById('tip');

                    const CONF_LABELS = ['Low (<0.5)', 'Mid (0.5-0.8)', 'High (>0.8)'];
                    const CONF_COLORS = ['#c0392b','#d35400','#27ae60'];

                    // ── Color helpers ──────────────────────────────────────────
                    function coColor(norm, isDiag){{
                        if(norm === 0) return ['rgba(255,255,255,0.04)','#555'];
                        const t = norm;
                        let r,g,b;
                        if(isDiag){{
                            r=Math.round(20+t*10); g=Math.round(80+t*126); b=Math.round(20+t*10);
                        }} else {{
                            r=Math.round(80+t*75); g=Math.round(20+t*39); b=Math.round(130+t*70);
                        }}
                        const br = 0.299*r+0.587*g+0.114*b;
                        return [`rgb(${{r}},${{g}},${{b}})`, br>100?'white':'#ccc'];
                    }}

                    function confColor(colIdx, norm){{
                        if(norm===0) return ['rgba(255,255,255,0.04)','#555'];
                        const t = norm;
                        const bases = [[180,30,30],[180,100,10],[20,130,60]];
                        const [br,bg,bb] = bases[colIdx];
                        const r=Math.round(br*0.4 + t*br*0.6);
                        const g=Math.round(bg*0.4 + t*bg*0.6);
                        const b=Math.round(bb*0.4 + t*bb*0.6);
                        const lum=0.299*r+0.587*g+0.114*b;
                        return [`rgb(${{r}},${{g}},${{b}})`,lum>100?'white':'#ccc'];
                    }}

                    // ── Build co-occurrence table ──────────────────────────────
                    function buildTable(tableId, rowLabels, colLabels,
                                        rawData, normData, colorFn, tagFn, tipFn){{
                        const tbl = document.getElementById(tableId);
                        let hdr = '<tr><th class="corner">↓ \\ →</th>';
                        colLabels.forEach(c => {{
                            hdr += `<th class="col-header">${{c}}</th>`;
                        }});
                        hdr += '</tr>';
                        tbl.innerHTML = hdr;

                        rowLabels.forEach((rLabel, i) => {{
                            let row = `<tr><th class="row-header">${{rLabel}}</th>`;
                            colLabels.forEach((cLabel, j) => {{
                                const raw  = rawData[i][j];
                                const norm = normData[i][j];
                                const isDiag = (i===j);
                                const [bg,tc] = colorFn(norm, isDiag, j);
                                const tag = tagFn(i,j,isDiag);
                                row += `<td
                                    class="${{isDiag?'diag':''}}"
                                    style="background:${{bg}};color:${{tc}};"
                                    data-row="${{rLabel}}" data-col="${{cLabel}}"
                                    data-raw="${{raw}}" data-norm="${{norm.toFixed(3)}}"
                                    data-diag="${{isDiag}}"
                                    onmousemove="showTip(event,this,'${{tableId}}')"
                                    onmouseleave="hideTip()"
                                >
                                    <span class="cell-norm">${{norm>0?norm.toFixed(2):'0.00'}}</span>
                                    <span class="cell-raw">(${{raw}})</span>
                                    <span class="cell-tag">${{tag}}</span>
                                </td>`;
                            }});
                            row += '</tr>';
                            tbl.innerHTML += row;
                        }});
                    }}

                    buildTable('co_table', CLASSES, CLASSES, COOCCUR, NORM_CO,
                        (norm,isDiag,j) => coColor(norm,isDiag),
                        (i,j,isDiag) => isDiag ? 'SAME' : 'MIXED',
                        null
                    );

                    buildTable('conf_table', CLASSES, CONF_LABELS, CONF, NORM_CONF,
                        (norm,isDiag,j) => confColor(j,norm),
                        (i,j,isDiag) => CONF_LABELS[j].split(' ')[0],
                        null
                    );

                    // ── Tooltip ────────────────────────────────────────────────
                    function showTip(e, td, tableId){{
                        const r    = td.dataset.row;
                        const c    = td.dataset.col;
                        const raw  = td.dataset.raw;
                        const norm = parseFloat(td.dataset.norm);
                        tip.style.display='block';
                        tip.style.left=(e.clientX+16)+'px';
                        tip.style.top=(e.clientY-10)+'px';
                        if(tableId==='co_table'){{
                            const same = td.dataset.diag==='true';
                            tip.innerHTML=`
                                <b style="color:${{same?'#2ecc71':'#9b59b6'}};">
                                    ${{same?'🟢 Same-class':'🟣 Cross-class'}} Co-occurrence
                                </b><br>
                                <span class="tip-sub">Detected class:</span>
                                <b style="color:#c9b8f0;"> ${{r}}</b><br>
                                <span class="tip-sub">Also in image:</span>
                                <b style="color:#c9b8f0;"> ${{c}}</b><br>
                                <span class="tip-val">${{(norm*100).toFixed(1)}}%</span>
                                <span class="tip-sub">of "${{r}}" detections · raw: ${{raw}}</span>
                            `;
                        }} else {{
                            const colors={{'Low (<0.5)':'#e74c3c','Mid (0.5-0.8)':'#f39c12','High (>0.8)':'#2ecc71'}};
                            tip.innerHTML=`
                                <b style="color:${{colors[c]||'white'}};">
                                    🎯 ${{c}} Confidence
                                </b><br>
                                <span class="tip-sub">Class:</span>
                                <b style="color:#c9b8f0;"> ${{r}}</b><br>
                                <span class="tip-val">${{(norm*100).toFixed(1)}}%</span>
                                <span class="tip-sub">of detections · raw count: ${{raw}}</span>
                            `;
                        }}
                    }}
                    function hideTip(){{ tip.style.display='none'; }}

                    // ── Metric cards ───────────────────────────────────────────
                    const cardsRow = document.getElementById('cards_row');
                    CLASSES.forEach((cls, i) => {{
                        const total = CONF[i].reduce((a,b)=>a+b,0);
                        const high  = CONF[i][2];
                        const mid   = CONF[i][1];
                        const low   = CONF[i][0];
                        const pctHigh = total>0?(high/total*100).toFixed(1):0;
                        const pctMid  = total>0?(mid/total*100).toFixed(1):0;
                        const pctLow  = total>0?(low/total*100).toFixed(1):0;
                        const grade = v => v>=60?'good':v>=30?'warn':'bad';

                        const card = document.createElement('div');
                        card.className = 'card';
                        card.innerHTML = `
                            <div class="card-title">🏷️ ${{cls}}</div>
                            <div class="card-row">
                                <span>Total Detections</span>
                                <span class="card-val">${{total}}</span>
                            </div>
                            <div class="card-row">
                                <span>🟢 High Conf</span>
                                <span class="card-val good">${{high}} (${{pctHigh}}%)</span>
                            </div>
                            <div class="card-row">
                                <span>🟡 Mid Conf</span>
                                <span class="card-val warn">${{mid}} (${{pctMid}}%)</span>
                            </div>
                            <div class="card-row">
                                <span>🔴 Low Conf</span>
                                <span class="card-val bad">${{low}} (${{pctLow}}%)</span>
                            </div>
                            <div style="margin-top:10px;background:rgba(255,255,255,0.08);
                                border-radius:6px;height:8px;overflow:hidden;display:flex;">
                                <div style="width:${{pctHigh}}%;background:#2ecc71;"></div>
                                <div style="width:${{pctMid}}%;background:#f39c12;"></div>
                                <div style="width:${{pctLow}}%;background:#e74c3c;"></div>
                            </div>
                        `;
                        cardsRow.appendChild(card);
                    }});
                    </script>
                    </body></html>
                    """

                    st.components.v1.html(heatmap_html, height=820, scrolling=True)

                    st.markdown("---")

                    # ── Save button ───────────────────────────────────────────
                    st.subheader("💾 Save This Analysis")
                    save_label = st.text_input(
                        "Analysis label/name (optional):",
                        placeholder="e.g. Week 1 Field Run",
                        key="matrix_save_label"
                    )
                    if st.button("💾 Save Analysis to Database", type="primary", key="save_matrix_btn"):
                        try:
                            save_data = {
                                "label":         save_label or f"Analysis — {total_images} images",
                                "timestamp":     int(__import__('time').time() * 1000),
                                "generated_at":  __import__('datetime').datetime.now().isoformat(),
                                "total_images":  int(total_images),
                                "total_objects": int(total_objs),
                                "classes":       CLASS_NAMES_NORM,
                                "cooccurrence":  [[int(v) for v in row] for row in cooccur.tolist()],
                                "conf_matrix":   [[int(v) for v in row] for row in conf_matrix.tolist()],
                                "summary":       summary_data,
                            }
                            admin_db.reference("detection_analyses").push(save_data)
                            st.success("✅ Analysis saved successfully!")
                            st.cache_data.clear()
                        except Exception as e:
                            st.error(f"❌ Error saving: {e}")

            # ══════════════════════════════════════════════════════════════════
            # INNER TAB 2 — Class Frequency Bar Chart
            # ══════════════════════════════════════════════════════════════════
            with inner_tab2:
                st.subheader("📊 Class Frequency Distribution")
                st.caption("How many images each class appears in, sorted by frequency.")

                if not all_classes:
                    st.warning("No classes found.")
                else:
                    freq_json    = json.dumps([class_counts[c] for c in sorted_classes])
                    classes_json = json.dumps(sorted_classes)

                    bar_html = f"""
                    <!doctype html><html><head><meta charset="utf-8"/>
                    <style>
                        *{{box-sizing:border-box;margin:0;padding:0;font-family:Arial,sans-serif;}}
                        body{{background:transparent;padding:8px 0;}}
                        .bar-wrap{{width:100%;}}
                        .bar-row{{display:flex;align-items:center;margin-bottom:10px;gap:10px;}}
                        .bar-label{{min-width:160px;max-width:160px;font-size:12px;font-weight:600;
                            color:#333;text-align:right;white-space:nowrap;overflow:hidden;
                            text-overflow:ellipsis;}}
                        .bar-track{{flex:1;background:#f0f0f0;border-radius:6px;height:28px;
                            overflow:hidden;position:relative;}}
                        .bar-fill{{height:100%;border-radius:6px;background:linear-gradient(90deg,#1976d2,#42a5f5);
                            transition:width 0.6s ease;display:flex;align-items:center;
                            justify-content:flex-end;padding-right:8px;min-width:2px;}}
                        .bar-val{{font-size:12px;font-weight:700;color:white;white-space:nowrap;}}
                        .bar-val-outside{{font-size:12px;font-weight:700;color:#555;
                            position:absolute;right:-40px;top:50%;transform:translateY(-50%);}}
                        .tooltip{{position:fixed;background:rgba(0,0,0,0.85);color:white;
                            padding:6px 12px;border-radius:8px;font-size:12px;
                            pointer-events:none;display:none;z-index:999;}}
                    </style>
                    </head>
                    <body>
                    <div class="tooltip" id="tip2"></div>
                    <div class="bar-wrap" id="bars"></div>
                    <script>
                    const CLASSES = {classes_json};
                    const COUNTS  = {freq_json};
                    const maxCount = Math.max(...COUNTS, 1);
                    const tip2 = document.getElementById('tip2');
                    const wrap = document.getElementById('bars');

                    CLASSES.forEach((cls, i) => {{
                        const pct = Math.round((COUNTS[i]/maxCount)*100);
                        const div = document.createElement('div');
                        div.className = 'bar-row';
                        div.innerHTML = `
                            <div class="bar-label" title="${{cls}}">${{cls}}</div>
                            <div class="bar-track"
                                onmousemove="showT(event,'${{cls}}',${{COUNTS[i]}})"
                                onmouseleave="hideT()">
                                <div class="bar-fill" style="width:${{pct}}%">
                                    ${{pct>15?`<span class="bar-val">${{COUNTS[i]}}</span>`:''}}
                                </div>
                                ${{pct<=15?`<span class="bar-val-outside">${{COUNTS[i]}}</span>`:''}}
                            </div>
                        `;
                        wrap.appendChild(div);
                    }});

                    function showT(e,cls,count){{
                        tip2.style.display='block';
                        tip2.style.left=(e.clientX+14)+'px';
                        tip2.style.top=(e.clientY-10)+'px';
                        tip2.innerHTML=`<b>${{cls}}</b><br>Detected in <b>${{count}}</b> image(s)`;
                    }}
                    function hideT(){{ tip2.style.display='none'; }}
                    </script>
                    </body></html>
                    """

                    bar_height = max(200, min(1000, 60 + len(all_classes) * 42))
                    st.components.v1.html(bar_html, height=bar_height, scrolling=True)

            # ══════════════════════════════════════════════════════════════════
            # INNER TAB 3 — Saved Matrices
            # ══════════════════════════════════════════════════════════════════
            with inner_tab3:
                st.subheader("💾 Saved Matrices")

                saved_matrices = fetch_saved_matrices()

                if not saved_matrices:
                    st.info("No saved matrices yet. Generate one in the 'Co-occurrence Heatmap' tab and click Save.")
                else:
                    st.write(f"**{len(saved_matrices)} saved matrix/matrices found.**")
                    st.markdown("---")

                    for m in saved_matrices:
                        mid          = m.get("id", "")
                        mlabel       = m.get("label", "Unnamed")
                        mtime        = m.get("timestamp", 0)
                        mgenerated   = m.get("generated_at", "")
                        mtotal_img   = m.get("total_images", 0)
                        mtotal_cls   = m.get("total_classes", 0)
                        mclasses     = m.get("classes", [])
                        mmatrix      = m.get("matrix", [])
                        mclass_counts= m.get("class_counts", {})

                        try:
                            dt_str = __import__('datetime').datetime.fromtimestamp(
                                mtime / 1000
                            ).strftime("%b %d, %Y at %H:%M")
                        except:
                            dt_str = mgenerated or "N/A"

                        with st.expander(f"📊 {mlabel}  —  {dt_str}", expanded=False):
                            sm1, sm2, sm3 = st.columns(3)
                            sm1.metric("Images Analysed", mtotal_img)
                            sm2.metric("Classes",         mtotal_cls)
                            sm3.metric("Generated",       dt_str)

                            if mclasses and mmatrix:
                                mn         = len(mclasses)
                                mmat_np    = np.array(mmatrix)
                                mmaxVal    = int(mmat_np.max()) if mmat_np.size > 0 else 1

                                saved_matrix_json  = json.dumps(mmatrix)
                                saved_classes_json = json.dumps(mclasses)

                                saved_heatmap_html = f"""
                                <!doctype html><html><head><meta charset="utf-8"/>
                                <style>
                                    *{{box-sizing:border-box;margin:0;padding:0;font-family:Arial,sans-serif;}}
                                    body{{background:transparent;padding:8px;overflow-x:auto;}}
                                    table{{border-collapse:collapse;}}
                                    th{{font-size:11px;font-weight:700;color:#444;padding:4px 6px;white-space:nowrap;}}
                                    th.row-header{{text-align:right;min-width:100px;max-width:140px;
                                        font-size:11px;color:#333;padding-right:8px;}}
                                    th.col-header{{writing-mode:vertical-rl;text-orientation:mixed;
                                        transform:rotate(180deg);height:90px;vertical-align:bottom;
                                        text-align:left;padding-bottom:4px;}}
                                    td{{width:36px;height:36px;text-align:center;vertical-align:middle;
                                        font-size:11px;font-weight:600;border:1px solid rgba(255,255,255,0.3);
                                        border-radius:2px;}}
                                    .tooltip{{position:fixed;background:rgba(0,0,0,0.85);color:white;
                                        padding:7px 12px;border-radius:8px;font-size:12px;
                                        pointer-events:none;display:none;z-index:999;line-height:1.5;}}
                                </style>
                                </head><body>
                                <div class="tooltip" id="stip_{mid}"></div>
                                <div style="overflow-x:auto;">
                                <table id="stable_{mid}"></table>
                                </div>
                                <script>
                                (function(){{
                                    const MATRIX  = {saved_matrix_json};
                                    const CLASSES = {saved_classes_json};
                                    const maxVal  = {mmaxVal} || 1;
                                    const n = CLASSES.length;
                                    const table = document.getElementById('stable_{mid}');
                                    const tip   = document.getElementById('stip_{mid}');

                                    function interp(val){{
                                        const t=val/maxVal;
                                        return `rgb(${{Math.round(255-t*230)}},${{Math.round(255-t*137)}},${{Math.round(255-t*45)}})`;
                                    }}
                                    function tc(val){{ return (val/maxVal)>0.5?'white':'#222'; }}

                                    let h='<tr><th class="row-header">↓ Row / Col →</th>';
                                    CLASSES.forEach(c=>{{ h+=`<th class="col-header" title="${{c}}">${{c}}</th>`; }});
                                    h+='</tr>';
                                    table.innerHTML=h;

                                    CLASSES.forEach((r,i)=>{{
                                        let row=`<tr><th class="row-header" title="${{r}}">${{r}}</th>`;
                                        CLASSES.forEach((c,j)=>{{
                                            const v=MATRIX[i][j];
                                            const bg=v===0?'#f5f5f5':interp(v);
                                            const diag=i===j;
                                            row+=`<td style="background:${{bg}};color:${{tc(v)}};
                                                border:${{diag?'2px solid #1976d2':'1px solid rgba(255,255,255,0.3)}};"
                                                onmousemove="(function(e){{
                                                    var t=document.getElementById('stip_{mid}');
                                                    t.style.display='block';
                                                    t.style.left=(e.clientX+14)+'px';
                                                    t.style.top=(e.clientY-10)+'px';
                                                    t.innerHTML='<b>${{r}}</b>'+('{mid}'&&true?(' + <b>${{c}}</b>'):'')+'<br>Count: <b>${{v}}</b>';
                                                }})(event)"
                                                onmouseleave="document.getElementById('stip_{mid}').style.display='none';"
                                            >${{v===0?'':v}}</td>`;
                                        }});
                                        row+='</tr>';
                                        table.innerHTML+=row;
                                    }});
                                }})();
                                </script>
                                </body></html>
                                """

                                saved_h = max(250, min(800, 100 + mn * 40))
                                st.components.v1.html(saved_heatmap_html, height=saved_h, scrolling=True)

                                # Class frequency for this saved matrix
                                if mclass_counts:
                                    st.markdown("**Class counts in this snapshot:**")
                                    sorted_saved = sorted(
                                        mclass_counts.items(),
                                        key=lambda x: x[1],
                                        reverse=True
                                    )
                                    freq_df = pd.DataFrame(sorted_saved, columns=["Class", "Image Count"])
                                    st.dataframe(freq_df, use_container_width=True, hide_index=True)

                            # ── Delete button ──────────────────────────────────
                            st.markdown("---")
                            col_del, col_sp = st.columns([1, 4])
                            with col_del:
                                if st.button(
                                    "🗑️ Delete This Matrix",
                                    key=f"del_matrix_{mid}",
                                    type="secondary"
                                ):
                                    try:
                                        admin_db.reference(f"confusion_matrices/{mid}").delete()
                                        st.success("✅ Matrix deleted!")
                                        st.cache_data.clear()
                                        time.sleep(0.5)
                                        st.rerun()
                                    except Exception as e:
                                        st.error(f"❌ Error: {e}")                        
st.caption("Made in Pakistan 🇵🇰 | AI Trash Detection Dashboard")
    