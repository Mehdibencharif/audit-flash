# Audit Flash – Soteck Clauger

Formulaire Streamlit de prise de besoin pour un audit énergétique industriel.
Le client remplit ses informations, contacts, objectifs, équipements et priorités ;
l'application génère un PDF et un export Excel, puis envoie le tout par courriel
à l'équipe Soteck avec les factures téléversées.

## Fonctionnalités

- Formulaire bilingue (FR / EN), thème clair / sombre
- Sauvegarde automatique dans Supabase et **lien de reprise** (+ QR code)
- Fichiers téléversés conservés dans Supabase Storage (retrouvés à la reprise)
- PDF et Excel récapitulatifs (bilingues)
- Envoi par courriel (SMTP2GO) avec pièces jointes
- Assistant IA (Groq) dans la barre latérale

## Lancer en local

```bash
pip install -r requirements.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # puis remplir
streamlit run audit_flash.py
```

## Configuration Supabase

Table `forms` :

| colonne         | type        |
|-----------------|-------------|
| `form_id`       | text (PK)   |
| `data`          | jsonb       |
| `email_contact` | text        |
| `status`        | text (`en_cours` / `soumis`) |

Bucket Storage : `audit-flash` (privé), ou le nom défini dans `SUPABASE_BUCKET`.
