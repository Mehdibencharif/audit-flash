# ==== IMPORTS ====
import streamlit as st
from datetime import date
from fpdf import FPDF
from fpdf.enums import XPos, YPos
import io, re, os, json, hashlib, uuid, smtplib, html
import pandas as pd
from email.message import EmailMessage
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import requests
import urllib.parse
from io import BytesIO

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ==== CONFIG ====
st.set_page_config(
    page_title="Audit Flash – Soteck Clauger",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)



# ── Supabase (optionnel) ──────────────────────
SUPABASE_OK = False
sb = None
SB_BUCKET = "audit-flash"
try:
    SB_BUCKET = st.secrets.get("SUPABASE_BUCKET", SB_BUCKET) or SB_BUCKET
except Exception:
    pass
try:
    _url = st.secrets.get("SUPABASE_URL", "")
    _key = st.secrets.get("SUPABASE_KEY", "")
    if _url and _key:
        from supabase import create_client, Client
        @st.cache_resource
        def _sb_client():
            return create_client(_url, _key)
        sb = _sb_client()
        SUPABASE_OK = True
except Exception:
    pass

# ── Init session ──────────────────────────────
for _k, _v in [("langue", "Français"), ("ui_theme", "Clair"), ("chatbot_response", "")]:
    if _k not in st.session_state:
        st.session_state[_k] = _v

# ── Palette selon thème ───────────────────────
P      = "#cddc39"
P_DARK = "#afb42b"

if st.session_state["ui_theme"] == "Clair":
    BG      = "#f5f7fa"
    SURFACE = "#ffffff"
    BORDER  = "rgba(0,0,0,0.09)"
    TEXT    = "#1e2a38"
    TEXT2   = "#5a6a7a"
    TEXT3   = "#9aaabb"
    INPUT   = "#ffffff"
    SB_BG   = "#ffffff"
    INFO_BG = "#eaf4ff"
    INFO_BD = "rgba(56,139,220,0.3)"
    INFO_TX = "#185fa5"
else:
    BG      = "#0d1b2e"
    SURFACE = "#152036"
    BORDER  = "rgba(255,255,255,0.08)"
    TEXT    = "#e8edf5"
    TEXT2   = "#8fa8c0"
    TEXT3   = "#4a6070"
    INPUT   = "#1a2d47"
    SB_BG   = "#0b1628"
    INFO_BG = "#0c2540"
    INFO_BD = "rgba(56,139,220,0.25)"
    INFO_TX = "#85b7eb"

