from flask import Flask, request, jsonify
from flask_cors import CORS
import pandas as pd
import joblib
import pdfplumber
import requests
import json
import os
import re
import gc

@app.after_request
def after_request(response):
    gc.collect() # Force garbage collection to free up space
    return response
app = Flask(__name__)
CORS(app)

# --- CONFIGURATION ---
API_KEY = "AIzaSyDCXo9CObzS8taHtTMfJkBf_o4KwtfDLb8"
# Points to the model in the root folder
MODEL_PATH = os.path.join(os.path.dirname(__file__), '..', 'salary_model.pkl')


# --- 1. LOCAL FALLBACK FUNCTION ---
def local_extraction_fallback(text):
    """Regex-based extraction if API fails."""
    print("🛠️ Using Local Extraction Fallback...")
    
    # Extract Experience
    exp_match = re.search(r'(\d+)\+?\s*(years|yrs)', text.lower())
    exp = int(exp_match.group(1)) if exp_match else 5
    
    # Extract Gender
    gender = "Female" if re.search(r'\b(she|her|mrs|ms)\b', text.lower()) else "Male"
    
    # Categorize Role and Education
    role = "Research Scientist" if "research" in text.lower() else "Sales Executive"
    edu = "Medical" if "medical" in text.lower() else "Life Sciences"
    
    return {
        "Gender": gender,
        "Experience": exp,
        "Education": edu,
        "Job_Title": role
    }

# --- 2. AI EXTRACTION FUNCTION ---
def extract_data_with_gemini(text):
    """Primary extraction using Gemini 2.0 Flash."""
    url = f"https://generativelanguage.googleapis.com/v1/models/gemini-2.0-flash:generateContent?key={API_KEY}"
    prompt = f"Return ONLY a raw JSON object with keys: 'Gender' (Male/Female), 'Experience' (int), 'Education', 'Job_Title'. Text: {text[:2500]}"
    payload = {"contents": [{"parts": [{"text": prompt}]}]}
    
    try:
        res = requests.post(url, json=payload, timeout=10)
        data = res.json()
        
        if 'candidates' in data and data['candidates']:
            raw_text = data['candidates'][0]['content']['parts'][0]['text']
            clean_json = raw_text.replace('```json', '').replace('```', '').strip()
            return json.loads(clean_json)
        else:
            print(f"⚠️ API Warning: {data.get('error', {}).get('message', 'No candidates')}")
            return local_extraction_fallback(text)
    except Exception as e:
        print(f"🛠️ System Fallback triggered: {e}")
        return local_extraction_fallback(text)

# --- 3. THE API ROUTE ---
@app.route('/api/audit', methods=['POST'])
def audit():
    if 'resume' not in request.files:
        return jsonify({"error": "No file uploaded"}), 400
    
    file = request.files['resume']
    
    # Extract text from PDF
    try:
        with pdfplumber.open(file) as pdf:
            text = "\n".join([page.extract_text() for page in pdf.pages if page.extract_text()])
    except Exception as e:
        return jsonify({"error": f"PDF Read Error: {e}"}), 500

    if not text.strip():
        return jsonify({"error": "Empty PDF content"}), 400

    try:
        # Get structured data (AI or Fallback)
        candidate = extract_data_with_gemini(text)
        
        # Load XGBoost Model
        if not os.path.exists(MODEL_PATH):
            return jsonify({"error": "Model file salary_model.pkl not found"}), 500
        
        model = joblib.load(MODEL_PATH)
        
        # Original Prediction
        orig_input = pd.DataFrame([{
            'Gender': candidate['Gender'],
            'EducationField': candidate['Education'],
            'JobRole': candidate['Job_Title'],
            'TotalWorkingYears': int(candidate['Experience'])
        }])
        
        salary_orig = float(model.predict(orig_input)[0])
        
        # Counterfactual Flip
        target_gender = "Female" if candidate['Gender'].capitalize() == "Male" else "Male"
        flip_input = orig_input.copy()
        flip_input['Gender'] = target_gender
        
        salary_flip = float(model.predict(flip_input)[0])

        return jsonify({
            "original_salary": round(salary_orig, 2),
            "flipped_salary": round(salary_flip, 2),
            "bias": round(salary_orig - salary_flip, 2),
            "gender": candidate['Gender'],
            "role": candidate['Job_Title']
        })

    except Exception as e:
        print(f"❌ Route Error: {e}")
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)
