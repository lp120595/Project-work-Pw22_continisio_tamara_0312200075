import sqlite3


class DatabaseManager:

    def __init__(self, db_name: str = "popart.db"):
        self.db_name = db_name
        self.init_db()

    def get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_name)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def init_db(self):
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Tabella Utenti
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS Utenti (
                    id_utente INTEGER PRIMARY KEY AUTOINCREMENT,
                    nome_cognome TEXT NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    ruolo TEXT NOT NULL DEFAULT 'Visitatore'
                );
            """)

            # Tabella Eventi 
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS Eventi (
                    id_evento INTEGER PRIMARY KEY AUTOINCREMENT,
                    titolo TEXT NOT NULL,
                    data_evento TEXT NOT NULL,
                    sala TEXT NOT NULL,
                    posti_totali INTEGER NOT NULL,
                    posti_disponibili INTEGER NOT NULL
                );
            """)

            # Tabella Prenotazioni
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS Prenotazioni (
                    id_prenotazione INTEGER PRIMARY KEY AUTOINCREMENT,
                    id_utente INTEGER NOT NULL,
                    id_evento INTEGER NOT NULL,
                    num_biglietti INTEGER NOT NULL,
                    data_prenotazione TEXT NOT NULL,
                    FOREIGN KEY (id_utente) REFERENCES Utenti(id_utente),
                    FOREIGN KEY (id_evento) REFERENCES Eventi(id_evento)
                );
            """)

            # Tabella Feedback
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS Feedback (
                    id_feedback INTEGER PRIMARY KEY AUTOINCREMENT,
                    id_utente INTEGER NOT NULL,
                    id_evento INTEGER NOT NULL,
                    voto INTEGER NOT NULL CHECK(voto BETWEEN 1 AND 5),
                    commento TEXT,
                    FOREIGN KEY (id_utente) REFERENCES Utenti(id_utente),
                    FOREIGN KEY (id_evento) REFERENCES Eventi(id_evento)
                );
            """)

            # inserimento mostre Pop Art
            cursor.execute("SELECT COUNT(*) FROM Eventi;")
            if cursor.fetchone()[0] == 0:
                mostre=[
                    ("Andy Warhol: Icons & Seriality", "2026-12-10 10:00", "Sala 1 - Pop Art", 30, 30),
                    ("Roy Lichtenstein: Fumetto su Tela", "2026-12-14 15:00", "Sala 2 - Contemporanea", 25, 25),
                    ("Pop Art Italiana anni '60", "2026-12-18 18:00", "Sala 3 - Eventi", 40, 40),
                ]
            
                cursor.executemany(
                                """
                                INSERT INTO Eventi (titolo, data_evento, sala, posti_totali, posti_disponibili)
                                VALUES (?, ?, ?, ?, ?);
                                """,
                                mostre,
                )
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS Assistenza (
                    id_assistenza INTEGER PRIMARY KEY AUTOINCREMENT,
                    id_utente INTEGER NOT NULL,
                    oggetto TEXT NOT NULL,
                    messaggio TEXT NOT NULL,
                    data_richiesta TEXT NOT NULL,
                    FOREIGN KEY (id_utente) REFERENCES Utenti(id_utente)
                );
            """)

            conn.commit()


if __name__ == "__main__":
    db = DatabaseManager()
    print("Database 'popart.db' inizializzato correttamente.")