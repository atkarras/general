import streamlit as st
import requests
import xml.etree.ElementTree as ET
from urllib.parse import quote

# Endpoints
LUMINAPI_BASE = "https://diavgeia.gov.gr/luminapi"
EXPORT_URL = f"{LUMINAPI_BASE}/api/search/export"
DECISION_URL = f"{LUMINAPI_BASE}/api/decisions"  # /{ada}

# Τα keywords σου (σταθερά)
KEYWORDS = [
    "ΕΚΤΥΠΩΣΕΙΣ",
    "ΓΡΑΦΙΣΤΙΚΑ",
    "ΓΡΑΦΙΣΤΙΚΟΣ ΣΧΕΔΙΑΣΜΟΣ",
    "ΛΟΓΟΤΥΠΟ",
]

def build_query(search_in="subject"):
    # OR query με quotes για ασφάλεια (ιδίως για φράσεις)
    terms = " OR ".join([f'"{k}"' for k in KEYWORDS])
    if search_in == "subject":
        return f'subject:({terms})'
    return f'({terms})'  # πιο “γενικό” search

def safe_get(url, params=None, timeout=25):
    r = requests.get(url, params=params, timeout=timeout, headers={"Accept": "*/*"})
    r.raise_for_status()
    return r

def parse_export_xml(xml_text):
    root = ET.fromstring(xml_text)
    results = []
    for d in root.findall(".//decision"):
        results.append({
            "ada": (d.findtext("ada") or "").strip(),
            "subject": (d.findtext("subject") or "").strip(),
            "date": (d.findtext("submissionTimestamp") or d.findtext("submissionDate") or "").strip(),
            "document_url": (d.findtext("documentUrl") or "").strip(),
        })
    return results

st.set_page_config(page_title="ΔΙΑΥΓΕΙΑ • Graphics/Print Leads", layout="wide")
st.title("ΔΙΑΥΓΕΙΑ • Αναζήτηση για Εκτυπώσεις / Γραφιστικά / Λογότυπο")

with st.expander("Keywords που ψάχνει πάντα", expanded=True):
    st.write(", ".join([f"**{k}**" for k in KEYWORDS]))

tab1, tab2 = st.tabs(["Αναζήτηση (λίστα)", "Ανάκτηση με ΑΔΑ (fallback)"])

with tab1:
    st.subheader("Αναζήτηση")
    col1, col2, col3, col4 = st.columns([1.2, 1, 1, 1])

    with col1:
        search_in = st.selectbox("Πού να ψάχνει;", ["subject", "anywhere"], index=0,
                                 help='subject = στο "Θέμα". anywhere = πιο γενικό, μπορεί να φέρνει περισσότερα.')
    with col2:
        sort = st.selectbox("Ταξινόμηση", ["recent", "relevance"], index=0)
    with col3:
        size = st.number_input("Max αποτελέσματα", min_value=1, max_value=200, value=50, step=1)
    with col4:
        wt = st.selectbox("Format", ["xml"], index=0)

    st.caption("Προαιρετικά φίλτρα (άφησέ τα κενά αν δεν τα χρειάζεσαι).")
    f1, f2 = st.columns(2)
    with f1:
        org_uid = st.text_input("Organization UID (π.χ. 15)", value="").strip()
    with f2:
        from_date = st.text_input('Από ημερομηνία (π.χ. 2024-01-01)', value="").strip()

    q = build_query(search_in=search_in)

    # Χτίζουμε extra φίλτρα αν δοθούν
    if org_uid:
        q = f'{q} AND organizationUid:"{org_uid}"'
    if from_date:
        # Συνήθως παίζει κάτι τύπου submissionTimestamp:[DATE TO *]
        # Αν δεν υποστηρίζεται σε κάποια εγκατάσταση, απλώς αφαιρείται.
        q = f'{q} AND submissionTimestamp:[{from_date}T00:00:00Z TO *]'

    st.code(q)

    if st.button("Αναζήτηση", type="primary"):
        try:
            params = {"q": q, "sort": sort, "wt": wt, "size": int(size)}
            r = safe_get(EXPORT_URL, params=params)
            results = parse_export_xml(r.text)

            st.write(f"Βρέθηκαν: **{len(results)}**")
            if not results:
                st.info("Δεν επέστρεψε αποτελέσματα (ή η αναζήτηση είναι προσωρινά περιορισμένη). Δοκίμασε το tab με ΑΔΑ.")

            for item in results:
                with st.container(border=True):
                    left, right = st.columns([4, 1.2])
                    with left:
                        st.write(f"**{item['ada'] or '-'}** — {item['subject'] or ''}")
                        if item["date"]:
                            st.caption(item["date"])
                    with right:
                        if item["document_url"]:
                            st.link_button("Άνοιγμα PDF", item["document_url"])
        except Exception as e:
            st.error(f"Σφάλμα: {e}")
            st.info("Αν η ΔΙΑΥΓΕΙΑ έχει περιορίσει προσωρινά τη γενική αναζήτηση, χρησιμοποίησε το tab 'Ανάκτηση με ΑΔΑ'.")

with tab2:
    st.subheader("Ανάκτηση με ΑΔΑ")
    ada = st.text_input("Δώσε ΑΔΑ", value="").strip()

    if st.button("Φέρε πράξη", disabled=not ada):
        try:
            r = safe_get(f"{DECISION_URL}/{quote(ada)}")
            data = r.json()

            st.success("OK")
            st.write("**ΑΔΑ:**", data.get("ada"))
            st.write("**Θέμα:**", data.get("subject"))
            st.write("**Ημ/νία ανάρτησης:**", data.get("submissionTimestamp") or data.get("submissionDate"))

            doc_url = data.get("documentUrl")
            if doc_url:
                st.link_button("Άνοιγμα PDF", doc_url)

            st.divider()
            st.json(data)
        except Exception as e:
            st.error(f"Σφάλμα: {e}")
