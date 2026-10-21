
import io
import pandas as pd
from imap_tools import MailBox, AND
from sqlalchemy import create_engine

# 1. PostgreSQL Database Connection
DB_USER = 'postgres'
DB_PASSWORD = 'nabiltazi'
engine = create_engine(f'postgresql://{DB_USER}:{DB_PASSWORD}@localhost:5432/projet_info')

# 2. Email Credentials
IMAP_SERVER = 'imap.gmail.com'
EMAIL = 'zecamolimo@gmail.com'
PASSWORD = 'exufowapjuckzsjx'

# 3. Connect to Inbox
with MailBox(IMAP_SERVER).login(EMAIL, PASSWORD, 'INBOX') as mailbox:
    # Look for unread emails containing the Excel file
    for msg in mailbox.fetch(AND(seen=False, subject='Data Upload')):
        for att in msg.attachments:
            if att.filename.endswith(('.xlsx', '.xls')):
                print(f"Processing attachment: {att.filename}")

                # 4. Read Excel directly from memory
                file_bytes = io.BytesIO(att.payload)
                df = pd.read_excel(file_bytes)

                # 5. Extract specific columns
                target_columns = ['name', 'id', 'date', 'creneau', 'email']
                df_filtered = df[target_columns].dropna(subset=['id']).copy()

                # AJOUT 1 : Vérifier les doublons
                # Lire les données déjà présentes dans PostgreSQL
                try:
                    df_existing = pd.read_sql(
                        "SELECT id, date, creneau FROM records",
                        con=engine
                    )
                except Exception:
                    df_existing = pd.DataFrame(
                        columns=['id', 'date', 'creneau']
                    )

                # Uniformiser les valeurs pour comparer
                for data in [df_filtered, df_existing]:
                    data['id'] = data['id'].astype(str).str.strip()
                    data['date'] = pd.to_datetime(
                        data['date'], errors='coerce', dayfirst=True
                    ).dt.strftime('%Y-%m-%d')
                    data['creneau'] = (
                        data['creneau'].astype(str)
                        .str.replace(' ', '', regex=False)
                        .str.replace('–', '-', regex=False)
                    )

                # Supprimer les doublons dans le fichier Excel
                df_filtered = df_filtered.drop_duplicates(
                    subset=['id', 'date', 'creneau']
                )

                # Conserver seulement les nouvelles inscriptions
                df_filtered = df_filtered.merge(
                    df_existing.drop_duplicates(),
                    on=['id', 'date', 'creneau'],
                    how='left',
                    indicator=True
                )

                df_filtered = df_filtered[
                    df_filtered['_merge'] == 'left_only'
                ].drop(columns=['_merge'])

                # AJOUT 2 : Trier par date et créneau
                # Fonctionne pour les créneaux HH:MM-HH:MM
                df_filtered = df_filtered.sort_values(
                    by=['date', 'creneau']
                )

                # 6. Insert into PostgreSQL
                df_filtered.to_sql(
                    'records',
                    con=engine,
                    if_exists='append',
                    index=False
                )

                print(f"Successfully inserted {len(df_filtered)} records.")

# AJOUT 3 : Afficher les données triées
df_check = pd.read_sql(
    "SELECT * FROM records ORDER BY date, creneau;",
    con=engine
)
print(df_check)