# ── CSS global ────────────────────────────────
st.markdown(f"""
<style>
*, *::before, *::after {{ box-sizing: border-box; }}
.stApp {{
    background: {BG} !important;
    color: {TEXT} !important;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    font-size: 14px;
}}
.stApp p, .stApp li, .stApp span, .stApp label,
.stApp h1, .stApp h2, .stApp h3, .stApp h4 {{
    color: {TEXT} !important;
}}

/* Sidebar */
section[data-testid="stSidebar"] {{
    width: 300px !important;
    background: {SB_BG} !important;
    border-right: 0.5px solid {BORDER};
}}

/* Inputs */
.stTextInput > div > div > input,
.stTextArea > div > div > textarea {{
    background: {INPUT} !important;
    border: 0.5px solid {BORDER} !important;
    border-radius: 7px !important;
    color: {TEXT} !important;
    font-size: 13px !important;
}}
.stTextInput > div > div > input:focus,
.stTextArea > div > div > textarea:focus {{
    border-color: {P} !important;
    box-shadow: 0 0 0 3px {P}30 !important;
    outline: none !important;
}}
div[data-testid="stDateInput"] input {{
    background: {INPUT} !important;
    border: 0.5px solid {BORDER} !important;
    border-radius: 7px !important;
    color: {TEXT} !important;
}}
.stTextInput label, .stTextArea label,
.stDateInput label, .stFileUploader label,
.stCheckbox label, .stSlider label {{
    font-size: 12px !important;
    color: {TEXT2} !important;
    font-weight: 400 !important;
}}

/* Boutons principaux */
div.stButton > button {{
    background: {P} !important;
    color: #1a1a1a !important;
    border: none !important;
    border-radius: 7px !important;
    padding: 8px 18px !important;
    font-size: 13px !important;
    font-weight: 600 !important;
}}
div.stButton > button:hover {{
    background: {P_DARK} !important;
}}
/* Boutons secondaires */
div.stButton > button[kind="secondary"],
div.stButton > button[data-testid="baseButton-secondary"] {{
    background: {SURFACE} !important;
    color: {TEXT2} !important;
    border: 0.5px solid {BORDER} !important;
}}
/* Bouton ✕ effacer (petit bouton sidebar) */
section[data-testid="stSidebar"] div.stButton > button {{
    background: {SURFACE} !important;
    color: {TEXT} !important;
    border: 0.5px solid {BORDER} !important;
    font-size: 12px !important;
    padding: 6px 10px !important;
}}
section[data-testid="stSidebar"] div.stButton > button[type="primary"],
section[data-testid="stSidebar"] div.stButton > button[kind="primary"] {{
    background: {P} !important;
    color: #1a1a1a !important;
    border: none !important;
}}
/* Link buttons sidebar */
section[data-testid="stSidebar"] a[data-testid="stLinkButton"] {{
    background: {SURFACE} !important;
    color: {TEXT} !important;
    border: 0.5px solid {BORDER} !important;
    border-radius: 7px !important;
    font-size: 12px !important;
    padding: 6px 10px !important;
    text-decoration: none !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
}}
div.stDownloadButton > button {{
    background: {SURFACE} !important;
    color: {TEXT} !important;
    border: 0.5px solid {BORDER} !important;
    border-radius: 7px !important;
    font-size: 13px !important;
    font-weight: 500 !important;
}}
div.stDownloadButton > button:hover {{
    border-color: {P} !important;
    background: {P}15 !important;
}}

/* Expanders — flèche à gauche, zéro chevauchement */
.stExpander {{
    background: {SURFACE} !important;
    border: 1px solid {BORDER} !important;
    border-radius: 10px !important;
    overflow: hidden !important;
    margin-bottom: 4px !important;
    box-shadow: 0 1px 3px rgba(0,0,0,0.04) !important;
}}
.stExpander summary {{
    display: flex !important;
    flex-direction: row-reverse !important;
    justify-content: flex-end !important;
    align-items: center !important;
    gap: 8px !important;
    padding: 11px 16px !important;
    font-size: 13px !important;
    font-weight: 500 !important;
    color: {TEXT} !important;
    cursor: pointer !important;
}}
.stExpander summary svg {{
    color: {P} !important;
    fill: {P} !important;
    width: 14px !important;
    height: 14px !important;
    flex-shrink: 0 !important;
    order: -1 !important;
}}
.stExpander summary p,
.stExpander summary span {{
    margin: 0 !important;
    padding: 0 !important;
    font-size: 13px !important;
    font-weight: 500 !important;
    color: {TEXT} !important;
}}

/* Tabs */
.stTabs [data-baseweb="tab-list"] {{
    background: {BG} !important;
    border-bottom: 0.5px solid {BORDER} !important;
    gap: 0 !important;
    padding: 0 4px;
}}
.stTabs [data-baseweb="tab"] {{
    font-size: 12px !important;
    color: {TEXT2} !important;
    padding: 8px 14px !important;
    border-bottom: 2px solid transparent !important;
    background: transparent !important;
}}
.stTabs [aria-selected="true"] {{
    color: {TEXT} !important;
    border-bottom-color: {P} !important;
    font-weight: 600 !important;
}}
.stTabs [data-baseweb="tab-panel"] {{
    background: {SURFACE} !important;
    padding: 12px !important;
    border-radius: 0 0 8px 8px;
}}

/* Sliders */
.stSlider > div > div > div > div {{ background: {P} !important; }}

/* Data editor */
.stDataEditor, .stDataFrame {{
    border: 0.5px solid {BORDER} !important;
    border-radius: 7px !important;
}}

/* Alertes / info */
.stAlert {{ border-radius: 8px !important; font-size: 13px !important; }}
hr {{ border-color: {BORDER} !important; }}
.stCaption {{ color: {TEXT3} !important; font-size: 11px !important; }}
a {{ color: {P} !important; }}
a:hover {{ color: {P_DARK} !important; }}
#MainMenu, footer, header {{ visibility: hidden; }}

/* Sidebar — toujours ouverte, bouton fermeture masqué */
button[data-testid="collapsedControl"] {{ display: none !important; }}
section[data-testid="stSidebar"] {{
    transform: translateX(0) !important;
    visibility: visible !important;
    min-width: 280px !important;
    max-width: 300px !important;
}}

/* Composants custom */
.info-banner {{
    background: {INFO_BG}; border: 0.5px solid {INFO_BD};
    border-radius: 8px; padding: 10px 14px;
    font-size: 12px; color: {INFO_TX}; margin-bottom: 8px;
}}
.sommaire {{
    background: {SURFACE}; border: 0.5px solid {BORDER};
    border-radius: 10px; padding: 12px 16px; margin-bottom: 12px;
}}
.sommaire-lbl {{
    font-size: 10px; text-transform: uppercase;
    letter-spacing: 0.07em; color: {TEXT3}; margin-bottom: 8px;
}}
.sommaire-items {{ display: flex; flex-wrap: wrap; gap: 6px; }}
.s-badge {{
    display: inline-flex; align-items: center; gap: 5px;
    padding: 4px 10px; border-radius: 999px;
    background: {BG}; border: 0.5px solid {BORDER};
    font-size: 12px; color: {TEXT2};
    text-decoration: none;
}}
.s-badge:hover {{ border-color: {P}; color: {TEXT}; }}
.s-num {{
    width: 16px; height: 16px; background: {P}; color: #333;
    border-radius: 50%; font-size: 9px; font-weight: 700;
    display: inline-flex; align-items: center; justify-content: center;
    flex-shrink: 0;
}}
.page-header {{
    display: flex; align-items: center; justify-content: space-between;
    padding-bottom: 14px; border-bottom: 0.5px solid {BORDER};
    margin-bottom: 14px;
}}
.page-title {{
    font-size: 18px; font-weight: 600; color: {TEXT};
    display: flex; align-items: center; gap: 9px;
}}
.page-dot {{
    width: 10px; height: 10px; background: {P}; border-radius: 50%;
    display: inline-block;
}}
.page-sub {{ font-size: 12px; color: {TEXT3}; margin-top: 3px; }}
.logo-box {{
    height: 30px; padding: 0 12px; background: {SURFACE};
    border-radius: 6px; border: 0.5px solid {BORDER};
    display: inline-flex; align-items: center;
    font-size: 11px; color: {TEXT3};
}}
.sb-link {{
    background: {SURFACE}; border: 0.5px solid {BORDER};
    border-radius: 10px; padding: 10px 12px;
    display: flex; flex-direction: column; gap: 6px;
    margin-top: 4px;
}}
.sb-link-label {{
    font-size: 10px; color: {TEXT3}; text-transform: uppercase;
    letter-spacing: 0.06em; display: flex; align-items: center; gap: 5px;
}}
.sb-link-label::before {{
    content: ""; width: 6px; height: 6px;
    background: {P}; border-radius: 50%; flex-shrink: 0;
}}
.sb-link-url {{
    font-size: 10px; font-family: monospace; color: {TEXT2};
    background: {BG}; padding: 5px 7px; border-radius: 5px;
    border: 0.5px solid {BORDER}; word-break: break-all;
}}
.sb-chat {{
    background: {SURFACE}; border: 0.5px solid {BORDER};
    border-radius: 10px; padding: 12px;
}}
.sb-chat-header {{
    font-size: 12px; font-weight: 600; color: {TEXT};
    display: flex; align-items: center; gap: 7px;
    margin-bottom: 8px;
}}
.sb-chat-header::before {{
    content: ""; width: 8px; height: 8px;
    background: {P}; border-radius: 50%; flex-shrink: 0;
}}
.chat-response {{
    background: {BG}; border: 0.5px solid {BORDER};
    border-left: 3px solid {P}; border-radius: 6px;
    padding: 10px 12px; font-size: 12px; line-height: 1.6;
    color: {TEXT}; margin-top: 6px;
}}
.sb-section-label {{
    font-size: 10px; text-transform: uppercase;
    letter-spacing: 0.07em; color: {TEXT3};
    margin-bottom: 4px; margin-top: 2px;
}}
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────
# TRADUCTIONS
# ─────────────────────────────────────────────
T = {
"fr": dict(
    label_client_nom="Nom du client *", aide_client_nom="Ex: Biscuits Leclerc",
    label_site_nom="Nom du site *", label_adresse="Adresse", label_ville="Ville",
    label_province="Province", label_code_postal="Code postal",
    label_neq="NEQ (Québec)", help_neq="10 chiffres, ex : 1140007365",
    label_nom="Prénom et Nom", label_mail="Courriel", label_tel="Téléphone",
    label_ext="Extension", label_date="Date de remplissage",
    help_mail="Format : exemple@domaine.com", help_tel="10 chiffres recommandés",
    sous_ee="Contact Efficacité Énergétique",
    sous_maint="Contact Maintenance (externe)",
    titre_rempli="Personne ayant rempli le formulaire",
    sous_sign="Signataire autorisé",
    aucun_eq="Aucun équipement saisi",
    label_felec="Factures électricité (1 à 3 ans)",
    label_fcomb="Factures Gaz / Mazout / Propane / Bois",
    label_fautres="Autres consommables (azote, eau, CO2…)",
    label_fpid="Plans d'aménagement et P&ID",
    label_temps="Temps de fonctionnement (heures/an)",
    fichiers="Fichiers téléversés",
    label_ges="Objectif de réduction GES (%)", help_ges="Ex : 20",
    label_eco="Économie d'énergie", label_prod="Productivité accrue",
    label_roi="ROI visé", label_rempl="Remplacement d'équipement prévu",
    label_invest="Investissement prévu (montant et date)", label_autres_obj="Autres objectifs",
    tab_chaud="Chaudières", tab_frigo="Frigo", tab_comp="Compresseurs",
    tab_dep="Dépoussiéreurs", tab_pompes="Pompes", tab_vent="Ventilation",
    tab_mach="Machines", tab_ecl="Éclairage", apercu="Aperçu :", label_nom_eq="Nom",
    label_type_chaudiere="Type", label_rendement_chaudiere="Rendement (%)",
    label_taille_chaudiere="Taille (BHP/BTU)", label_appoint_eau="Appoint eau",
    label_micro_modulation="Micro modulation ?", label_economiseur_chaudiere="Économiseur ?",
    label_capacite_frigo="Capacité", label_nom_frigorigenes="Réfrigérant",
    label_puissance_comp="Puissance (HP)", label_variation_vitesse="VFD ?",
    label_puissance_dep_hp="Puissance (HP)", label_vfd_dep="VFD ?", label_marque_dep="Marque",
    label_type_pompe="Type", label_puissance_pompe="Puissance (kW/HP)",
    label_rendement_pompe="Rendement (%)", label_vitesse_variable_pompe="VFD ?",
    label_type_ventilation="Type", label_puissance_ventilation="Puissance (kWh)",
    label_puissance_machine="Puissance (kW)", label_taux_utilisation="Utilisation (%)",
    label_rendement_machine="Rendement (%)", label_source_energie_machine="Source énergie",
    label_type_eclairage="Type", label_puissance_totale_eclairage="Puissance totale (kW)",
    label_heures_utilisation="Heures/jour",
    intro_prio="Notez de 0 (pas important) à 10 (très important).",
    label_p_ener="Réduction énergétique", help_p_ener="Économies globales.",
    label_p_roi="Retour sur investissement", help_p_roi="Importance d'un retour sur investissement rapide.",
    label_p_ges="Réduction GES", help_p_ges="Conformité et impact environnemental.",
    label_p_prod="Productivité et fiabilité", help_p_prod="Performance et disponibilité.",
    label_p_maint="Maintenance et durabilité", help_p_maint="Entretien et durée de vie.",
    titre_analyse="Analyse des priorités", warning_prio="Indiquez vos priorités.",
    r_ener="Énergie", r_roi="ROI", r_ges="GES", r_prod="Productivité", r_maint="Maintenance",
    label_controle="Contrôle et automatisation",
    label_maintenance="Maintenance préventive et corrective",
    label_ventilation="Ventilation industrielle",
    label_autres_svc="Autres services (précisez)",
    info_note="Vos données sont sauvegardées automatiquement. Utilisez le lien de reprise pour revenir plus tard.",
    btn_gen="Générer le PDF", btn_dl="Télécharger le PDF",
    err_missing="Veuillez remplir :", f_client="Nom du client", f_site="Nom du site", f_mail="Courriel EE",
    ok_pdf="PDF généré avec succès.",
    lbl_excel="Exporter en Excel", btn_excel="Télécharger Excel",
    btn_soumettre="Soumettre le formulaire",
    err_pdf="Veuillez d'abord générer le PDF.",
    ok_envoi="Formulaire soumis avec succès.",
),
"en": dict(
    label_client_nom="Client name *", aide_client_nom="E.g.: Acme Corp",
    label_site_nom="Site name *", label_adresse="Address", label_ville="City",
    label_province="Province", label_code_postal="Postal code",
    label_neq="NEQ (Québec)", help_neq="10 digits, e.g.: 1140007365",
    label_nom="First and Last Name", label_mail="Email", label_tel="Phone",
    label_ext="Extension", label_date="Date of completion",
    help_mail="Format: example@domain.com", help_tel="10 digits recommended",
    sous_ee="Energy Efficiency Contact",
    sous_maint="Maintenance Contact (external)",
    titre_rempli="Person who filled out this form",
    sous_sign="Authorized signatory",
    aucun_eq="No equipment entered",
    label_felec="Electricity bills (1 to 3 years)",
    label_fcomb="Gas / Fuel Oil / Propane / Wood bills",
    label_fautres="Other consumables (nitrogen, water, CO2…)",
    label_fpid="Site layout plans and P&ID",
    label_temps="Plant operating time (hours/year)",
    fichiers="Uploaded files",
    label_ges="GHG reduction target (%)", help_ges="Example: 20",
    label_eco="Energy savings", label_prod="Increased productivity",
    label_roi="Target ROI", label_rempl="Planned equipment replacement",
    label_invest="Planned investment (amount and date)", label_autres_obj="Other objectives",
    tab_chaud="Boilers", tab_frigo="Refrigeration", tab_comp="Compressors",
    tab_dep="Dust collectors", tab_pompes="Pumps", tab_vent="Ventilation",
    tab_mach="Machines", tab_ecl="Lighting", apercu="Preview:", label_nom_eq="Name",
    label_type_chaudiere="Type", label_rendement_chaudiere="Efficiency (%)",
    label_taille_chaudiere="Size (BHP/BTU)", label_appoint_eau="Make-up water",
    label_micro_modulation="Micro modulation?", label_economiseur_chaudiere="Economizer?",
    label_capacite_frigo="Capacity", label_nom_frigorigenes="Refrigerant",
    label_puissance_comp="Power (HP)", label_variation_vitesse="VFD?",
    label_puissance_dep_hp="Power (HP)", label_vfd_dep="VFD?", label_marque_dep="Brand",
    label_type_pompe="Type", label_puissance_pompe="Power (kW/HP)",
    label_rendement_pompe="Efficiency (%)", label_vitesse_variable_pompe="VFD?",
    label_type_ventilation="Type", label_puissance_ventilation="Power (kWh)",
    label_puissance_machine="Power (kW)", label_taux_utilisation="Utilization (%)",
    label_rendement_machine="Efficiency (%)", label_source_energie_machine="Energy source",
    label_type_eclairage="Type", label_puissance_totale_eclairage="Total power (kW)",
    label_heures_utilisation="Hours/day",
    intro_prio="Rate from 0 (not important) to 10 (very important).",
    label_p_ener="Energy reduction", help_p_ener="Overall energy savings.",
    label_p_roi="Return on investment", help_p_roi="Importance of a fast payback.",
    label_p_ges="GHG reduction", help_p_ges="Compliance and environmental impact.",
    label_p_prod="Productivity and reliability", help_p_prod="Performance and availability.",
    label_p_maint="Maintenance and durability", help_p_maint="Upkeep and equipment life.",
    titre_analyse="Priority analysis", warning_prio="Please set your priorities.",
    r_ener="Energy", r_roi="ROI", r_ges="GHG", r_prod="Productivity", r_maint="Maintenance",
    label_controle="Control and automation",
    label_maintenance="Preventive and corrective maintenance",
    label_ventilation="Industrial ventilation",
    label_autres_svc="Other desired services",
    info_note="Your data is automatically saved. Use the resume link to come back later.",
    btn_gen="Generate PDF", btn_dl="Download PDF",
    err_missing="Please fill in:", f_client="Client name", f_site="Site name", f_mail="EE email",
    ok_pdf="PDF generated successfully.",
    lbl_excel="Export to Excel", btn_excel="Download Excel",
    btn_soumettre="Submit form",
    err_pdf="Please generate the PDF first.",
    ok_envoi="Form submitted successfully.",
),
}

# ─────────────────────────────────────────────
# HELPERS GÉNÉRIQUES
# ─────────────────────────────────────────────
def _one_line(s):
    return re.sub(r"[\r\n]+", " ", (s or "").strip())

def _slug(x):
    return re.sub(r"[^A-Za-z0-9_-]+", "_", (x or "").strip())

def _L(fr, en):
    """Texte selon la langue active."""
    return fr if st.session_state.get("langue", "Français") == "Français" else en

def _vide(x):
    if x is None: return True
    try:
        if pd.isna(x): return True
    except (TypeError, ValueError):
        pass
    return isinstance(x, str) and not x.strip()

def _val(x, suffix=""):
    if _vide(x): return "n/d"
    if isinstance(x, bool): return _yn(x)
    if isinstance(x, (int, float)): return f"{x:g}{suffix}"
    return str(x).strip() + suffix

def _bool(x):
    if isinstance(x, bool): return x
    s = (str(x) if x is not None else "").strip().lower()
    if s in {"oui","yes","y","true","vrai","1"}: return True
    if s in {"non","no","n","false","faux","0"}: return False
    return None

def _yn(x):
    b = _bool(x)
    if b is None: return "n/d"
    return _L("Oui", "Yes") if b else _L("Non", "No")

def _email_ok(x):
    return isinstance(x, str) and bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", x.strip()))

# ─────────────────────────────────────────────
# ÉQUIPEMENTS
# Colonnes internes fixes (indépendantes de la langue) ;
# seuls les libellés affichés sont traduits.
# (id_colonne, clé_de_traduction, type)  type ∈ text | num | bool
# ─────────────────────────────────────────────
EQ_SCHEMA = {
    "chaudieres": [
        ("nom", "label_nom_eq", "text"),
        ("type", "label_type_chaudiere", "text"),
        ("rendement", "label_rendement_chaudiere", "text"),
        ("taille", "label_taille_chaudiere", "text"),
        ("appoint_eau", "label_appoint_eau", "text"),
        ("micro_modulation", "label_micro_modulation", "bool"),
        ("economiseur", "label_economiseur_chaudiere", "bool"),
    ],
    "frigo": [
        ("nom", "label_nom_eq", "text"),
        ("capacite", "label_capacite_frigo", "text"),
        ("refrigerant", "label_nom_frigorigenes", "text"),
    ],
    "compresseur": [
        ("nom", "label_nom_eq", "text"),
        ("puissance", "label_puissance_comp", "text"),
        ("vfd", "label_variation_vitesse", "bool"),
    ],
    "depoussieur": [
        ("nom", "label_nom_eq", "text"),
        ("puissance", "label_puissance_dep_hp", "num"),
        ("vfd", "label_vfd_dep", "bool"),
        ("marque", "label_marque_dep", "text"),
    ],
    "pompes": [
        ("nom", "label_nom_eq", "text"),
        ("type", "label_type_pompe", "text"),
        ("puissance", "label_puissance_pompe", "text"),
        ("rendement", "label_rendement_pompe", "text"),
        ("vfd", "label_vitesse_variable_pompe", "bool"),
    ],
    "ventilation_eq": [
        ("nom", "label_nom_eq", "text"),
        ("type", "label_type_ventilation", "text"),
        ("puissance", "label_puissance_ventilation", "text"),
    ],
    "machines": [
        ("nom", "label_nom_eq", "text"),
        ("puissance", "label_puissance_machine", "text"),
        ("taux_utilisation", "label_taux_utilisation", "text"),
        ("rendement", "label_rendement_machine", "text"),
        ("source_energie", "label_source_energie_machine", "text"),
    ],
    "eclairage": [
        ("nom", "label_nom_eq", "text"),
        ("type", "label_type_eclairage", "text"),
        ("puissance_totale", "label_puissance_totale_eclairage", "text"),
        ("heures", "label_heures_utilisation", "text"),
    ],
}
EQ_TAB = {
    "chaudieres": "tab_chaud", "frigo": "tab_frigo", "compresseur": "tab_comp",
    "depoussieur": "tab_dep", "pompes": "tab_pompes", "ventilation_eq": "tab_vent",
    "machines": "tab_mach", "eclairage": "tab_ecl",
}

def _eq_df(rows, key):
    """Liste de dicts -> DataFrame propre selon le schéma (types corrects)."""
    schema = EQ_SCHEMA[key]
    cols = [c for c, _, _ in schema]
    df = pd.DataFrame(rows or [], columns=cols)
    for c, _, kind in schema:
        if kind == "bool":
            df[c] = df[c].map(lambda v: bool(_bool(v))).astype(bool)
        elif kind == "num":
            df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
        else:
            df[c] = df[c].map(lambda v: "" if _vide(v) else str(v)).astype(object)
    return df

def _eq_records(df, key):
    """DataFrame -> liste de dicts JSON-compatibles, lignes vides retirées."""
    out = []
    for r in df.to_dict("records"):
        rec = {}
        for c, _, kind in EQ_SCHEMA[key]:
            v = r.get(c)
            if kind == "bool":
                rec[c] = bool(_bool(v))
            elif _vide(v):
                rec[c] = None
            elif kind == "num":
                rec[c] = float(v)
            else:
                rec[c] = str(v).strip()
        texte = any(rec[c] not in (None, "") for c, _, k in EQ_SCHEMA[key] if k != "bool")
        if texte or any(rec[c] for c, _, k in EQ_SCHEMA[key] if k == "bool"):
            out.append(rec)
    return out

def eq_rows(key):
    return st.session_state.get(f"eq_{key}") or []

def eq_details(key):
    """Lignes de description d'un type d'équipement (PDF / courriel)."""
    schema = EQ_SCHEMA[key]
    L = []
    for r in eq_rows(key):
        nom = str(r.get("nom") or "").strip() or _L("Sans nom", "Unnamed")
        parts = [nom]
        for c, lk, kind in schema[1:]:
            lbl = t[lk].rstrip(" ?").strip()
            parts.append(f"{lbl} : {_yn(r.get(c)) if kind == 'bool' else _val(r.get(c))}")
        L.append(" – ".join(parts))
    return L

def _migrer_ancien_eq(key, rows):
    """Anciennes sauvegardes : colonnes nommées avec les libellés traduits (FR ou EN)."""
    if not isinstance(rows, list): return []
    alias = {"Nom": "nom", "Name": "nom"}
    for c, lk, _ in EQ_SCHEMA[key]:
        for lg in ("fr", "en"):
            alias[T[lg][lk]] = c
    out = []
    for r in rows:
        if isinstance(r, dict):
            out.append({alias.get(k, k): v for k, v in r.items()})
    return _eq_records(_eq_df(out, key), key)

# ─────────────────────────────────────────────
# SAUVEGARDE / REPRISE (Supabase)
# ─────────────────────────────────────────────
TEXT_KEYS = [
    "client_nom","site_nom","adresse","ville","province","code_postal","neq",
    "contact_ee_nom","contact_ee_mail","contact_ee_tel","contact_ee_ext",
    "contact_maint_nom","contact_maint_mail","contact_maint_tel","contact_maint_ext",
    "rempli_nom","rempli_mail","rempli_tel","rempli_ext","sign_nom","sign_mail",
    "sauver_ges","roi_vise","investissement_prevu","autres_objectifs",
    "autres_services","temps_fonctionnement",
]
BOOL_KEYS = [
    "economie_energie","gain_productivite","remplacement_equipement",
    "controle","maintenance","ventilation_service",
]
PRIO_KEYS = [
    "priorite_energie","priorite_roi","priorite_ges","priorite_prod","priorite_maintenance",
]
FICHIER_CATS = ["elec", "comb", "aut", "pid"]

def collecter_donnees():
    d = {k: str(st.session_state.get(k, "") or "") for k in TEXT_KEYS}
    d["neq_clean"] = re.sub(r"\D", "", d["neq"])
    d.update({k: bool(st.session_state.get(k, False)) for k in BOOL_KEYS})
    d.update({k: int(st.session_state.get(k, 5)) for k in PRIO_KEYS})
    d.update({f"eq_{k}": eq_rows(k) for k in EQ_SCHEMA})
    d["rempli_date"] = str(st.session_state.get("rempli_date", "") or "")
    d["fichiers"] = st.session_state.get("fichiers_sauves", {})
    d["langue"] = st.session_state.get("langue", "Français")
    return d

def _est_vide(d):
    """Vrai tant que rien n'a été saisi (évite de créer des lignes vides en base)."""
    if any(str(d.get(k, "")).strip() for k in TEXT_KEYS): return False
    if any(d.get(k) for k in BOOL_KEYS): return False
    if any(d.get(f"eq_{k}") for k in EQ_SCHEMA): return False
    if any(d.get("fichiers", {}).values()): return False
    return True

def charger_donnees(data):
    """Remet les données sauvegardées dans la session, avec les bons types.
    Les tableaux d'équipements et les fichiers ne sont PAS des clés de widgets
    (Streamlit interdit de les écrire via session_state)."""
    if not isinstance(data, dict): return
    for k in TEXT_KEYS:
        if k in data and data[k] is not None:
            st.session_state[k] = str(data[k])
    if not data.get("neq") and data.get("neq_clean"):
        st.session_state["neq"] = str(data["neq_clean"])
    for k in BOOL_KEYS:
        if k in data:
            st.session_state[k] = bool(_bool(data[k]))
    for k in PRIO_KEYS:
        if k in data:
            try: st.session_state[k] = max(0, min(10, int(data[k])))
            except (TypeError, ValueError): pass
    try:
        st.session_state["rempli_date"] = date.fromisoformat(str(data.get("rempli_date", ""))[:10])
    except ValueError:
        pass
    for k in EQ_SCHEMA:
        if f"eq_{k}" in data:
            st.session_state[f"eq_{k}"] = _eq_records(_eq_df(data[f"eq_{k}"], k), k)
        elif k in data:  # ancien format
            st.session_state[f"eq_{k}"] = _migrer_ancien_eq(k, data[k])
    if isinstance(data.get("fichiers"), dict):
        st.session_state["fichiers_sauves"] = data["fichiers"]
    if data.get("langue") in ("Français", "English"):
        st.session_state["langue"] = data["langue"]

def get_or_create_form_id():
    if "form_id" in st.session_state:
        return st.session_state["form_id"]
    fid = st.query_params.get("form_id")
    try:
        fid = str(uuid.UUID(fid)) if fid else None  # refuse tout identifiant non UUID
    except ValueError:
        fid = None
    if fid:
        st.session_state["form_id"] = fid
        if SUPABASE_OK:
            try:
                res = sb.table("forms").select("data").eq("form_id", fid).execute()
                if res.data:
                    data = res.data[0].get("data") or {}
                    charger_donnees(data)
                    st.session_state["_digest"] = _digest(collecter_donnees())
            except Exception:
                st.session_state["_erreur_reprise"] = True
        return fid
    new_id = str(uuid.uuid4())
    st.session_state["form_id"] = new_id
    st.query_params["form_id"] = new_id
    # La ligne Supabase est créée à la première saisie (voir autosave)
    return new_id

def save_form(form_id):
    if not SUPABASE_OK: return False
    data = collecter_donnees()
    try:
        sb.table("forms").upsert({
            "form_id": form_id, "data": data,
            "email_contact": data.get("contact_ee_mail",""),
            "status": st.session_state.get("_statut", "en_cours"),
        }).execute()
        return True
    except Exception:
        return False

def _digest(payload):
    return hashlib.md5(
        json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str).encode()
    ).hexdigest()

