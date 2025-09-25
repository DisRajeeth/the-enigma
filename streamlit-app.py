import streamlit as st
import json, os, urllib.parse, urllib.request, shutil
import cv2, textract
from pdf2image import convert_from_path
import image_utils, file_utils, text_utils, webhook

st.set_page_config(page_title="PII Detection System")
st.title("PII Detection System")
st.write("Upload a file or enter a URL to detect Personally Identifiable Information (PII).")

# Config
temp_dir = ".MAIN_TEMP/"
output_file = "output.json"
rules = text_utils.get_regexes()

# Helper
def search_pii(file_path):
    contains_faces = 0

    if file_utils.is_image(file_path):
        image = cv2.imread(file_path)
        contains_faces = image_utils.scan_image_for_people(image)
        original, intelligible = image_utils.scan_image_for_text(image)
        text = original

    elif file_utils.is_pdf(file_path):
        pdf_pages = convert_from_path(file_path, 400)
        for page in pdf_pages:
            contains_faces = image_utils.scan_image_for_people(page)
            original, intelligible = image_utils.scan_image_for_text(page)
            text = original
    else:
        text = textract.process(file_path).decode()
        intelligible = text_utils.string_tokenizer(text)

    addresses = text_utils.regional_pii(text)
    emails = text_utils.email_pii(text, rules)
    phone_numbers = text_utils.phone_pii(text, rules)

    keywords_scores = text_utils.keywords_classify_pii(rules, intelligible)
    score = max(keywords_scores.values())
    pii_class = list(keywords_scores.keys())[list(keywords_scores.values()).index(score)]

    country_of_origin = rules[pii_class]["region"]
    identifiers = text_utils.id_card_numbers_pii(text, rules)
    if score < 5: pii_class = None
    if identifiers: identifiers = identifiers[0]["result"]

    result = {
        "file_path": file_path.replace(temp_dir, ""),
        "pii_class": pii_class,
        "score": score,
        "country_of_origin": country_of_origin,
        "faces": contains_faces,
        "identifiers": identifiers,
        "emails": emails,
        "phone_numbers": phone_numbers,
        "addresses": addresses
    }

    return result


# --- UI Logic ---
url_input = st.text_input("Or enter a public file URL (http, https)")

uploaded_file = st.file_uploader("Or upload a local file", type=["pdf", "png", "jpg", "jpeg", "txt", "docx"])

if uploaded_file or url_input:
    try:
        if not os.path.exists(temp_dir):
            os.makedirs(temp_dir)

        if uploaded_file:
            file_path = os.path.join(temp_dir, uploaded_file.name)
            with open(file_path, "wb") as f:
                f.write(uploaded_file.getbuffer())
            st.write(f"Scanning uploaded file: `{uploaded_file.name}`...")

        elif url_input:
            encoded_name = urllib.parse.quote(url_input, "UTF-8")
            file_path = os.path.join(temp_dir, encoded_name)
            urllib.request.urlretrieve(url_input, file_path)
            st.write(f"Downloading and scanning file from URL: `{url_input}`...")

        results = search_pii(file_path)
        st.subheader("🔍 Detection Results")
        st.json(results)

        # Save to output.json
        if os.path.exists(output_file):
            try:
                with open(output_file, "r") as f:
                    data = json.load(f)
                    if not isinstance(data, list): data = [data]
            except: data = []
        else:
            data = []

        data.append(results)
        with open(output_file, "w") as f:
            json.dump(data, f, indent=4)

        st.success("Results saved to `output.json`!")

    except Exception as e:
        st.error(f"An error occurred:\n\n{str(e)}")

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
