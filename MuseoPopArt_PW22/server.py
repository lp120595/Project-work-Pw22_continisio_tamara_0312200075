import json
import re
from datetime import datetime
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse

from database import DatabaseManager

HOST = "127.0.0.1"
PORT = 8000


class Museo:

    def __init__(self, db: DatabaseManager):
        self.db = db

    def lista_eventi(self) -> list:
        with self.db.get_connection() as conn:
            righe = conn.execute("SELECT * FROM Eventi ORDER BY id_evento ASC;").fetchall()
            return [dict(r) for r in righe]
        
    def _valida_email(self, email: str):
        pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
        if not re.match(pattern, email):
            raise ValueError("Inserisci un indirizzo email valido (es. nome@dominio.it).")
   

    def _ottieni_o_crea_utente(self, conn, nome_cognome: str, email: str) -> int:
        self._valida_email(email)
        utente = conn.execute(
            "SELECT id_utente FROM Utenti WHERE email = ?;", (email,)
        ).fetchone()
        if utente:
            return utente["id_utente"]
        cur = conn.execute(
            "INSERT INTO Utenti (nome_cognome, email, ruolo) VALUES (?, ?, 'Visitatore');",
            (nome_cognome, email),
        )
        return cur.lastrowid

    def crea_prenotazione(self, dati: dict) -> dict:
        nome_cognome = str(dati.get("nome_cognome", "")).strip()
        email = str(dati.get("email", "")).strip().lower()
        id_evento = int(dati.get("id_evento", 0))
        num_biglietti = int(dati.get("num_biglietti", 1))

        if not nome_cognome or not email or id_evento <= 0 or num_biglietti <= 0:
            raise ValueError("Inserisci nome e cognome, email, evento e numero biglietti.")

        with self.db.get_connection() as conn:
            evento = conn.execute(
                "SELECT titolo, posti_disponibili FROM Eventi WHERE id_evento = ?;",
                (id_evento,),
            ).fetchone()
            if not evento:
                raise ValueError("Nessuna mostra/eventi presenti.")
            if evento["posti_disponibili"] < num_biglietti:
                raise ValueError(
                    f"Posti non sufficienti: disponibili solo {evento['posti_disponibili']}."
                )

            id_utente = self._ottieni_o_crea_utente(conn, nome_cognome, email)
            nuovi_posti = evento["posti_disponibili"] - num_biglietti
            conn.execute(
                "UPDATE Eventi SET posti_disponibili = ? WHERE id_evento = ?;",
                (nuovi_posti, id_evento),
            )
            data_ora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cur = conn.execute(
                """
                INSERT INTO Prenotazioni (id_utente, id_evento, num_biglietti, data_prenotazione)
                VALUES (?, ?, ?, ?);
                """,
                (id_utente, id_evento, num_biglietti, data_ora),
            )
            conn.commit()
            return {
                "id_prenotazione": cur.lastrowid,
                "messaggio": f"Prenotazione confermata per '{evento['titolo']}' ({num_biglietti} biglietti).",
                "posti_disponibili": nuovi_posti,
            }

    def crea_feedback(self, dati: dict) -> dict:
        nome_cognome = str(dati.get("nome_cognome", "")).strip()
        email = str(dati.get("email", "")).strip().lower()
        id_evento = int(dati.get("id_evento", 0))
        voto = int(dati.get("voto", 5))
        commento = str(dati.get("commento", "")).strip()

        if not nome_cognome or not email or id_evento <= 0 or not (1 <= voto <= 5):
            raise ValueError("Compila nome e cognome, email, evento e un voto da 1 a 5.")

        with self.db.get_connection() as conn:
            evento = conn.execute(
                "SELECT titolo FROM Eventi WHERE id_evento = ?;", (id_evento,)
            ).fetchone()
            if not evento:
                raise ValueError("Evento selezionato non valido.")

            id_utente = self._ottieni_o_crea_utente(conn, nome_cognome, email)
            cur = conn.execute(
                """
                INSERT INTO Feedback (id_utente, id_evento, voto, commento)
                VALUES (?, ?, ?, ?);
                """,
                (id_utente, id_evento, voto, commento),
            )
            conn.commit()
            return {
                "id_feedback": cur.lastrowid,
                "messaggio": f"Grazie {nome_cognome} per il tuo Feedback! Il tuo commento è stato salvato per '{evento['titolo']}'.",
            }

    def dashboard(self) -> dict:
        with self.db.get_connection() as conn:
            kpi = conn.execute("""
                SELECT
                    (SELECT COUNT(*) FROM Eventi) AS totale_eventi,
                    (SELECT COALESCE(SUM(num_biglietti), 0) FROM Prenotazioni) AS biglietti_prenotati,
                    (SELECT COUNT(*) FROM Utenti) AS totale_utenti,
                    (SELECT ROUND(AVG(voto), 2) FROM Feedback) AS media_voti
            """).fetchone()

            prenotazioni = conn.execute("""
                SELECT p.id_prenotazione, u.nome_cognome, u.email,
                       e.titolo AS evento, p.num_biglietti, p.data_prenotazione
                FROM Prenotazioni p
                JOIN Utenti u ON p.id_utente = u.id_utente
                JOIN Eventi e ON p.id_evento = e.id_evento
                ORDER BY p.id_prenotazione DESC;
            """).fetchall()

            feedback = conn.execute("""
                SELECT f.id_feedback, u.nome_cognome, e.titolo AS evento,
                       f.voto, f.commento
                FROM Feedback f
                JOIN Utenti u ON f.id_utente = u.id_utente
                JOIN Eventi e ON f.id_evento = e.id_evento
                ORDER BY f.id_feedback DESC;
            """).fetchall()

        
            assistenza = conn.execute("""
                SELECT a.id_assistenza, u.nome_cognome, u.email,
                       a.oggetto, a.messaggio, a.data_richiesta
                FROM Assistenza a
                JOIN Utenti u ON a.id_utente = u.id_utente
                ORDER BY a.id_assistenza DESC;
            """).fetchall()

            return {
                "kpi": dict(kpi),
                "prenotazioni": [dict(r) for r in prenotazioni],
                "assistenza": [dict(r) for r in assistenza],
                "feedback": [dict(r) for r in feedback],
            }
        
    def lista_recensioni_pubbliche(self) -> list:
        with self.db.get_connection() as conn:
            righe = conn.execute("""
                SELECT f.id_feedback, u.nome_cognome, e.titolo AS evento,
                       f.voto, f.commento
                FROM Feedback f
                JOIN Utenti u ON f.id_utente = u.id_utente
                JOIN Eventi e ON f.id_evento = e.id_evento
                ORDER BY f.id_feedback DESC;
            """).fetchall()
            return [dict(r) for r in righe]

    def crea_assistenza(self, dati: dict) -> dict:
        nome_cognome = str(dati.get("nome_cognome", "")).strip()
        email = str(dati.get("email", "")).strip().lower()
        oggetto = str(dati.get("oggetto", "")).strip()
        messaggio = str(dati.get("messaggio", "")).strip()

        if not nome_cognome or not email or not oggetto or not messaggio:
            raise ValueError("Compila tutti i campi per inviare la richiesta di assistenza.")

        with self.db.get_connection() as conn:
            id_utente = self._ottieni_o_crea_utente(conn, nome_cognome, email)
            data_ora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cur = conn.execute(
                """
                INSERT INTO Assistenza (id_utente, oggetto, messaggio, data_richiesta)
                VALUES (?, ?, ?, ?);
                """,
                (id_utente, oggetto, messaggio, data_ora),
            )
            conn.commit()
            return {
                "id_assistenza": cur.lastrowid,
                "messaggio": "Richiesta inviata.",
            }

