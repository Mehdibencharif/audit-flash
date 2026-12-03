# ==== IMPORTS ====
import streamlit as st
from datetime import date
from fpdf import FPDF
from fpdf.enums import XPos, YPos
import io, re, os, json, hashlib, uuid, smtplib, html, base64
import pandas as pd
from email.message import EmailMessage
import requests
import urllib.parse
from io import BytesIO

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ==== CONFIG ====
st.set_page_config(
    page_title="Audit Flash – Soteck Clauger",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="auto",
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
for _k, _v in [("langue", "Français"), ("chatbot_response", "")]:
    if _k not in st.session_state:
        st.session_state[_k] = _v

# ── Styles (design system Clauger) ────────────
# Les widgets natifs sont colorés par .streamlit/config.toml (thèmes clair/sombre).
# Ce CSS ne concerne que les blocs HTML maison et quelques finitions.
# Tokens : navy = structure, rouge = accent ; coins 8px (4px micro, 50% cercles).
st.markdown("""
<style>
:root {
  --cl-primary: #1c366c; --cl-secondary: #d33f49; --cl-bg: #f2f4f7;
  --cl-paper: #ffffff; --cl-container: #d8deea; --cl-text: #111629;
  --cl-text2: #5b6275; --cl-nav: #111629; --cl-success: #2e7d57;
  --cl-info: #2f6296; --cl-border: rgba(17, 22, 41, 0.10);
  --cl-on-nav: rgba(255, 255, 255, 0.92); --cl-on-nav2: rgba(255, 255, 255, 0.62);
  --cl-on-nav-line: rgba(255, 255, 255, 0.12);
  --cl-heading: "Inter", "Helvetica", "Arial", sans-serif;
}
@media (prefers-color-scheme: dark) {
  :root {
    --cl-primary: #7fa3df; --cl-secondary: #e16972; --cl-bg: #111629;
    --cl-paper: #181f38; --cl-container: #1c2440; --cl-text: #f2f4f7;
    --cl-text2: #aab2c5; --cl-nav: #1c2440; --cl-success: #5cae86;
    --cl-info: #6ea8dd; --cl-border: rgba(242, 244, 247, 0.10);
  }
}

/* Menu Streamlit masqué ; l'en-tête reste (bouton d'ouverture de la barre latérale sur mobile) */
#MainMenu, footer, [data-testid="stAppDeployButton"] { display: none !important; }
header[data-testid="stHeader"] { background: transparent; }
.block-container { max-width: 1280px; padding-top: 2.5rem; }

/* ── Cartes de section (expanders) ── */
[data-testid="stExpander"] details {
  background: var(--cl-paper); border: 1px solid var(--cl-border);
  border-radius: 8px; box-shadow: 0 1px 2px rgba(17, 22, 41, 0.04);
}
[data-testid="stExpander"] summary { padding: 14px 18px; }
[data-testid="stExpander"] summary p {
  font-family: var(--cl-heading); font-weight: 700; font-size: 15px;
  letter-spacing: -0.01em;
}
[data-testid="stExpander"] summary:hover p { color: var(--cl-primary); }
[data-testid="stExpander"] details[open] > summary { border-bottom: 1px solid var(--cl-border); }
[data-testid="stExpander"] summary [data-testid="stIconMaterial"] { color: var(--cl-primary); }

/* Action principale (soumettre) = accent rouge */
.st-key-btn_submit button {
  background: var(--cl-secondary) !important; border-color: var(--cl-secondary) !important;
  color: #ffffff !important;
}
.st-key-btn_submit button:hover { filter: brightness(0.92); }

/* ── En-tête (bandeau navy) ── */
.af-hero {
  position: relative; overflow: hidden;
  background: var(--cl-nav); border-radius: 8px; padding: 28px 32px;
  display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
  gap: 16px 32px; margin-bottom: 16px;
}
.af-hero::before {
  content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 4px;
  background: var(--cl-secondary);
}
.af-hero-eyebrow {
  font-size: 11px; text-transform: uppercase; letter-spacing: 0.1em;
  color: var(--cl-on-nav2); margin-bottom: 6px;
}
.af-hero > div:first-child { flex: 1 1 360px; min-width: 0; }
.af-hero-title {
  font-family: var(--cl-heading); font-weight: 800; letter-spacing: -0.02em;
  font-size: 34px; line-height: 1.15; color: #ffffff !important; margin: 0;
}
.af-hero-sub { color: var(--cl-on-nav2); font-size: 15px; margin-top: 6px; max-width: 640px; }
.af-brand { text-align: right; line-height: 1.1; flex: 0 0 auto; }
.af-brand-main {
  font-family: var(--cl-heading); font-weight: 800; font-size: 36px;
  letter-spacing: -0.01em; color: #ffffff;
}
.af-brand-main .o { color: var(--cl-secondary); }
.af-brand-main .c { font-size: 18px; font-weight: 600; color: var(--cl-on-nav2); margin-left: 6px; }
.af-brand-tag {
  font-size: 11px; text-transform: uppercase; letter-spacing: 0.08em;
  color: var(--cl-on-nav2); margin-top: 6px;
}

/* ── Progression + étapes ── */
.af-progress {
  background: var(--cl-paper); border: 1px solid var(--cl-border); border-radius: 8px;
  padding: 16px 20px; margin: 4px 0 16px;
}
.af-progress-top {
  display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 4px 16px;
}
.af-progress-title { font-family: var(--cl-heading); font-weight: 700; color: var(--cl-text); }
.af-progress-meta { font-size: 13px; color: var(--cl-text2); }
.af-progress-meta b { font-family: var(--cl-heading); color: var(--cl-text); }
.af-bar { height: 6px; background: var(--cl-container); border-radius: 4px; overflow: hidden; margin: 10px 0 14px; }
.af-bar > div { height: 100%; background: var(--cl-secondary); border-radius: 4px; transition: width 0.2s ease-out; }
.af-bar.full > div { background: var(--cl-success); }
.af-steps { display: flex; flex-wrap: wrap; gap: 8px; }
.af-step {
  display: inline-flex; align-items: center; gap: 8px; padding: 6px 12px 6px 6px;
  border-radius: 8px; background: var(--cl-bg); border: 1px solid var(--cl-border);
  color: var(--cl-text2) !important; font-size: 13px; line-height: 1.2; text-decoration: none !important;
}
.af-step:hover { border-color: var(--cl-primary); color: var(--cl-text) !important; }
.af-step .n {
  width: 22px; height: 22px; border-radius: 50%; flex-shrink: 0;
  background: var(--cl-container); color: var(--cl-text);
  font-family: var(--cl-heading); font-size: 11px; font-weight: 700; line-height: 1;
  display: inline-flex; align-items: center; justify-content: center;
}
.af-step.done { color: var(--cl-text) !important; }
.af-step.done .n { background: var(--cl-success); color: #ffffff; }
.af-step.next { border-color: var(--cl-secondary); color: var(--cl-text) !important; }
.af-step.next .n { background: var(--cl-secondary); color: #ffffff; }
.af-step .opt { font-size: 11px; color: var(--cl-text2); }

/* ── Barre latérale (fond navy natif) ── */
.af-sb-brand {
  display: flex; align-items: center; gap: 12px;
  padding-bottom: 16px; margin-bottom: 8px; border-bottom: 1px solid var(--cl-on-nav-line);
}
.af-sb-mark {
  width: 36px; height: 36px; border-radius: 8px; background: var(--cl-secondary);
  color: #ffffff; font-family: var(--cl-heading); font-weight: 800; font-size: 14px;
  display: flex; align-items: center; justify-content: center; flex-shrink: 0;
}
.af-sb-title { font-family: var(--cl-heading); font-weight: 700; font-size: 15px; color: #ffffff; line-height: 1.2; }
.af-sb-sub { font-size: 12px; color: var(--cl-on-nav2); line-height: 1.3; }
.af-sb-label {
  display: flex; align-items: center; gap: 8px; margin: 12px 0 8px;
  font-size: 11px; text-transform: uppercase; letter-spacing: 0.08em; color: var(--cl-on-nav2);
}
.af-sb-label::before { content: ""; width: 3px; height: 12px; border-radius: 4px; background: var(--cl-secondary); }
.af-sb-url {
  font-family: monospace; font-size: 11px; color: var(--cl-on-nav); word-break: break-all;
  background: rgba(255, 255, 255, 0.06); border: 1px solid var(--cl-on-nav-line);
  border-radius: 8px; padding: 8px 10px; margin-bottom: 8px;
}
.af-chat-response {
  background: rgba(255, 255, 255, 0.06); border-left: 3px solid var(--cl-secondary);
  border-radius: 8px; padding: 10px 12px; font-size: 13px; line-height: 1.6;
  color: var(--cl-on-nav); margin-top: 8px;
}
.af-sb-logo {
  margin-top: 24px; padding-top: 16px; border-top: 1px solid var(--cl-on-nav-line);
  display: flex; justify-content: center;
}
.af-sb-logo img { width: 64%; max-width: 155px; max-height: 50px; object-fit: contain; opacity: 0.92; }

/* ── Écran de confirmation ── */
.af-done {
  background: var(--cl-paper); border: 1px solid var(--cl-border); border-radius: 8px;
  padding: 40px 24px 28px; text-align: center; margin-bottom: 16px;
}
.af-done-icon {
  width: 64px; height: 64px; border-radius: 50%; margin: 0 auto 16px;
  background: rgba(46, 125, 87, 0.12); color: var(--cl-success);
  display: flex; align-items: center; justify-content: center;
  font-size: 32px; font-weight: 700; line-height: 1;
}
.af-done-title {
  font-family: var(--cl-heading); font-weight: 800; letter-spacing: -0.02em;
  font-size: 26px; line-height: 1.2; color: var(--cl-text); margin: 0 0 8px;
}
.af-done-text { color: var(--cl-text2); max-width: 640px; margin: 0 auto; font-size: 15px; }
.af-recap {
  display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
  gap: 12px; margin-top: 24px; text-align: left;
}
.af-recap > div { background: var(--cl-bg); border-radius: 8px; padding: 12px 14px; }
.af-recap .k { font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--cl-text2); }
.af-recap .v {
  font-family: var(--cl-heading); font-weight: 700; color: var(--cl-text);
  margin-top: 2px; word-break: break-word;
}
.af-next { display: grid; gap: 8px; margin: 0 0 16px; }
.af-next > div {
  display: flex; align-items: center; gap: 12px; background: var(--cl-paper);
  border: 1px solid var(--cl-border); border-radius: 8px; padding: 12px 16px;
  color: var(--cl-text); font-size: 14px; line-height: 1.35;
}
.af-next .n {
  width: 26px; height: 26px; border-radius: 50%; flex-shrink: 0;
  background: var(--cl-primary); color: var(--cl-paper);
  font-family: var(--cl-heading); font-weight: 700; font-size: 12px; line-height: 1;
  display: flex; align-items: center; justify-content: center;
}

/* ── Mobile ── */
@media (max-width: 640px) {
  .block-container { padding-left: 1rem; padding-right: 1rem; padding-top: 3rem; }
  .af-hero { padding: 20px 20px 20px 24px; }
  .af-hero-title { font-size: 26px; }
  .af-hero-sub { font-size: 14px; }
  .af-brand { text-align: left; }
  .af-brand-main { font-size: 26px; }
  .af-brand-tag { display: none; }
  .af-progress { padding: 14px 16px; }
  .af-step { font-size: 12px; }
  .af-done { padding: 28px 16px 20px; }
  .af-done-title { font-size: 22px; }
}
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

# Textes de l'interface guidée (sections, aides, exemples, confirmation)
T["fr"].update(
    sec_infos="Informations générales", sec_contacts="Personnes contacts",
    sec_docs="Documents à fournir", sec_objectifs="Objectifs du client",
    sec_equipements="Liste des équipements", sec_priorites="Priorités stratégiques",
    sec_services="Services complémentaires", sec_pdf="Récapitulatif et envoi",
    intro_infos="Identifiez l'entreprise et le site à auditer. Les champs marqués * sont obligatoires.",
    intro_contacts="Indiquez la personne responsable de l'efficacité énergétique (obligatoire). "
                   "Les autres contacts sont facultatifs.",
    intro_docs="Joignez vos factures d'énergie des 12 à 36 derniers mois (PDF). "
               "Plus l'historique est complet, plus l'analyse sera précise.",
    intro_objectifs="Précisez ce que vous attendez de l'audit. Tous les champs sont facultatifs.",
    intro_equipements="Ajoutez une ligne par équipement avec le bouton + sous le tableau. "
                      "Ignorez les catégories qui ne vous concernent pas.",
    intro_services="Facultatif : cochez les services qui vous intéressent en complément de l'audit.",
    intro_pdf="Vérifiez vos informations, générez le PDF, puis soumettez le formulaire à notre équipe.",
    ph_client="Ex. : Biscuits Leclerc", ph_site="Ex. : Usine principale",
    ph_adresse="Ex. : 123, rue Principale", ph_ville="Ex. : Montréal",
    ph_province="Ex. : Québec", ph_cp="Ex. : H2X 1Y4", ph_neq="10 chiffres",
    ph_nom="Prénom Nom", ph_mail="nom@entreprise.com", ph_tel="Ex. : 514 555-0123",
    ph_ext="Ex. : 204", ph_temps="Ex. : 6 000", ph_ges="Ex. : 20",
    ph_roi="Ex. : 3 ans", ph_invest="Ex. : 250 000 $ en 2027",
    ph_autres_obj="Décrivez tout autre objectif ou contrainte (budget, échéance, subvention…)",
    ph_autres_svc="Ex. : audit de l'air comprimé, formation du personnel…",
    f_nom_ee="Nom du contact EE",
    prog_titre="Progression du formulaire", prog_sections="sections complétées",
    prog_next="Prochaine étape", prog_fini="Tout est prêt : vous pouvez soumettre le formulaire.",
    optionnel="facultatif", langue_lbl="Langue",
    sb_assistant="Assistant Audit Flash", sb_reprise="Lien de reprise",
    sb_reprise_aide="Conservez ce lien pour reprendre le formulaire plus tard.",
    hero_eyebrow="Soteck Clauger · Efficacité énergétique",
    hero_sub="Formulaire de prise de besoin pour votre audit énergétique industriel. "
             "Vos réponses sont sauvegardées automatiquement.",
    conf_titre="Merci, votre formulaire a bien été transmis",
    conf_texte="L'équipe Soteck Clauger a bien reçu vos informations et vos documents.",
    conf_client="Client", conf_site="Site", conf_eq="Équipements", conf_fichiers="Fichiers joints",
    conf_copie="Copie envoyée à",
    conf_suite="Et maintenant ?",
    conf_etape1="Notre équipe analyse vos informations et vos factures d'énergie.",
    conf_etape2="Un conseiller vous contacte pour préciser vos besoins et planifier la suite.",
    conf_retour="Revoir le formulaire", conf_nouveau="Nouveau formulaire",
    deja_soumis="Ce formulaire a déjà été soumis.",
)
T["en"].update(
    sec_infos="General information", sec_contacts="Contact persons",
    sec_docs="Documents to provide", sec_objectifs="Client objectives",
    sec_equipements="Equipment list", sec_priorites="Strategic priorities",
    sec_services="Additional services", sec_pdf="Summary and submission",
    intro_infos="Identify the company and the site to be audited. Fields marked * are required.",
    intro_contacts="Enter the person responsible for energy efficiency (required). "
                   "Other contacts are optional.",
    intro_docs="Attach your energy bills for the last 12 to 36 months (PDF). "
               "The more complete the history, the more accurate the analysis.",
    intro_objectifs="Tell us what you expect from the audit. All fields are optional.",
    intro_equipements="Add one row per piece of equipment with the + button below the table. "
                      "Skip the categories that do not apply to you.",
    intro_services="Optional: select the services you are interested in besides the audit.",
    intro_pdf="Review your information, generate the PDF, then submit the form to our team.",
    ph_client="E.g.: Acme Foods", ph_site="E.g.: Main plant",
    ph_adresse="E.g.: 123 Main Street", ph_ville="E.g.: Montreal",
    ph_province="E.g.: Quebec", ph_cp="E.g.: H2X 1Y4", ph_neq="10 digits",
    ph_nom="First Last", ph_mail="name@company.com", ph_tel="E.g.: 514 555-0123",
    ph_ext="E.g.: 204", ph_temps="E.g.: 6,000", ph_ges="E.g.: 20",
    ph_roi="E.g.: 3 years", ph_invest="E.g.: $250,000 in 2027",
    ph_autres_obj="Describe any other goal or constraint (budget, deadline, grant…)",
    ph_autres_svc="E.g.: compressed air audit, staff training…",
    f_nom_ee="EE contact name",
    prog_titre="Form completion", prog_sections="sections completed",
    prog_next="Next step", prog_fini="All set: you can submit the form.",
    optionnel="optional", langue_lbl="Language",
    sb_assistant="Audit Flash assistant", sb_reprise="Resume link",
    sb_reprise_aide="Keep this link to resume the form later.",
    hero_eyebrow="Soteck Clauger · Energy efficiency",
    hero_sub="Needs assessment form for your industrial energy audit. "
             "Your answers are saved automatically.",
    conf_titre="Thank you, your form has been submitted",
    conf_texte="The Soteck Clauger team has received your information and documents.",
    conf_client="Client", conf_site="Site", conf_eq="Equipment", conf_fichiers="Attached files",
    conf_copie="Copy sent to",
    conf_suite="What happens next?",
    conf_etape1="Our team reviews your information and energy bills.",
    conf_etape2="An advisor contacts you to clarify your needs and plan the next steps.",
    conf_retour="Back to the form", conf_nouveau="New form",
    deja_soumis="This form has already been submitted.",
)
for _lg in ("fr", "en"):
    T[_lg]["label_nom_ee"] = T[_lg]["label_nom"] + " *"
    T[_lg]["label_mail_ee"] = T[_lg]["label_mail"] + " *"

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
t = T[lang]

def _on_langue():
    """Changement de langue : les éditeurs d'équipements sont recréés
    à partir des données courantes (avec les libellés traduits)."""
    nouvelle = st.session_state.get("seg_langue") or st.session_state["langue"]
    if nouvelle != st.session_state["langue"]:
        st.session_state["langue"] = nouvelle
        st.session_state["_ed_ver"] = st.session_state.get("_ed_ver", 0) + 1

@st.cache_data(show_spinner=False)
def _img_b64(path):
    try:
        with open(path, "rb") as f:
            return base64.b64encode(f.read()).decode()
    except OSError:
        return ""

with st.sidebar:
    st.markdown("""
    <div class="af-sb-brand">
      <div class="af-sb-mark">AF</div>
      <div>
        <div class="af-sb-title">Audit Flash</div>
        <div class="af-sb-sub">Soteck Clauger</div>
      </div>
    </div>""", unsafe_allow_html=True)

    # ── Assistant IA ──
    st.markdown(f'<div class="af-sb-label">{t["sb_assistant"]}</div>', unsafe_allow_html=True)
    q_text = st.text_area(
        "Question",
        key="chatbot_input",
        placeholder=_L("Ex. : Qu'est-ce qu'un VFD ?", "E.g.: What is a VFD?"),
        height=80,
        label_visibility="collapsed"
    )
    c1, c2 = st.columns([3, 1])
    with c1:
        if st.button(_L("Envoyer", "Send"), key="btn_send", type="primary",
                     icon=":material/send:", width="stretch"):
            if q_text.strip():
                with st.spinner(_L("Réflexion…", "Thinking…")):
                    st.session_state["chatbot_response"] = groq_chat(q_text, lang)
            else:
                st.warning(_L("Écrivez une question.", "Write a question."))
    with c2:
        if st.button("", key="btn_clr", icon=":material/close:", help=_L("Effacer", "Clear"),
                     width="stretch"):
            st.session_state["chatbot_response"] = ""
    resp = st.session_state.get("chatbot_response", "")
    if resp:
        if resp.startswith(("Erreur","Clé","⚠️")):
            st.error(resp)
        else:
            _resp_html = html.escape(resp).replace("\n", "<br>")
            st.markdown(f'<div class="af-chat-response">{_resp_html}</div>', unsafe_allow_html=True)

    # ── Lien de reprise ──
    try:
        _host  = st.context.headers.get("host", "")
        _proto = "https" if "streamlit.app" in _host else "http"
        _base  = f"{_proto}://{_host}".rstrip("/") if _host else ""
    except Exception:
        _base = ""
    if not _base:
        try: _base = st.secrets.get("PUBLIC_BASE_URL", "").rstrip("/")
        except Exception: _base = ""

    resume_url = f"{_base}?form_id={form_id}" if _base else f"?form_id={form_id}"
    lbl_copier  = _L("Copier le lien", "Copy link")
    lbl_copied  = _L("Lien copié", "Link copied")

    st.markdown(f'<div class="af-sb-label">{t["sb_reprise"]}</div>', unsafe_allow_html=True)
    st.caption(t["sb_reprise_aide"])
    st.markdown(f'<div class="af-sb-url">{html.escape(resume_url)}</div>', unsafe_allow_html=True)

    _js_url = html.escape(json.dumps(resume_url), quote=True)
    _js_ok  = html.escape(json.dumps(lbl_copied), quote=True)
    _js_lbl = html.escape(json.dumps(lbl_copier), quote=True)
    st.iframe(
        f'''<style>html,body{{margin:0;padding:0;background:transparent}}</style>
        <button onclick="navigator.clipboard.writeText({_js_url}).then(()=>{{
            this.textContent={_js_ok};
            setTimeout(()=>{{this.textContent={_js_lbl};}},2000);}});"
            style="width:100%;height:38px;background:#d33f49;color:#ffffff;border:none;
                   border-radius:8px;font:600 14px Inter,Helvetica,Arial,sans-serif;cursor:pointer;">
            {html.escape(lbl_copier)}
        </button>''', height=44)

    _subj = urllib.parse.quote(_L("Formulaire Audit Flash – Soteck Clauger",
                                  "Flash Audit Form – Soteck Clauger"))
    _body = urllib.parse.quote(_L(
        "Bonjour,\n\nVoici le lien pour reprendre votre formulaire Audit Flash :\n\n"
        + resume_url + "\n\nCordialement,\nSoteck Clauger",
        "Hello,\n\nHere is the link to resume your Flash Audit form:\n\n"
        + resume_url + "\n\nBest regards,\nSoteck Clauger"))
    st.link_button(_L("Envoyer par courriel", "Send by email"),
                   f"mailto:?subject={_subj}&body={_body}",
                   icon=":material/mail:", width="stretch")

    if _base:
        try:
            import qrcode
            _img = qrcode.make(resume_url, border=2)
            _buf = BytesIO(); _img.save(_buf, "PNG"); _buf.seek(0)
            st.image(_buf, width=120, caption=_L("Scanner pour reprendre", "Scan to resume"))
        except Exception:
            pass
    else:
        st.caption(_L("Ajoutez PUBLIC_BASE_URL dans Secrets pour activer le QR code.",
                      "Add PUBLIC_BASE_URL to Secrets to enable the QR code."))

    _logo = _img_b64(os.path.join(BASE_DIR, "Image", "clauger-logo-white.png"))
    if _logo:
        st.markdown(f'<div class="af-sb-logo"><img src="data:image/png;base64,{_logo}" alt="Clauger"></div>',
                    unsafe_allow_html=True)

# ─────────────────────────────────────────────
# EN-TÊTE
# ─────────────────────────────────────────────
_c_vide, _c_lang = st.columns([5, 1], vertical_alignment="bottom")
with _c_lang:
    st.session_state["seg_langue"] = st.session_state["langue"]
    st.segmented_control(
        t["langue_lbl"], ["Français", "English"], key="seg_langue",
        format_func=lambda v: "FR" if v == "Français" else "EN",
        required=True, on_change=_on_langue, label_visibility="collapsed",
        width="stretch",
    )

st.markdown(f"""
<div class="af-hero">
  <div>
    <div class="af-hero-eyebrow">{t["hero_eyebrow"]}</div>
    <div class="af-hero-title">Audit Flash</div>
    <div class="af-hero-sub">{t["hero_sub"]}</div>
  </div>
  <div class="af-brand">
    <div class="af-brand-main">S<span class="o">Ø</span>TECK<span class="c">clauger</span></div>
    <div class="af-brand-tag">{_L("Traitement d'air + Efficacité énergétique 4.0",
                                  "Air treatment + Energy efficiency 4.0")}</div>
  </div>
</div>""", unsafe_allow_html=True)

if not SUPABASE_OK:
    st.warning(_L("Sauvegarde en ligne indisponible : le lien de reprise ne fonctionnera pas.",
                  "Online saving unavailable: the resume link will not work."),
               icon=":material/cloud_off:")
if st.session_state.pop("_erreur_reprise", False):
    st.error(_L("Impossible de récupérer le formulaire sauvegardé. Réessayez plus tard.",
                "Could not load the saved form. Please try again later."),
             icon=":material/error:")

# ─────────────────────────────────────────────
# ÉCRAN DE CONFIRMATION (après soumission)
# ─────────────────────────────────────────────
def _nouveau_formulaire():
    for k in list(st.session_state.keys()):
        if k != "langue":
            del st.session_state[k]
    st.query_params.clear()

def _revoir_formulaire():
    st.session_state["soumis_ok"] = False

if st.session_state.get("soumis_ok"):
    r = st.session_state.get("soumis_recap", {})
    cartes = "".join(
        f'<div><div class="k">{html.escape(str(k))}</div><div class="v">{html.escape(str(v))}</div></div>'
        for k, v in r.items())
    st.markdown(f"""
    <div class="af-done">
      <div class="af-done-icon">✓</div>
      <div class="af-done-title">{t["conf_titre"]}</div>
      <div class="af-done-text">{t["conf_texte"]}</div>
      <div class="af-recap">{cartes}</div>
    </div>""", unsafe_allow_html=True)
    if st.session_state.get("soumis_manquants"):
        st.warning(_L("Fichiers non joints (introuvables) : ", "Files not attached (not found): ")
                   + ", ".join(st.session_state["soumis_manquants"]), icon=":material/warning:")
    st.subheader(t["conf_suite"])
    st.markdown(f"""
    <div class="af-next">
      <div><span class="n">1</span>{t["conf_etape1"]}</div>
      <div><span class="n">2</span>{t["conf_etape2"]}</div>
    </div>""", unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    with c1:
        if st.session_state.get("pdf_bytes"):
            st.download_button(
                t["btn_dl"], data=st.session_state["pdf_bytes"],
                file_name=f"audit_flash_{_slug(st.session_state.get('pdf_sn','site'))}_"
                          f"{_slug(st.session_state.get('pdf_cn','client'))}.pdf",
                mime="application/pdf", icon=":material/download:", width="stretch")
    with c2:
        st.button(t["conf_retour"], key="btn_revoir", on_click=_revoir_formulaire,
                  icon=":material/edit_note:", width="stretch")
    with c3:
        st.button(t["conf_nouveau"], key="btn_nouveau", on_click=_nouveau_formulaire,
                  icon=":material/add:", width="stretch")
    st.stop()

# ─────────────────────────────────────────────
# PROGRESSION PAR SECTION
# ─────────────────────────────────────────────
SECTIONS = [  # (ancre, clé de titre, icône)
    ("infos", "sec_infos", ":material/apartment:"),
    ("contacts", "sec_contacts", ":material/group:"),
    ("docs", "sec_docs", ":material/description:"),
    ("objectifs", "sec_objectifs", ":material/flag:"),
    ("equipements", "sec_equipements", ":material/precision_manufacturing:"),
    ("priorites", "sec_priorites", ":material/tune:"),
    ("services", "sec_services", ":material/handyman:"),
    ("pdf", "sec_pdf", ":material/send:"),
]
SECTIONS_FACULTATIVES = {"services"}

def etat_sections():
    """{ancre: complétée ?} — calculé à partir des valeurs saisies."""
    s = st.session_state
    txt = lambda k: str(s.get(k, "") or "").strip()
    fichiers = (any(s.get(k) for k in ["fu_elec", "fu_comb", "fu_aut", "fu_pid"])
                or any((s.get("fichiers_sauves") or {}).values()))
    return {
        "infos": bool(txt("client_nom") and txt("site_nom")),
        "contacts": bool(txt("contact_ee_nom") and _email_ok(txt("contact_ee_mail"))),
        "docs": bool(fichiers or txt("temps_fonctionnement")),
        "objectifs": bool(txt("sauver_ges") or txt("roi_vise") or txt("investissement_prevu")
                          or txt("autres_objectifs")
                          or any(s.get(k) for k in ["economie_energie", "gain_productivite",
                                                    "remplacement_equipement"])),
        # eq_rows est mis à jour plus bas (éditeurs) : on regarde aussi les lignes
        # tout juste ajoutées pour que la puce passe au vert sans décalage.
        "equipements": any(
            eq_rows(k) or any(any(not _vide(v) and v is not False for v in r.values())
                              for r in (s.get(f"ed_{k}_{s.get('_ed_ver', 0)}") or {}).get("added_rows", []))
            for k in EQ_SCHEMA),
        # complétée dès qu'au moins un curseur a été déplacé (valeur par défaut : 5)
        "priorites": any(int(s.get(k, 5)) != 5 for k in PRIO_KEYS),
        "services": bool(any(s.get(k) for k in ["controle", "maintenance", "ventilation_service"])
                         or txt("autres_services")),
        "pdf": "pdf_bytes" in s,
    }

def section_label(ancre):
    i = [a for a, _, _ in SECTIONS].index(ancre)
    return f"{i + 1} · {t[SECTIONS[i][1]]}"

def section_icon(ancre):
    return dict((a, ic) for a, _, ic in SECTIONS)[ancre]

_etat = etat_sections()
_oblig = [a for a, _, _ in SECTIONS if a not in SECTIONS_FACULTATIVES]
_faites = sum(_etat[a] for a in _oblig)
_pct = int(_faites / len(_oblig) * 100)
_suivante = next((a for a in _oblig if not _etat[a]), None)

_chips = []
for i, (a, cle, _) in enumerate(SECTIONS, start=1):
    cls = "done" if _etat[a] else ("next" if a == _suivante else "")
    num = "✓" if _etat[a] else str(i)
    opt = f' <span class="opt">({t["optionnel"]})</span>' if a in SECTIONS_FACULTATIVES else ""
    _chips.append(f'<a class="af-step {cls}" href="#{a}"><span class="n">{num}</span>{t[cle]}{opt}</a>')

if _suivante:
    _meta = f'{t["prog_next"]} : <b>{t[dict((a, c) for a, c, _ in SECTIONS)[_suivante]]}</b>'
else:
    _meta = t["prog_fini"]

st.markdown(f"""
<div class="af-progress">
  <div class="af-progress-top">
    <div class="af-progress-title">{t["prog_titre"]} · {_faites}/{len(_oblig)} {t["prog_sections"]}</div>
    <div class="af-progress-meta">{_meta}</div>
  </div>
  <div class="af-bar{' full' if _pct == 100 else ''}"><div style="width:{_pct}%"></div></div>
  <div class="af-steps">{"".join(_chips)}</div>
</div>""", unsafe_allow_html=True)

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
def _section(ancre):
    """Ancre de navigation + carte de section (titre et icône fixes)."""
    st.markdown(f'<div id="{ancre}"></div>', unsafe_allow_html=True)
    return st.expander(section_label(ancre), icon=section_icon(ancre))

def _intro(cle):
    st.caption(t[cle])

with _section("infos"):
    _intro("intro_infos")
    c1, c2 = st.columns(2)
    with c1:
        st.text_input(t["label_client_nom"], placeholder=t["ph_client"], key="client_nom")
        st.text_input(t["label_site_nom"], placeholder=t["ph_site"], key="site_nom")
        st.text_input(t["label_adresse"], placeholder=t["ph_adresse"], key="adresse")
    with c2:
        st.text_input(t["label_ville"], placeholder=t["ph_ville"], key="ville")
        st.text_input(t["label_province"], placeholder=t["ph_province"], key="province")
        st.text_input(t["label_code_postal"], placeholder=t["ph_cp"], key="code_postal")
    neq = st.text_input(t["label_neq"], key="neq", help=t["help_neq"], placeholder=t["ph_neq"])
    neq_clean = re.sub(r"\D", "", neq or "")
    st.session_state["neq_clean"] = neq_clean
    if neq and not re.fullmatch(r"\d{10}", neq_clean):
        st.warning(_L("Format NEQ invalide : exactement 10 chiffres.",
                      "Invalid NEQ: exactly 10 digits required."), icon=":material/warning:")

# ═══════════════════════════════════════════════
# SECTION 2 — CONTACTS
# ═══════════════════════════════════════════════
with _section("contacts"):
    _intro("intro_contacts")
    st.markdown(f"**{t['sous_ee']}**")
    c1, c2 = st.columns(2)
    with c1:
        st.text_input(t["label_nom_ee"], placeholder=t["ph_nom"], key="contact_ee_nom")
        st.text_input(t["label_mail_ee"], help=t["help_mail"], placeholder=t["ph_mail"],
                      key="contact_ee_mail")
    with c2:
        st.text_input(t["label_tel"], help=t["help_tel"], placeholder=t["ph_tel"], key="contact_ee_tel")
        st.text_input(t["label_ext"], placeholder=t["ph_ext"], key="contact_ee_ext")
    ee_mail = st.session_state.get("contact_ee_mail", "")
    if ee_mail and not _email_ok(ee_mail):
        st.warning(_L("Courriel invalide : vérifiez le format (nom@entreprise.com).",
                      "Invalid email: check the format (name@company.com)."), icon=":material/warning:")

    st.divider()
    st.markdown(f"**{t['sous_maint']}** · <small>{t['optionnel']}</small>", unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        st.text_input(t["label_nom"], placeholder=t["ph_nom"], key="contact_maint_nom")
        st.text_input(t["label_mail"], placeholder=t["ph_mail"], key="contact_maint_mail")
    with c2:
        st.text_input(t["label_tel"], placeholder=t["ph_tel"], key="contact_maint_tel")
        st.text_input(t["label_ext"], placeholder=t["ph_ext"], key="contact_maint_ext")

    st.divider()
    st.markdown(f"**{t['titre_rempli']}**")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.text_input(t["label_nom"], placeholder=t["ph_nom"], key="rempli_nom")
        if not isinstance(st.session_state.get("rempli_date"), date):
            st.session_state["rempli_date"] = date.today()
        st.date_input(t["label_date"], key="rempli_date", format="DD/MM/YYYY")
    with c2:
        st.text_input(t["label_mail"], placeholder=t["ph_mail"], key="rempli_mail")
    with c3:
        st.text_input(t["label_tel"], placeholder=t["ph_tel"], key="rempli_tel")
        st.text_input(t["label_ext"], placeholder=t["ph_ext"], key="rempli_ext")

    st.divider()
    st.markdown(f"**{t['sous_sign']}**")
    c1, c2 = st.columns(2)
    with c1:
        st.text_input(t["label_nom"], placeholder=t["ph_nom"], key="sign_nom")
    with c2:
        st.text_input(t["label_mail"], help=t["help_mail"], placeholder=t["ph_mail"], key="sign_mail")
        sm = st.session_state.get("sign_mail", "")
        if sm and not _email_ok(sm):
            st.warning(_L("Courriel du signataire invalide.", "Invalid signatory email."),
                       icon=":material/warning:")

# ═══════════════════════════════════════════════
# SECTION 3 — DOCUMENTS
# ═══════════════════════════════════════════════
with _section("docs"):
    _intro("intro_docs")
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
    st.text_input(t["label_temps"], placeholder=t["ph_temps"], key="temps_fonctionnement")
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
                      "you leave the page before submitting."), icon=":material/cloud_off:")
    _sauves = st.session_state.get("fichiers_sauves", {})
    _lignes = []
    for cat, (lbl, files) in zip(FICHIER_CATS, all_f.items()):
        noms = list(dict.fromkeys([f.name for f in files] + list(_sauves.get(cat, []))))
        _lignes += [f"- :material/picture_as_pdf: `{n}` — {lbl}" for n in noms]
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
with _section("objectifs"):
    _intro("intro_objectifs")
    c1, c2 = st.columns(2)
    with c1:
        st.text_input(t["label_ges"], help=t["help_ges"], placeholder=t["ph_ges"], key="sauver_ges")
        st.checkbox(t["label_eco"],  key="economie_energie")
        st.checkbox(t["label_prod"], key="gain_productivite")
    with c2:
        st.text_input(t["label_roi"], placeholder=t["ph_roi"], key="roi_vise")
        st.checkbox(t["label_rempl"], key="remplacement_equipement")
        st.text_input(t["label_invest"], placeholder=t["ph_invest"], key="investissement_prevu")
    st.text_area(t["label_autres_obj"], placeholder=t["ph_autres_obj"], key="autres_objectifs")

# ═══════════════════════════════════════════════
# SECTION 5 — ÉQUIPEMENTS
# ═══════════════════════════════════════════════
with _section("equipements"):
    _intro("intro_equipements")
    _tabs = st.tabs([t[EQ_TAB[k]] for k in EQ_SCHEMA])
    for _tab, _k in zip(_tabs, EQ_SCHEMA):
        with _tab:
            make_editor(_k)

# ═══════════════════════════════════════════════
# SECTION 6 — PRIORITÉS
# ═══════════════════════════════════════════════
with _section("priorites"):
    _intro("intro_prio")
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
        _poids = pd.DataFrame({
            "Axe": [t["r_ener"], t["r_roi"], t["r_ges"], t["r_prod"], t["r_maint"]],
            "%": [round(w[k] * 100) for k in
                  ["poids_energie","poids_roi","poids_ges","poids_prod","poids_maintenance"]],
        })
        st.bar_chart(_poids, x="Axe", y="%", horizontal=True, sort="-%",
                     x_label="", y_label="", height=220)
    else:
        for _k in ["poids_energie","poids_roi","poids_ges","poids_prod","poids_maintenance"]:
            st.session_state[_k] = 0.0
        st.warning(t["warning_prio"], icon=":material/warning:")

# ═══════════════════════════════════════════════
# SECTION 7 — SERVICES
# ═══════════════════════════════════════════════
with _section("services"):
    _intro("intro_services")
    c1, c2, c3 = st.columns(3)
    with c1: st.checkbox(t["label_controle"],   key="controle")
    with c2: st.checkbox(t["label_maintenance"], key="maintenance")
    with c3: st.checkbox(t["label_ventilation"], key="ventilation_service")
    st.text_area(t["label_autres_svc"], placeholder=t["ph_autres_svc"], key="autres_services")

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

    NAVY, ROUGE, TEXTE, GRIS = (28, 54, 108), (211, 63, 73), (17, 22, 41), (91, 98, 117)

    def sec(txt):
        # Bandeau de section navy + liseré rouge (charte Clauger)
        pdf.ln(3)
        y = pdf.get_y()
        pdf.set_fill_color(*ROUGE)
        pdf.rect(pdf.l_margin, y, 1.5, 8, style="F")
        pdf.set_fill_color(*NAVY)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font(F, "B", 11)
        pdf.set_x(pdf.l_margin + 1.5)
        pdf.cell(0, 8, "  " + txt, new_x=XPos.LMARGIN, new_y=YPos.NEXT, fill=True)
        pdf.set_text_color(*TEXTE)
        pdf.ln(1.5)

    def ligne(txt, bold=False, h=6):
        pdf.set_font(F, "B" if bold else "", 10)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(0, h, txt, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    try: pdf.image(os.path.join(BASE_DIR, "Image", "Logo Soteck.jpg"), x=160, y=8, w=35)
    except Exception: pass

    pdf.set_text_color(*NAVY)
    pdf.set_font(F, "B", 18)
    pdf.cell(0, 10, _L("AUDIT FLASH – Résumé", "FLASH AUDIT – Summary"),
             new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_text_color(*GRIS)
    pdf.set_font(F, "", 9)
    pdf.cell(0, 6, _L("Généré le ", "Generated on ") + date.today().strftime("%d/%m/%Y"),
             new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_draw_color(*ROUGE)
    pdf.set_line_width(0.8)
    pdf.line(pdf.l_margin, pdf.get_y() + 2, pdf.l_margin + 24, pdf.get_y() + 2)
    pdf.set_text_color(*TEXTE)
    pdf.ln(10)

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

_pdf_genere = False
with _section("pdf"):
    _intro("intro_pdf")
    st.info(t["info_note"], icon=":material/cloud_done:")

    col_g, col_d = st.columns(2)
    with col_g:
        if st.button(t["btn_gen"], key="btn_gen", type="primary",
                     icon=":material/picture_as_pdf:", width="stretch"):
            missing = []
            cn, sn = _s("client_nom"), _s("site_nom")
            en, em = _s("contact_ee_nom"), _s("contact_ee_mail")
            if not cn: missing.append(t["f_client"])
            if not sn: missing.append(t["f_site"])
            if not en: missing.append(t["f_nom_ee"])
            if not _email_ok(em): missing.append(t["f_mail"])
            if missing:
                st.error(f"{t['err_missing']} {', '.join(missing)}", icon=":material/error:")
            else:
                try:
                    st.session_state["pdf_bytes"] = generer_pdf()
                    st.session_state["pdf_cn"] = cn
                    st.session_state["pdf_sn"] = sn
                    st.session_state["_msg_pdf"] = True
                    _pdf_genere = True
                except Exception as e:
                    st.error(_L(f"Erreur lors de la génération du PDF : {e}",
                                f"Error while generating the PDF: {e}"))
            if _pdf_genere:
                st.rerun()  # met à jour la progression (section 8 complétée)
    with col_d:
        if "pdf_bytes" in st.session_state:
            cn = st.session_state.get("pdf_cn","client")
            sn = st.session_state.get("pdf_sn","site")
            st.download_button(
                t["btn_dl"], data=st.session_state["pdf_bytes"],
                file_name=f"audit_flash_{_slug(sn)}_{_slug(cn)}.pdf",
                mime="application/pdf", icon=":material/download:", width="stretch"
            )
    if st.session_state.pop("_msg_pdf", False) and not _pdf_genere:
        st.success(t["ok_pdf"], icon=":material/check_circle:")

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
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            icon=":material/table_view:"
        )

# ── Soumission email ──────────────────────
st.write("")

if "email_en_cours" not in st.session_state:
    st.session_state.email_en_cours = False

if "email_deja_envoye" not in st.session_state:
    st.session_state.email_deja_envoye = False

_soumis_ok = False
if st.session_state.email_deja_envoye:
    st.caption(t["deja_soumis"])
elif "pdf_bytes" not in st.session_state:
    st.caption(t["err_pdf"])

if st.button(
    t["btn_soumettre"],
    key="btn_submit",
    type="primary",
    icon=":material/send:",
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
            st.session_state["soumis_manquants"] = manquants
            _nb_fichiers = sum(len(v) for v in noms_fichiers().values())
            st.session_state["soumis_recap"] = {
                t["conf_client"]: cn or NA,
                t["conf_site"]: sn or NA,
                t["conf_eq"]: sum(len(eq_rows(k)) for k in EQ_SCHEMA),
                t["conf_fichiers"]: _nb_fichiers,
                **({t["conf_copie"]: ", ".join(cc)} if cc else {}),
            }
            _soumis_ok = True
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

if _soumis_ok:
    st.session_state["soumis_ok"] = True
    st.rerun()  # affiche l'écran de confirmation