def autosave(form_id):
    payload = collecter_donnees()
    if _est_vide(payload): return
    digest = _digest(payload)
    if st.session_state.get("_digest") != digest:
        if save_form(form_id):
            st.session_state["_digest"] = digest

# ── Fichiers (Supabase Storage) ───────────────
def _chemin_fichier(form_id, cat, name):
    nom = re.sub(r"[^A-Za-z0-9_.-]+", "_", (name or "").strip()).lstrip(".") or "fichier"
    return f"{form_id}/{cat}/{nom}"

def sauver_fichiers(form_id, cat, files):
    """Envoie les nouveaux fichiers dans le bucket ; mémorise leurs noms."""
    if not SUPABASE_OK or not files: return
    sauves = st.session_state.setdefault("fichiers_sauves", {})
    deja = st.session_state.setdefault("_fichiers_envoyes", set())
    for f in files:
        sig = (cat, f.name, f.size)
        if sig in deja: continue
        try:
            sb.storage.from_(SB_BUCKET).upload(
                _chemin_fichier(form_id, cat, f.name), f.getvalue(),
                {"content-type": f.type or "application/pdf", "upsert": "true"})
            deja.add(sig)
            noms = sauves.setdefault(cat, [])
            if f.name not in noms: noms.append(f.name)
        except Exception:
            st.session_state["_erreur_fichiers"] = True