db_manager = DatabaseManager()
service = Museo(db_manager)

class MuseoHandler(SimpleHTTPRequestHandler):

    def _invia_json(self, payload, status: int = 200):
        corpo = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def _leggi_json(self) -> dict:
        lunghezza = int(self.headers.get("Content-Length", 0))
        if lunghezza == 0:
            return {}
        grezzo = self.rfile.read(lunghezza).decode("utf-8")
        return json.loads(grezzo)

    def do_GET(self):
        percorso = urlparse(self.path).path
        if percorso == "/api/eventi":
            self._invia_json(service.lista_eventi())
        elif percorso == "/api/admin/dashboard":
            self._invia_json(service.dashboard())
        elif percorso == "/api/recensioni":
            self._invia_json(service.lista_recensioni_pubbliche())  
        else:
            if percorso == "/":
                self.path = "/index.html"
            super().do_GET()   

    def do_POST(self):
        percorso = urlparse(self.path).path
        try:
            dati = self._leggi_json()
            if percorso == "/api/prenotazioni":
                risultato = service.crea_prenotazione(dati)
                self._invia_json(risultato, status=201)
            elif percorso == "/api/feedback":
                risultato = service.crea_feedback(dati)
                self._invia_json(risultato, status=201)
            elif percorso == "/api/assistenza":
                        risultato = service.crea_assistenza(dati)
                        self._invia_json(risultato, status=201)    
            else:
                self._invia_json({"errore": "Endpoint non trovato"}, status=404)
        except ValueError as err:
            self._invia_json({"errore": str(err)}, status=400)
        except Exception as err:
            self._invia_json({"errore": f"Errore interno: {err}"}, status=500)

if __name__ == "__main__":
    server = HTTPServer((HOST, PORT), MuseoHandler)
    print(f"Server attivo su http://{HOST}:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
       print("\nServer fermato.")
    server.server_close()