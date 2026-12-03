"""Tests de bout en bout de l'application (Supabase et SMTP simules).

Lancer :  pip install -r requirements.txt pypdf
          python tests/test_app.py
"""
import sys, os, io, datetime
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "fake"))
import supabase as fake
from streamlit.testing.v1 import AppTest
APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "audit_flash.py")
FID = "11111111-2222-3333-4444-555555555555"
SECRETS = {"SUPABASE_URL": "x", "SUPABASE_KEY": "y"}
ok = True
def check(cond, msg):
    global ok
    print(("PASS " if cond else "FAIL ") + msg); ok &= bool(cond)
def new(qp=None):
    at = AppTest.from_file(APP, default_timeout=60)
    for k, v in SECRETS.items(): at.secrets[k] = v
    if qp: at.query_params["form_id"] = qp
    return at

# 1. Démarrage à vide : aucune erreur, aucune ligne vide créée en base
at = new().run()
check(not at.exception, f"démarrage sans erreur {[e.value[:200] for e in at.exception]}")
check(len(fake.DB) == 0, "pas de ligne Supabase créée pour un visiteur qui n'a rien saisi")

# 2. Ancien format de sauvegarde (avant correctif) -> reprise
fake.DB[FID] = {"data": {
    "client_nom": "Biscuits Test", "site_nom": "Usine 1", "neq_clean": "1140007365",
    "rempli_date": "2026-11-20", "priorite_roi": 8, "controle": True,
    "chaudieres": [{"Nom": "C1", "Type": "Gaz", "Rendement (%)": "82", "Micro modulation ?": "oui"}],
    "compresseur": [{"Nom": "K1", "Power (HP)": "50", "VFD?": True}],
    "frigo": [], "pompes": [], "ventilation_eq": [], "machines": [], "eclairage": [], "depoussieur": [],
}}
at = new(FID).run()
check(not at.exception, f"reprise ancien format sans plantage {[e.value[:300] for e in at.exception]}")
ss = at.session_state
check(ss["client_nom"] == "Biscuits Test", "client restauré")
check(ss["neq"] == "1140007365", "NEQ restauré dans le champ")
check(ss["rempli_date"] == datetime.date(2026, 11, 20), "date restaurée")
check(ss["priorite_roi"] == 8, "priorité restaurée")
check(ss["eq_chaudieres"][0]["type"] == "Gaz" and ss["eq_chaudieres"][0]["micro_modulation"] is True,
      "chaudière migrée depuis l'ancien format FR")
check(ss["eq_compresseur"][0]["vfd"] is True and ss["eq_compresseur"][0]["puissance"] == "50",
      "compresseur migré depuis l'ancien format EN")

# 3. Changement de langue : équipements conservés
at.button(key="btn_en").click().run()
check(not at.exception, "passage en anglais sans erreur")
check(at.session_state["langue"] == "English", "langue = English")
check(len(at.session_state["eq_chaudieres"]) == 1 and at.session_state["eq_chaudieres"][0]["nom"] == "C1",
      "chaudière conservée après changement de langue")
at.button(key="btn_fr").click().run()
check(len(at.session_state["eq_compresseur"]) == 1, "compresseur conservé après retour en français")

# 4. Génération PDF (EN) et contenu
at.button(key="btn_en").click().run()
gen = [b for b in at.button if b.label == "Generate PDF"][0]
gen.click().run()
check(not at.exception and "pdf_bytes" in at.session_state, "PDF généré")
from pypdf import PdfReader
txt = "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(at.session_state["pdf_bytes"])).pages)
check("FLASH AUDIT" in txt and "Generated on" in txt, "PDF en anglais")
check("Généré" not in txt and "Oui" not in txt, "aucun texte français dans le PDF anglais")
check("C1" in txt and "Gaz" in txt and "K1" in txt, "équipements présents dans le PDF")
check("%  :" not in txt and "GHG reduction target (%) : N/A" in txt, "GES vide => N/A (plus de '%' seul)")

# 5. Sauvegarde dans le nouveau format, puis reprise
at.text_input(key="ville").input("Montréal").run()
saved = fake.DB[FID]["data"]
check(saved.get("ville") == "Montréal" and "eq_chaudieres" in saved, "autosave au nouveau format")
at2 = new(FID).run()
check(not at2.exception, "reprise nouveau format sans plantage")
check(at2.session_state["ville"] == "Montréal" and at2.session_state["eq_chaudieres"][0]["nom"] == "C1",
      "données et équipements retrouvés à la reprise")
check(at2.session_state["langue"] == "English", "langue retrouvée à la reprise")

# 6. Réponse IA échappée
at2.session_state["chatbot_response"] = "<script>alert(1)</script>"
at2.run()
html_blocks = [m.value for m in at2.markdown if "chat-response" in m.value]
check(html_blocks and "<script>" not in html_blocks[0], "réponse IA échappée")


# 7. Lien piégé : form_id non UUID rejeté
fake.DB.clear()
at3 = new("x');alert(1);//").run()
check(not at3.exception and at3.session_state["form_id"] != "x');alert(1);//", "form_id malveillant rejeté")

# 8. Soumission : fichier sauvegardé lors d'une visite précédente joint au courriel
import smtplib
SENT = []
class FakeSMTP:
    def __init__(s, *a, **k): pass
    def __enter__(s): return s
    def __exit__(s, *a): return False
    def ehlo(s): pass
    def starttls(s): pass
    def login(s, u, p): pass
    def send_message(s, m): SENT.append(m)
smtplib.SMTP = FakeSMTP
fake.DB[FID] = {"data": {"client_nom": "Biscuits Test", "site_nom": "Usine 1",
    "contact_ee_mail": "client@exemple.com", "langue": "Français",
    "fichiers": {"elec": ["facture 2025.pdf"]}}}
fake.STORE[f"{FID}/elec/facture_2025.pdf"] = b"%PDF-1.4 test"
at4 = new(FID); at4.secrets["email_password"] = "pw"; at4.run()
[b for b in at4.button if b.label == "Générer le PDF"][0].click().run()
[b for b in at4.button if b.label == "Soumettre le formulaire"][0].click().run()
check(not at4.exception and len(SENT) == 1, f"courriel envoyé {[e.value[:200] for e in at4.exception]}")
m = SENT[0]
noms = [a.get_filename() for a in m.iter_attachments()]
check("facture 2025.pdf" in noms and any(n.startswith("AuditFlash_") for n in noms),
      f"PDF + facture sauvegardée en pièces jointes {noms}")
check(m["Cc"] == "client@exemple.com", "client en copie")
check(fake.DB[FID].get("status") == "soumis", "statut 'soumis' enregistré")


# 9. Assistant IA : nouveau modèle Groq + réponse affichée
import requests
APPELS = []
class _Rep:
    status_code = 200
    def json(s): return {"choices": [{"message": {"content": "Un VFD est un variateur de vitesse."}}]}
def _post(url, headers=None, json=None, timeout=None):
    APPELS.append(json); return _Rep()
requests.post = _post
at5 = new(); at5.secrets["GROQ_API_KEY"] = "gsk_test"; at5.run()
at5.text_area(key="chatbot_input").input("C'est quoi un VFD ?").run()
at5.button(key="btn_send").click().run()
check(APPELS and APPELS[-1]["model"] == "openai/gpt-oss-20b", "assistant : modèle Groq actuel utilisé")
check(any("variateur de vitesse" in m.value for m in at5.markdown), "assistant : réponse affichée")

print("\nRÉSULTAT:", "TOUT OK" if ok else "ÉCHECS")
sys.exit(0 if ok else 1)