def lire_fichier_sauve(form_id, cat, name):
    try:
        return sb.storage.from_(SB_BUCKET).download(_chemin_fichier(form_id, cat, name))
    except Exception:
        return None

form_id = get_or_create_form_id()

# ── GROQ ─────────────────────────────────────
def _groq_key():
    key = os.getenv("GROQ_API_KEY") or os.getenv("GROQ_APIKEY")
    try:
        key = key or st.secrets.get("GROQ_API_KEY") or st.secrets.get("GROQ_APIKEY")
    except Exception:
        pass
    return str(key).strip().strip('"').strip("'") if key else None

GROQ_MODEL_DEFAUT = "openai/gpt-oss-20b"

def groq_chat(question, lang_q="fr"):
    q = (question or "").strip()
    if not q: return "Aucune question fournie."
    key = _groq_key()
    if not key: return "Clé GROQ_API_KEY manquante dans Secrets."
    sys_msg = (
        "Tu es un assistant concis en efficacité énergétique industrielle. "
        f"Réponds en {'français' if lang_q=='fr' else 'English'}. Sois bref et précis."
    )
    # llama-3.1-8b-instant a été arrêté par Groq le 16/08/2026.
    # Modèle configurable via le secret GROQ_MODEL.
    try:
        model = st.secrets.get("GROQ_MODEL", "") or GROQ_MODEL_DEFAUT
    except Exception:
        model = GROQ_MODEL_DEFAUT
    try:
        r = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            json={"model": model,
                  "messages":[{"role":"system","content":sys_msg},{"role":"user","content":q}],
                  "temperature":0.2,
                  # gpt-oss est un modèle « à raisonnement » : on limite la réflexion
                  # et on laisse assez de jetons pour que la réponse ne soit pas vide.
                  "reasoning_effort":"low",
                  "max_completion_tokens":1500},
            timeout=45
        )
        if r.status_code != 200:
            try:
                detail = r.json().get("error", {}).get("message", "")
            except Exception:
                detail = r.text[:200]
            return f"Erreur Groq ({r.status_code}) : {detail}".strip(" :")
        rep = (r.json()["choices"][0]["message"].get("content") or "").strip()
        return rep or "Erreur : réponse vide de l'assistant, réessayez."
    except Exception as e:
        return f"Erreur réseau : {e}"

# ─────────────────────────────────────────────
# SIDEBAR
# ─────────────────────────────────────────────
lang = "fr" if st.session_state["langue"] == "Français" else "en"

def _changer_langue(nouvelle):
    """Change la langue en conservant les tableaux d'équipements
    (les éditeurs sont recréés à partir des données courantes)."""
    st.session_state["langue"] = nouvelle
    st.session_state["_ed_ver"] = st.session_state.get("_ed_ver", 0) + 1
    st.rerun()

with st.sidebar:
    st.markdown(f"""
    <div style="display:flex;align-items:center;gap:10px;
                padding-bottom:12px;border-bottom:0.5px solid {BORDER};margin-bottom:4px">
      <div style="width:30px;height:30px;background:{P};border-radius:6px;
                  display:flex;align-items:center;justify-content:center;
                  font-size:13px;font-weight:600;color:#333;flex-shrink:0">AF</div>
      <div>
        <div style="font-size:13px;font-weight:600;color:{TEXT};line-height:1.2">Audit Flash</div>
        <div style="font-size:11px;color:{TEXT3}">Soteck Clauger</div>
      </div>
    </div>""", unsafe_allow_html=True)

    st.markdown(f'<div class="sb-section-label">{"Langue" if lang=="fr" else "Language"}</div>',
                unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        if st.button("Français", key="btn_fr",
                     type="primary" if lang=="fr" else "secondary",
                     width="stretch"):
            _changer_langue("Français")
    with c2:
        if st.button("English", key="btn_en",
                     type="primary" if lang=="en" else "secondary",
                     width="stretch"):
            _changer_langue("English")

    st.markdown(f'<div class="sb-section-label" style="margin-top:8px">{"Apparence" if lang=="fr" else "Theme"}</div>',
                unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        if st.button("Clair", key="btn_clair",
                     type="primary" if st.session_state["ui_theme"]=="Clair" else "secondary",
                     width="stretch"):
            st.session_state["ui_theme"] = "Clair"; st.rerun()
    with c2:
        if st.button("Sombre", key="btn_sombre",
                     type="primary" if st.session_state["ui_theme"]=="Sombre" else "secondary",
                     width="stretch"):
            st.session_state["ui_theme"] = "Sombre"; st.rerun()

    st.divider()

    st.markdown('<div class="sb-chat">', unsafe_allow_html=True)
    st.markdown('<div class="sb-chat-header">Assistant Audit Flash</div>', unsafe_allow_html=True)
    q_text = st.text_area(
        "Question",
        key="chatbot_input",
        placeholder="Ex : C'est quoi un VFD ?" if lang=="fr" else "E.g.: What is a VFD?",
        height=78,
        label_visibility="collapsed"
    )
    c1, c2 = st.columns([3, 1])
    with c1:
        if st.button("Envoyer ▶" if lang=="fr" else "Send ▶", key="btn_send", width="stretch"):
            if q_text.strip():
                with st.spinner("..."):
                    st.session_state["chatbot_response"] = groq_chat(q_text, lang)
            else:
                st.warning("Écrivez une question." if lang=="fr" else "Write a question.")
    with c2:
        if st.button("✕", key="btn_clr", help="Effacer"):
            st.session_state["chatbot_response"] = ""
    resp = st.session_state.get("chatbot_response", "")
    if resp:
        if resp.startswith(("Erreur","Clé","⚠️")):
            st.error(resp)
        else:
            _resp_html = html.escape(resp).replace("\n", "<br>")
            st.markdown(f'<div class="chat-response">{_resp_html}</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

    st.divider()

    try:
        _host  = st.context.headers.get("host", "")
        _proto = "https" if "streamlit.app" in _host else "http"
        _base  = f"{_proto}://{_host}".rstrip("/")
    except Exception:
        _base = ""
    if not _base:
        try: _base = st.secrets.get("PUBLIC_BASE_URL", "").rstrip("/")
        except Exception: _base = ""

    resume_url = f"{_base}?form_id={form_id}" if _base else f"?form_id={form_id}"
    enc = urllib.parse.quote_plus(resume_url)
    lbl_reprise = "Lien de reprise" if lang=="fr" else "Resume link"
    lbl_copier  = "Copier le lien" if lang=="fr" else "Copy link"
    lbl_copied  = "Copié !" if lang=="fr" else "Copied!"
    lbl_email   = "Envoyer par courriel" if lang=="fr" else "Send by email"

    st.markdown(
        f'''<div class="sb-link">
  <div class="sb-link-label">{lbl_reprise}</div>
  <div class="sb-link-url">{resume_url}</div>
</div>''', unsafe_allow_html=True)

    st.iframe(
        f'''<button onclick="navigator.clipboard.writeText(\'{resume_url}\').then(()=>{{
            this.textContent=\'{lbl_copied}\';
            setTimeout(()=>{{this.textContent=\'{lbl_copier}\';}},2000);}});"
            style="width:100%;padding:7px 10px;background:#cddc39;color:#1a1a1a;
                   border:none;border-radius:7px;font-size:12px;font-weight:600;cursor:pointer;">
            {lbl_copier}
        </button>''', height=46)

    _subj = urllib.parse.quote(
        "Formulaire Audit Flash – Soteck Clauger" if lang=="fr"
        else "Flash Audit Form – Soteck Clauger")
    _body = urllib.parse.quote(
        ("Bonjour,\n\nVoici le lien pour reprendre votre formulaire Audit Flash :\n\n"
         + resume_url + "\n\nCordialement,\nSoteck Clauger") if lang=="fr"
        else ("Hello,\n\nHere is the link to resume your Flash Audit form:\n\n"
         + resume_url + "\n\nBest regards,\nSoteck Clauger"))
    st.link_button(f"✉ {lbl_email}",
                   f"mailto:?subject={_subj}&body={_body}",
                   width="stretch")

    if _base:
        try:
            import qrcode
            _img = qrcode.make(resume_url)
            _buf = BytesIO(); _img.save(_buf, "PNG"); _buf.seek(0)
            _cap = "Scanner pour reprendre" if lang=="fr" else "Scan to resume"
            st.image(_buf, width=110, caption=_cap)
        except Exception:
            pass
    else:
        st.caption(
            "Ajoutez PUBLIC_BASE_URL dans Secrets pour activer le QR code." if lang=="fr"
            else "Add PUBLIC_BASE_URL to Secrets to enable QR code.")

# ─────────────────────────────────────────────
# TRADUCTIONS
# ─────────────────────────────────────────────
t = T[lang]

# ─────────────────────────────────────────────
# HEADER PRINCIPAL
# ─────────────────────────────────────────────
_col_l, _col_t, _col_sp = st.columns([2, 2, 6])
with _col_l:
    if st.button("🌐 Français" if lang=="en" else "🌐 English",
                 key="main_lang_toggle", help="Changer la langue"):
        _changer_langue("English" if lang=="fr" else "Français")
with _col_t:
    _next_theme = "Sombre" if st.session_state["ui_theme"]=="Clair" else "Clair"
    _icon = "🌙" if st.session_state["ui_theme"]=="Clair" else "☀️"
    if st.button(f"{_icon} Mode {_next_theme}", key="main_theme_toggle"):
        st.session_state["ui_theme"] = _next_theme
        st.rerun()

sub = ("Formulaire de prise de besoin — Audit énergétique industriel" if lang=="fr"
       else "Needs Assessment Form — Industrial Energy Audit")

st.markdown(f"""
<div style="display:flex;align-items:center;justify-content:space-between;
            padding-bottom:16px;border-bottom:0.5px solid {BORDER};margin-bottom:14px">
  <div>
    <div style="font-size:18px;font-weight:600;color:{TEXT};
                display:flex;align-items:center;gap:9px">
      <span style="width:10px;height:10px;background:{P};border-radius:50%;
                   display:inline-block;flex-shrink:0"></span>Audit Flash
    </div>
    <div style="font-size:12px;color:{TEXT3};margin-top:3px">{sub}</div>
  </div>
  <div style="text-align:right;flex-shrink:0;line-height:1.15">
    <div style="display:flex;align-items:baseline;gap:6px;justify-content:flex-end">
     <span style="font-size:42px;font-weight:900;letter-spacing:-0.5px;color:{TEXT};
                   font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif">
        S<span style="color:{P}">Ø</span>TECK
      </span>
            <span style="font-size:21px;font-weight:600;color:{TEXT2};letter-spacing:0.04em;
                   font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif">
        clauger
      </span>
     <span style="font-size:27px;color:{P};font-weight:900;margin-left:2px">&#10132;</span>
    </div>
    <div style="font-size:14px;color:{TEXT3};letter-spacing:0.06em;text-transform:uppercase;
                margin-top:2px;text-align:right">
      Traitement d'air + Efficacité énergétique 4.0
    </div>
  </div>
</div>""", unsafe_allow_html=True)

welcome = ("Remplissez toutes les sections ci-dessous. Vos données sont sauvegardées automatiquement."
           if lang=="fr" else
           "Fill out all sections below. Your data is automatically saved.")
st.markdown(f'<div class="info-banner">{welcome}</div>', unsafe_allow_html=True)
if not SUPABASE_OK:
    st.warning(_L("Sauvegarde en ligne indisponible : le lien de reprise ne fonctionnera pas.",
                  "Online saving unavailable: the resume link will not work."))
if st.session_state.pop("_erreur_reprise", False):
    st.error(_L("Impossible de récupérer le formulaire sauvegardé. Réessayez plus tard.",
                "Could not load the saved form. Please try again later."))
url_site = "https://www.soteck.com/fr" if lang=="fr" else "https://www.soteck.com/en"
st.markdown(f'🔗 **[Soteck Clauger]({url_site})**')

sects = (["Informations générales","Contacts","Documents","Objectifs",
          "Équipements","Priorités","Services","PDF"]
         if lang=="fr" else
         ["General Information","Contacts","Documents","Objectives",
          "Equipment","Priorities","Services","PDF"])
anchors = ["infos","contacts","docs","objectifs","equipements","priorites","services","pdf"]
badges = "".join(
    f'<a class="s-badge" href="#{anchors[i]}">'
    f'<span class="s-num">{i+1}</span>{s}</a>'
    for i, s in enumerate(sects)
)
st.markdown(f"""
<div class="sommaire">
  <div class="sommaire-lbl">{"Sommaire" if lang=="fr" else "Contents"}</div>
  <div class="sommaire-items">{badges}</div>
</div>""", unsafe_allow_html=True)

# ── Barre de progression ──────────────────────
def calcul_progression():
    score = 0
    total = 8

    if st.session_state.get("client_nom","").strip() and st.session_state.get("site_nom","").strip():
        score += 1
    if st.session_state.get("contact_ee_nom","").strip() and st.session_state.get("contact_ee_mail","").strip():
        score += 1
    if st.session_state.get("temps_fonctionnement","").strip():
        score += 1
    if st.session_state.get("sauver_ges","").strip() or st.session_state.get("roi_vise","").strip():
        score += 1
    if any(eq_rows(k) for k in EQ_SCHEMA):
        score += 1
    total_prio = sum([
        st.session_state.get("priorite_energie", 0),
        st.session_state.get("priorite_roi", 0),
        st.session_state.get("priorite_ges", 0),
        st.session_state.get("priorite_prod", 0),
        st.session_state.get("priorite_maintenance", 0),
    ])
    if total_prio > 0:
        score += 1
    if any(st.session_state.get(k, False) for k in ["controle","maintenance","ventilation_service"]):
        score += 1
    if "pdf_bytes" in st.session_state:
        score += 1

    return score, total

_prog_score, _prog_total = calcul_progression()
_prog_pct = int(_prog_score / _prog_total * 100)
_couleur_barre = "#4caf50" if _prog_pct == 100 else P

st.markdown(f"""
<div style="margin-bottom:14px">
  <div style="display:flex;justify-content:space-between;
              font-size:11px;color:{TEXT2};margin-bottom:4px">
    <span>{"Progression du formulaire" if lang=="fr" else "Form completion"}</span>
    <span style="font-weight:600;color:{TEXT}">{_prog_score}/{_prog_total} — {_prog_pct}%</span>
  </div>
  <div style="background:{BORDER};border-radius:999px;height:6px;overflow:hidden">
    <div style="width:{_prog_pct}%;height:100%;background:{_couleur_barre};
                border-radius:999px;transition:width 0.4s ease"></div>
  </div>
</div>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────
# HELPER éditeur
# ─────────────────────────────────────────────
def make_editor(key):
    """Tableau d'équipements éditable.
    - Les données vivent dans st.session_state[f"eq_{key}"] (sauvegardées/rechargées).
    - Le tableau de départ est figé tant que _ed_ver ne change pas (sinon
      Streamlit réappliquerait les modifications en double).
    - _ed_ver change au changement de langue : l'éditeur est recréé
      avec les données courantes et les nouveaux libellés."""
    ver = st.session_state.get("_ed_ver", 0)
    bkey = f"_base_{key}"
    if st.session_state.get(f"{bkey}_v") != ver or bkey not in st.session_state:
        st.session_state[bkey] = _eq_df(eq_rows(key), key)
        st.session_state[f"{bkey}_v"] = ver
    cfg = {}
    for c, lk, kind in EQ_SCHEMA[key]:
        if kind == "bool":
            cfg[c] = st.column_config.CheckboxColumn(t[lk], default=False)
        elif kind == "num":
            cfg[c] = st.column_config.NumberColumn(t[lk], step=0.5, min_value=0.0)
        else:
            cfg[c] = st.column_config.TextColumn(t[lk])
    df = st.data_editor(
        st.session_state[bkey], num_rows="dynamic", key=f"ed_{key}_{ver}",
        column_config=cfg, width="stretch", hide_index=True,
    )
    st.session_state[f"eq_{key}"] = _eq_records(df, key)
    return df

# ═══════════════════════════════════════════════
# SECTION 1 — INFOS GÉNÉRALES
# ═══════════════════════════════════════════════
st.markdown('<div id="infos"></div>', unsafe_allow_html=True)
with st.expander(f"1 — {'Informations générales' if lang=='fr' else 'General Information'}"):
    c1, c2 = st.columns(2)
    with c1:
        st.text_input(t["label_client_nom"], help=t["aide_client_nom"], key="client_nom")
        st.text_input(t["label_site_nom"], key="site_nom")
        st.text_input(t["label_adresse"], key="adresse")
    with c2:
        st.text_input(t["label_ville"], key="ville")
        st.text_input(t["label_province"], key="province")
        st.text_input(t["label_code_postal"], key="code_postal")
    neq = st.text_input(t["label_neq"], key="neq", help=t["help_neq"])
    neq_clean = re.sub(r"\D", "", neq or "")
    st.session_state["neq_clean"] = neq_clean
    if neq and not re.fullmatch(r"\d{10}", neq_clean):
        st.warning("Format NEQ invalide : exactement 10 chiffres." if lang=="fr"
                   else "Invalid NEQ: exactly 10 digits required.")

# ═══════════════════════════════════════════════
# SECTION 2 — CONTACTS
# ═══════════════════════════════════════════════
st.markdown('<div id="contacts"></div>', unsafe_allow_html=True)
with st.expander(f"2 — {'Personnes contacts' if lang=='fr' else 'Contact Persons'}"):
    st.markdown(f"**{t['sous_ee']}**")
    c1, c2 = st.columns(2)
    with c1:
        st.text_input(t["label_nom"], key="contact_ee_nom")
        st.text_input(t["label_mail"], help=t["help_mail"], key="contact_ee_mail")
    with c2:
        st.text_input(t["label_tel"], help=t["help_tel"], key="contact_ee_tel")
        st.text_input(t["label_ext"], key="contact_ee_ext")
    ee_mail = st.session_state.get("contact_ee_mail", "")
    if ee_mail and not _email_ok(ee_mail):
        st.warning("Courriel EE invalide." if lang=="fr" else "Invalid EE email.")

    st.markdown("---")
    st.markdown(f"**{t['sous_maint']}**")
    c1, c2 = st.columns(2)
    with c1:
        st.text_input(t["label_nom"], key="contact_maint_nom")
        st.text_input(t["label_mail"], key="contact_maint_mail")
    with c2:
        st.text_input(t["label_tel"], key="contact_maint_tel")
        st.text_input(t["label_ext"], key="contact_maint_ext")

    st.markdown("---")
    st.markdown(f"**{t['titre_rempli']}**")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.text_input(t["label_nom"], key="rempli_nom")
        if not isinstance(st.session_state.get("rempli_date"), date):
            st.session_state["rempli_date"] = date.today()
        st.date_input(t["label_date"], key="rempli_date")
    with c2:
        st.text_input(t["label_mail"], key="rempli_mail")
    with c3:
        st.text_input(t["label_tel"], key="rempli_tel")
        st.text_input(t["label_ext"], key="rempli_ext")

    st.markdown("---")
    st.markdown(f"**{t['sous_sign']}**")
    c1, c2 = st.columns(2)
    with c1:
        st.text_input(t["label_nom"], key="sign_nom")
    with c2:
        st.text_input(t["label_mail"], help=t["help_mail"], key="sign_mail")
        sm = st.session_state.get("sign_mail", "")
        if sm and not _email_ok(sm):
            st.warning("Courriel signataire invalide." if lang=="fr"
                       else "Invalid signatory email.")

# ═══════════════════════════════════════════════
# SECTION 3 — DOCUMENTS
# ═══════════════════════════════════════════════
st.markdown('<div id="docs"></div>', unsafe_allow_html=True)
with st.expander(f"3 — {'Documents à fournir' if lang=='fr' else 'Documents to Provide'}"):
    c1, c2 = st.columns(2)
    with c1:
        facture_elec = st.file_uploader(t["label_felec"], type="pdf",
                                        accept_multiple_files=True, key="fu_elec")
        facture_comb = st.file_uploader(t["label_fcomb"], type="pdf",
                                        accept_multiple_files=True, key="fu_comb")
    with c2:
        facture_aut  = st.file_uploader(t["label_fautres"], type="pdf",
                                        accept_multiple_files=True, key="fu_aut")
        plans_pid    = st.file_uploader(t["label_fpid"], type="pdf",
                                        accept_multiple_files=True, key="fu_pid")
    st.text_input(t["label_temps"], key="temps_fonctionnement")
    all_f = {t["label_felec"]: facture_elec or [],
             t["label_fcomb"]: facture_comb  or [],
             t["label_fautres"]: facture_aut or [],
             t["label_fpid"]: plans_pid or []}
    # Sauvegarde en ligne des fichiers pour qu'ils survivent à la reprise
    for cat, files in zip(FICHIER_CATS, all_f.values()):
        sauver_fichiers(form_id, cat, files)
    if st.session_state.pop("_erreur_fichiers", False):
        st.warning(_L("Certains fichiers n'ont pas pu être sauvegardés en ligne : "
                      "ils seront perdus si vous quittez la page avant de soumettre.",
                      "Some files could not be saved online: they will be lost if "
                      "you leave the page before submitting."))
    _sauves = st.session_state.get("fichiers_sauves", {})
    _lignes = []
    for cat, (lbl, files) in zip(FICHIER_CATS, all_f.items()):
        noms = list(dict.fromkeys([f.name for f in files] + list(_sauves.get(cat, []))))
        _lignes += [f"- `{n}` — {lbl}" for n in noms]
    if _lignes:
        st.markdown(f"**{t['fichiers']}**")
        st.markdown("\n".join(_lignes))

st.session_state["facture_elec_files"] = facture_elec or []
st.session_state["facture_comb_files"]  = facture_comb  or []
st.session_state["facture_aut_files"]   = facture_aut  or []
st.session_state["plans_pid_files"]     = plans_pid    or []

# ═══════════════════════════════════════════════
# SECTION 4 — OBJECTIFS
# ═══════════════════════════════════════════════
st.markdown('<div id="objectifs"></div>', unsafe_allow_html=True)
with st.expander(f"4 — {'Objectifs du client' if lang=='fr' else 'Client Objectives'}"):
    c1, c2 = st.columns(2)
    with c1:
        st.text_input(t["label_ges"], help=t["help_ges"], key="sauver_ges")
        st.checkbox(t["label_eco"],  key="economie_energie")
        st.checkbox(t["label_prod"], key="gain_productivite")
    with c2:
        st.text_input(t["label_roi"], key="roi_vise")
        st.checkbox(t["label_rempl"], key="remplacement_equipement")
        st.text_input(t["label_invest"], key="investissement_prevu")
    st.text_area(t["label_autres_obj"], key="autres_objectifs")

# ═══════════════════════════════════════════════
# SECTION 5 — ÉQUIPEMENTS
# ═══════════════════════════════════════════════
st.markdown('<div id="equipements"></div>', unsafe_allow_html=True)
with st.expander(f"5 — {'Liste des équipements' if lang=='fr' else 'Equipment List'}"):
    _tabs = st.tabs([t[EQ_TAB[k]] for k in EQ_SCHEMA])
    for _tab, _k in zip(_tabs, EQ_SCHEMA):
        with _tab:
            make_editor(_k)

# ═══════════════════════════════════════════════
# SECTION 6 — PRIORITÉS
# ═══════════════════════════════════════════════
st.markdown('<div id="priorites"></div>', unsafe_allow_html=True)
with st.expander(f"6 — {'Priorités stratégiques' if lang=='fr' else 'Strategic Priorities'}"):
    st.caption(t["intro_prio"])
    for _k in PRIO_KEYS:
        st.session_state.setdefault(_k, 5)
    c1, c2 = st.columns(2)
    with c1:
        p_e = st.slider(t["label_p_ener"], 0, 10,
                        help=t["help_p_ener"], key="priorite_energie")
        p_r = st.slider(t["label_p_roi"], 0, 10,
                        help=t["help_p_roi"], key="priorite_roi")
        p_g = st.slider(t["label_p_ges"], 0, 10,
                        help=t["help_p_ges"], key="priorite_ges")
    with c2:
        p_p = st.slider(t["label_p_prod"], 0, 10,
                        help=t["help_p_prod"], key="priorite_prod")
        p_m = st.slider(t["label_p_maint"], 0, 10,
                        help=t["help_p_maint"], key="priorite_maintenance")
    total = p_e + p_r + p_g + p_p + p_m
    if total > 0:
        w = {k: v/total for k, v in zip(
            ["poids_energie","poids_roi","poids_ges","poids_prod","poids_maintenance"],
            [p_e, p_r, p_g, p_p, p_m]
        )}
        for k, v in w.items():
            st.session_state[k] = v
        st.markdown(f"**{t['titre_analyse']}**")
        labels = [t["r_ener"], t["r_roi"], t["r_ges"], t["r_prod"], t["r_maint"]]
        vals   = [w["poids_energie"]*100, w["poids_roi"]*100, w["poids_ges"]*100,
                  w["poids_prod"]*100, w["poids_maintenance"]*100]
        c1, c2 = st.columns([1, 2])
        with c1:
            for l, v in zip(labels, vals):
                st.markdown(f"- **{l}** : {v:.0f}%")
        with c2:
            fig, ax = plt.subplots(figsize=(4, 2.5))
            ax.barh(labels, vals, color=P, edgecolor="none", height=0.55)
            ax.set_xlabel("%", fontsize=8); ax.set_xlim(0, 100)
            ax.tick_params(axis="both", labelsize=8)
            ax.set_facecolor("none"); fig.patch.set_alpha(0)
            plt.tight_layout(); st.pyplot(fig); plt.close(fig)
    else:
        for _k in ["poids_energie","poids_roi","poids_ges","poids_prod","poids_maintenance"]:
            st.session_state[_k] = 0.0
        st.warning(t["warning_prio"])

# ═══════════════════════════════════════════════
# SECTION 7 — SERVICES
# ═══════════════════════════════════════════════
st.markdown('<div id="services"></div>', unsafe_allow_html=True)
with st.expander(f"7 — {'Services complémentaires' if lang=='fr' else 'Additional Services'}"):
    c1, c2, c3 = st.columns(3)
    with c1: st.checkbox(t["label_controle"],   key="controle")
    with c2: st.checkbox(t["label_maintenance"], key="maintenance")
    with c3: st.checkbox(t["label_ventilation"], key="ventilation_service")
    st.text_area(t["label_autres_svc"], key="autres_services")

# ═══════════════════════════════════════════════
# SECTION 8 — PDF + EXCEL + SOUMISSION
# ═══════════════════════════════════════════════

# ── Contenu commun PDF / Excel / courriel ─────
def _s(k):
    return str(st.session_state.get(k, "") or "").strip()

def _adresse():
    parts = [_s("adresse"), _s("ville"), f"{_s('province')} {_s('code_postal')}".strip()]
    return ", ".join(p for p in parts if p)

def _contact(prefix):
    tel = _s(f"{prefix}_tel")
    ext = _s(f"{prefix}_ext")
    if tel and ext:
        tel += f" ({_L('poste', 'ext.')} {ext})"
    return " – ".join(x for x in [_s(f"{prefix}_nom"), _s(f"{prefix}_mail"), tel] if x)

def _yn_k(k):
    return _yn(bool(st.session_state.get(k, False)))

def resume_sections():
    """[(titre, [(libellé, valeur), ...]), ...] — tous les champs saisis."""
    rempli = _contact("rempli")
    rd = st.session_state.get("rempli_date")
    if rd:
        rempli = f"{rempli} ({rd})" if rempli else str(rd)
    return [
        (_L("Informations générales", "General information"), [
            (t["label_client_nom"].rstrip(" *"), _s("client_nom")),
            (t["label_site_nom"].rstrip(" *"), _s("site_nom")),
            (t["label_adresse"], _adresse()),
            ("NEQ", re.sub(r"\D", "", _s("neq"))),
            (t["label_temps"], _s("temps_fonctionnement")),
        ]),
        ("Contacts", [
            (t["sous_ee"], _contact("contact_ee")),
            (t["sous_maint"], _contact("contact_maint")),
            (t["titre_rempli"], rempli),
            (t["sous_sign"], " – ".join(x for x in [_s("sign_nom"), _s("sign_mail")] if x)),
        ]),
        (_L("Objectifs", "Objectives"), [
            (t["label_ges"], _s("sauver_ges").rstrip("%").strip()),
            (t["label_eco"], _yn_k("economie_energie")),
            (t["label_prod"], _yn_k("gain_productivite")),
            (t["label_roi"], _s("roi_vise")),
            (t["label_rempl"], _yn_k("remplacement_equipement")),
            (t["label_invest"], _s("investissement_prevu")),
            (t["label_autres_obj"], _s("autres_objectifs")),
        ]),
        ("Services", [
            (t["label_controle"], _yn_k("controle")),
            (t["label_maintenance"], _yn_k("maintenance")),
            (t["label_ventilation"], _yn_k("ventilation_service")),
            (t["label_autres_svc"], _s("autres_services")),
        ]),
    ]

def priorites():
    vals = [float(st.session_state.get(k, 0) or 0) for k in
            ["poids_energie","poids_roi","poids_ges","poids_prod","poids_maintenance"]]
    if sum(vals) <= 0: return {}
    return dict(zip([t["r_ener"], t["r_roi"], t["r_ges"], t["r_prod"], t["r_maint"]], vals))

def equipements():
    return {t[EQ_TAB[k]]: eq_details(k) for k in EQ_SCHEMA}

NA = "N/A"

# ── PDF ───────────────────────────────────────
class _AuditPDF(FPDF):
    def footer(self):
        try: self.image(os.path.join(BASE_DIR, "Image", "sous-page.jpg"), x=10, y=265, w=190)
        except Exception: pass

def generer_pdf():
    pdf = _AuditPDF()
    pdf.set_auto_page_break(auto=True, margin=34)  # laisse la place au pied de page
    try:
        pdf.add_font("DV", "",  os.path.join(BASE_DIR, "fonts", "DejaVuSans.ttf"))
        pdf.add_font("DV", "B", os.path.join(BASE_DIR, "fonts", "DejaVuSans-Bold.ttf"))
        F = "DV"
    except Exception:
        F = "Helvetica"
    pdf.add_page()

    def sec(txt):
        pdf.ln(2)
        pdf.set_fill_color(205, 220, 57)
        pdf.set_font(F, "B", 11)
        pdf.cell(0, 8, txt, new_x=XPos.LMARGIN, new_y=YPos.NEXT, fill=True)
        pdf.ln(1)

    def ligne(txt, bold=False, h=6):
        pdf.set_font(F, "B" if bold else "", 10)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(0, h, txt, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    try: pdf.image(os.path.join(BASE_DIR, "Image", "Logo Soteck.jpg"), x=160, y=8, w=35)
    except Exception: pass

    pdf.set_font(F, "B", 16)
    pdf.cell(0, 10, _L("AUDIT FLASH – Résumé", "FLASH AUDIT – Summary"),
             new_x=XPos.LMARGIN, new_y=YPos.NEXT, align="C")
    pdf.set_font(F, "", 9)
    pdf.cell(0, 6, _L("Généré le ", "Generated on ") + date.today().strftime("%d/%m/%Y"),
             new_x=XPos.LMARGIN, new_y=YPos.NEXT, align="C")
    pdf.ln(8)

    n = 0
    for n, (titre, champs) in enumerate(resume_sections(), start=1):
        sec(f"{n}. {titre}")
        for lbl, val in champs:
            ligne(f"{lbl} : {val or NA}")

    n += 1
    sec(f"{n}. {_L('Priorités', 'Priorities')}")
    prio = priorites()
    if prio:
        for k, v in prio.items():
            ligne(f"  - {k} : {v:.0%}")
    else:
        ligne(_L("  Non renseignées", "  Not provided"))

    n += 1
    sec(f"{n}. {_L('Équipements identifiés', 'Equipment identified')}")
    for bloc, items in equipements().items():
        ligne(f"{bloc} :", bold=True, h=7)
        if items:
            for it in items:
                ligne(f"  - {_one_line(it)}")
        else:
            ligne(f"    ({t['aucun_eq']})")

    n += 1
    sec(f"{n}. {t['fichiers']}")
    noms = noms_fichiers()
    if any(noms.values()):
        for lbl, lst in noms.items():
            if lst: ligne(f"{lbl} : {', '.join(lst)}")
    else:
        ligne(_L("  Aucun fichier", "  No files"))

    return bytes(pdf.output())

# ── Fichiers joints (session courante + sauvegardés en ligne) ──
def _cat_labels():
    return dict(zip(FICHIER_CATS, [t["label_felec"], t["label_fcomb"], t["label_fautres"], t["label_fpid"]]))

def _fichiers_session():
    return dict(zip(FICHIER_CATS, [
        st.session_state.get("facture_elec_files", []),
        st.session_state.get("facture_comb_files", []),
        st.session_state.get("facture_aut_files", []),
        st.session_state.get("plans_pid_files", []),
    ]))

def noms_fichiers():
    sauves = st.session_state.get("fichiers_sauves", {})
    out = {}
    for cat, files in _fichiers_session().items():
        out[_cat_labels()[cat]] = list(dict.fromkeys(
            [f.name for f in (files or [])] + list(sauves.get(cat, []))))
    return out

def pieces_jointes():
    """[(nom, octets)] : fichiers de la session + ceux sauvegardés lors d'une visite précédente."""
    sauves = st.session_state.get("fichiers_sauves", {})
    out, manquants = [], []
    for cat, files in _fichiers_session().items():
        presents = set()
        for f in files or []:
            out.append((f.name, f.getvalue())); presents.add(f.name)
        for nom in sauves.get(cat, []):
            if nom in presents: continue
            data = lire_fichier_sauve(form_id, cat, nom) if SUPABASE_OK else None
            if data: out.append((nom, data))
            else: manquants.append(nom)
    return out, manquants

def _destinataires():
    defaut = ["mbencharif@soteck.com", "pdelorme@soteck.com"]
    try:
        v = st.secrets.get("EMAIL_DESTINATAIRES", defaut)
    except Exception:
        v = defaut
    if isinstance(v, str):
        v = [x.strip() for x in v.split(",")]
    return [x for x in v if _email_ok(x)] or defaut

st.markdown('<div id="pdf"></div>', unsafe_allow_html=True)
with st.expander(f"8 — {'Récapitulatif et PDF' if lang=='fr' else 'Summary and PDF'}"):
    st.markdown(f'<div class="info-banner">{t["info_note"]}</div>', unsafe_allow_html=True)

    col_g, col_d = st.columns(2)
    with col_g:
        if st.button(t["btn_gen"], width="stretch"):
            missing = []
            cn, sn, em = _s("client_nom"), _s("site_nom"), _s("contact_ee_mail")
            if not cn: missing.append(t["f_client"])
            if not sn: missing.append(t["f_site"])
            if em and not _email_ok(em): missing.append(t["f_mail"])
            if missing:
                st.error(f"{t['err_missing']} {', '.join(missing)}")
            else:
                try:
                    st.session_state["pdf_bytes"] = generer_pdf()
                    st.session_state["pdf_cn"] = cn
                    st.session_state["pdf_sn"] = sn
                    st.success(t["ok_pdf"])
                except Exception as e:
                    st.error(_L(f"Erreur lors de la génération du PDF : {e}",
                                f"Error while generating the PDF: {e}"))
    with col_d:
        if "pdf_bytes" in st.session_state:
            cn = st.session_state.get("pdf_cn","client")
            sn = st.session_state.get("pdf_sn","site")
            st.download_button(
                t["btn_dl"], data=st.session_state["pdf_bytes"],
                file_name=f"audit_flash_{_slug(sn)}_{_slug(cn)}.pdf",
                mime="application/pdf", width="stretch"
            )

    # ── Export Excel ──────────────────────────
    st.divider()
    if st.checkbox(t["lbl_excel"]):
        c_sec, c_champ, c_val = _L("Section", "Section"), _L("Champ", "Field"), _L("Valeur", "Value")
        rows = [{c_sec: titre, c_champ: lbl, c_val: val}
                for titre, champs in resume_sections() for lbl, val in champs]
        for k, v in priorites().items():
            rows.append({c_sec: _L("Priorités", "Priorities"), c_champ: k, c_val: f"{v:.0%}"})
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="xlsxwriter") as w:
            pd.DataFrame(rows).to_excel(w, index=False, sheet_name=_L("Résumé", "Summary"))
            for k in EQ_SCHEMA:
                if not eq_rows(k): continue
                df = _eq_df(eq_rows(k), k)
                for c, _, kind in EQ_SCHEMA[k]:
                    if kind == "bool": df[c] = df[c].map(_yn)
                df.columns = [t[lk] for _, lk, _ in EQ_SCHEMA[k]]
                nom_feuille = re.sub(r"[\[\]:*?/\\]", "", t[EQ_TAB[k]])[:31]
                df.to_excel(w, index=False, sheet_name=nom_feuille)
            for ws in w.sheets.values():
                ws.set_column(0, 10, 28)
        buf.seek(0)
        st.download_button(
            t["btn_excel"], data=buf,
            file_name=f"audit_flash_{_slug(_s('site_nom') or 'site')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

# ── Soumission email ──────────────────────
st.divider()

if "email_en_cours" not in st.session_state:
    st.session_state.email_en_cours = False

if "email_deja_envoye" not in st.session_state:
    st.session_state.email_deja_envoye = False

if st.button(
    t["btn_soumettre"],
    width="stretch",
    disabled=st.session_state.email_en_cours or st.session_state.email_deja_envoye
):

    if st.session_state.email_deja_envoye:
        st.warning(_L("Le courriel a déjà été envoyé.", "The email has already been sent."))
        st.stop()

    st.session_state.email_en_cours = True

    pdf_b = st.session_state.get("pdf_bytes")

    if not pdf_b:
        st.session_state.email_en_cours = False
        st.error(t["err_pdf"])

    else:
        cn, sn = _s("client_nom"), _s("site_nom")
        ee_m, re_m = _s("contact_ee_mail"), _s("rempli_mail")

        lines = [_L("Bonjour,", "Hello,"), "",
                 _L("Ci-joint le résumé de l'Audit Flash.", "Please find attached the Flash Audit summary."), ""]
        for titre, champs in resume_sections():
            lines.append(f"——— {titre.upper()} ———")
            lines += [f"{lbl} : {val or NA}" for lbl, val in champs]
            lines.append("")
        lines.append(f"——— {_L('PRIORITÉS', 'PRIORITIES')} ———")
        prio = priorites()
        lines += [f"{k} : {v:.0%}" for k, v in prio.items()] or [NA]
        lines.append("")
        lines.append(f"——— {_L('ÉQUIPEMENTS', 'EQUIPMENT')} ———")
        for lbl, L in equipements().items():
            lines.append(f"- {lbl} :")
            lines.extend([f"    • {x}" for x in L] if L else ["    —"])
        lines += ["", f"——— {_L('PIÈCES JOINTES', 'ATTACHMENTS')} ———"]
        lines += [f"{lbl} : {', '.join(n) or '—'}" for lbl, n in noms_fichiers().items()]
        lines += ["", _L("Cordialement,", "Best regards,"), "Soteck Clauger"]

        resume = "\n".join(lines)
        fname = f"AuditFlash_{_slug(sn)}_{_slug(cn)}.pdf"

        try:
            pwd  = str(st.secrets["email_password"]).strip()
            dest = _destinataires()

            msg = EmailMessage()
            msg["Subject"] = (
                f"{'Audit Flash' if lang=='fr' else 'Flash Audit'} – "
                f"{_one_line(sn)} – {_one_line(cn)}"
            )
            msg["From"] = "Audit Flash <auditflash@soteck.com>"
            msg["To"] = ", ".join(dest)

            cc = [a for a in dict.fromkeys([re_m, ee_m]) if _email_ok(a) and a not in dest]
            if cc:
                msg["Cc"] = ", ".join(cc)

            if _email_ok(re_m):
                msg["Reply-To"] = re_m

            msg.set_content(resume)
            msg.add_attachment(pdf_b, maintype="application", subtype="pdf", filename=fname)

            pj, manquants = pieces_jointes()
            for nom, data in pj:
                msg.add_attachment(data, maintype="application", subtype="pdf", filename=nom)

            with smtplib.SMTP("mail.smtp2go.com", 587) as srv:
                srv.ehlo()
                srv.starttls()
                srv.ehlo()
                srv.login("auditflash", pwd)
                srv.send_message(msg)

            st.session_state.email_deja_envoye = True
            st.success(t["ok_envoi"])
            if manquants:
                st.warning(_L("Fichiers non joints (introuvables) : ", "Files not attached (not found): ")
                           + ", ".join(manquants))
            if SUPABASE_OK:
                try:
                    st.session_state["_statut"] = "soumis"
                    sb.table("forms").update({"status": "soumis"}).eq("form_id", form_id).execute()
                except Exception:
                    pass

        except smtplib.SMTPAuthenticationError as e:
            st.error(f"Auth SMTP refusée ({e.smtp_code}) : {e.smtp_error}")

        except Exception as e:
            st.error(_L(f"Erreur envoi : {e}", f"Sending error: {e}"))

        finally:
            st.session_state.email_en_cours = False


# ─────────────────────────────────────────────
# AUTOSAVE
# ─────────────────────────────────────────────
autosave(form_id)
