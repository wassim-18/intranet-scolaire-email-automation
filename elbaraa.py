"""Elbaraa — local, single-user directory and individual mail."""
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from email.message import EmailMessage
from email.parser import BytesParser
from email.policy import default as email_policy
from email.utils import make_msgid
from getpass import getpass
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
import csv, hmac, io, re, secrets, smtplib, sqlite3, ssl, threading, time, webbrowser

ROOT = Path(__file__).resolve().parent
MAX_POST = 512 * 1024
FIELDS = ("type", "nom", "classe", "parent", "courriel")
MAIL_RE = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+\Z")

def esc(value):
    return escape(str(value), quote=True)

def address(value):
    value = value.strip()
    if len(value) > 254 or not MAIL_RE.fullmatch(value):
        raise ValueError("Adresse de courriel invalide. Entre une seule adresse.")
    return value

def clean(value, n, label, required=True, multiline=False):
    value = (value or "").strip()
    if (required and not value) or len(value) > n:
        raise ValueError(f"{label} : remplis le champ, au maximum {n} caractères." if required else f"{label} : au maximum {n} caractères.")
    if any((ord(c) < 32 and not (multiline and c in "\t\n\r")) or ord(c) == 127 for c in value):
        raise ValueError(f"{label} : contient un caractère non permis.")
    return value

def validated(row):
    kind = clean(row.get("type"), 20, "Type").lower()
    if kind not in ("enseignante", "eleve"):
        raise ValueError("Type attendu : enseignante ou eleve (sans accent).")
    nom = clean(row.get("nom"), 100, "Nom")
    classe = clean(row.get("classe"), 60, "Classe", required=False)
    parent = clean(row.get("parent"), 100, "Nom du parent", required=kind == "eleve")
    if kind == "enseignante":
        parent = ""
    return (kind, nom, classe, parent, address(row.get("courriel") or ""))

def load_csv(raw):
    raw = raw.lstrip("\ufeff")
    first = raw.splitlines()[0] if raw else ""
    separator = ";" if ";" in first else ","
    reader = csv.DictReader(io.StringIO(raw, newline=""), delimiter=separator)
    if reader.fieldnames != list(FIELDS):
        raise ValueError("Utilise le modèle CSV UTF-8 séparé par des points-virgules ou des virgules.")
    results = []
    for i, row in enumerate(reader, 2):
        if i > 2001:
            raise ValueError("Maximum de 2 000 lignes par import.")
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f"Ligne {i} : il faut exactement cinq colonnes.")
        if not any(value.strip() for value in row.values()):
            continue
        try:
            results.append(validated(row))
        except ValueError as exc:
            raise ValueError(f"Ligne {i} : {exc}") from None
    if not results:
        raise ValueError("Le fichier ne contient aucune fiche.")
    return results

@dataclass(frozen=True)
class MailConfig:
    host: str
    port: int
    tls: str
    sender: str
    username: str
    password: str

def smtp_send(cfg, to, subject, body):
    msg = EmailMessage()
    msg["From"] = cfg.sender
    msg["To"] = to
    msg["Subject"] = subject
    msg["Message-ID"] = make_msgid(domain=cfg.sender.split("@", 1)[1])
    msg.set_content(body)
    ctx = ssl.create_default_context()
    if cfg.tls == "ssl":
        conn = smtplib.SMTP_SSL(cfg.host, cfg.port, timeout=15, context=ctx)
    else:
        conn = smtplib.SMTP(cfg.host, cfg.port, timeout=15)
    try:
        if cfg.tls != "ssl":
            conn.ehlo()
            conn.starttls(context=ctx)
            conn.ehlo()
        conn.login(cfg.username, cfg.password)
        conn.send_message(msg, from_addr=cfg.sender, to_addrs=[to])
    finally:
        # Once DATA is accepted, a failure closing the connection must not
        # turn that accepted send into a retry suggestion.
        try:
            conn.close()
        except OSError:
            pass

STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f1f5f3;color:#152c25;font:16px/1.5 system-ui,sans-serif}main{max-width:1080px;margin:auto;padding:24px}header{padding:24px 28px;background:#103b31;color:#fff;border-radius:16px}header h1{margin:3px 0;font-size:clamp(1.55rem,4vw,2.5rem)}header p{margin:5px 0}.pill{display:inline-block;background:#d7f6e7;color:#103b31;border-radius:50px;padding:3px 12px;font-weight:700}nav{display:flex;gap:8px;flex-wrap:wrap;margin:17px 0}a{color:#175244}nav a,.btn,button{display:inline-block;padding:8px 13px;border:1px solid #285e51;border-radius:8px;background:#fff;color:#173d34;text-decoration:none;font:inherit;font-weight:650;cursor:pointer}button,.primary{background:#185a49;color:white}section{background:white;border:1px solid #d1dfd7;border-radius:14px;padding:20px;margin:12px 0}h2,h3{margin:0 0 12px}label{display:block;margin:8px 0;font-weight:650}input:not([type=checkbox]),select,textarea{width:100%;padding:9px;border:1px solid #78948a;border-radius:7px;font:inherit;background:white;color:#142b24}textarea{min-height:140px}.actions{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}.grid{display:grid;grid-template-columns:1fr 1fr;gap:12px}.notice{background:#fff4d5;border-radius:8px;padding:12px}.muted{color:#48665b}.list{list-style:none;padding:0}.list li{padding:12px 0;border-bottom:1px solid #d9e4de;overflow-wrap:anywhere}.body{white-space:pre-wrap;overflow-wrap:anywhere}.danger{background:#8b281f}.small{font-size:.92rem}*:focus-visible{outline:3px solid #2783b0;outline-offset:2px}@media(max-width:640px){main{padding:12px}.grid{grid-template-columns:1fr}section{padding:15px}}
"""

class App(HTTPServer):
    def __init__(self, port=8765, data=ROOT / "donnees", config=None, mailer=smtp_send):
        super().__init__(("127.0.0.1", port), Handler)
        self.data = Path(data)
        self.data.mkdir(parents=True, exist_ok=True)
        self.config, self.mailer = config, mailer
        self.token = secrets.token_urlsafe(32)
        self.previews = {}
        with closing(self.db()) as db, db:
            db.executescript("""
CREATE TABLE IF NOT EXISTS contacts(
 id INTEGER PRIMARY KEY AUTOINCREMENT, type TEXT NOT NULL CHECK(type IN ('eleve','enseignante')),
 nom TEXT NOT NULL, classe TEXT NOT NULL, parent TEXT NOT NULL, courriel TEXT NOT NULL,
 UNIQUE(type,nom,classe,parent,courriel));
CREATE TABLE IF NOT EXISTS journal(
 id INTEGER PRIMARY KEY AUTOINCREMENT, moment TEXT NOT NULL, resultat TEXT NOT NULL);
""")
    def db(self):
        con = sqlite3.connect(self.data / "elbaraa.sqlite3")
        con.row_factory = sqlite3.Row
        return con

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass  # No directory identifiers or request details in console logs.

    def guard(self):
        p = self.server.server_port
        if self.headers.get("Host", "") not in (f"127.0.0.1:{p}", f"localhost:{p}"):
            self.send_error(403)
            return False
        return True

    def hidden(self, name, value):
        return f'<input type="hidden" name="{esc(name)}" value="{esc(value)}">'

    def form(self, path):
        return f'<form method="post" action="{path}">' + self.hidden("csrf", self.server.token)

    def page(self, title, content, code=200):
        cfg = self.server.config
        mode = "Envoi réel activé" if cfg else "Simulation · aucun courriel envoyé"
        head = '<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
        doc = (head + f'<title>{esc(title)} · Elbaraa</title><style>{STYLE}</style><main><header>'
               f'<span class="pill">{mode}</span><h1>Jardin d’enfants Elbaraa</h1><p>Annuaire et messages individuels</p></header>'
               '<nav aria-label="Navigation"><a href="/">Annuaire</a><a href="/fiche">Ajouter une fiche</a>'
               '<a href="/import">Importer un CSV</a><a href="/journal">Journal</a></nav>' + content + '</main></html>').encode()
        self.send_response(code)
        for key, val in {
            "Content-Type":"text/html; charset=utf-8","Content-Length":str(len(doc)), "Cache-Control":"no-store",
            "Referrer-Policy":"no-referrer","X-Content-Type-Options":"nosniff",
            "Content-Security-Policy":"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
        }.items():
            self.send_header(key, val)
        self.end_headers()
        self.wfile.write(doc)

    def error(self, detail, code=400):
        self.page("Vérification", f'<section><h2>Vérification nécessaire</h2><p class="notice">{esc(detail)}</p>'
                  '<p>Utilise le bouton Retour du navigateur pour corriger le formulaire.</p></section>', code)

    def redirect(self, path):
        self.send_response(303)
        self.send_header("Location", path)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def one(self, db, value):
        if not value or not value.isascii() or not value.isdigit() or len(value) > 12:
            raise ValueError("Fiche inconnue.")
        row = db.execute("SELECT * FROM contacts WHERE id=?", (int(value),)).fetchone()
        if row is None:
            raise ValueError("Fiche inconnue ou supprimée.")
        return row

    def annuaire(self, db, arg):
        q = arg.get("q", "").strip()[:100]
        rows = db.execute("SELECT * FROM contacts ORDER BY classe, nom COLLATE NOCASE").fetchall()
        if q:
            rows = [r for r in rows if q.casefold() in " ".join(r[k] for k in ("nom","classe","parent")).casefold()]
        groups = []
        for kind, label in (("enseignante","Enseignantes"),("eleve","Élèves et parents")):
            items = []
            for r in rows:
                if r["type"] != kind:
                    continue
                i = r["id"]
                parent = f' · Parent : {esc(r["parent"])}' if kind == "eleve" else ""
                items.append(f'<li><strong>{esc(r["nom"])}</strong><br><span class="small">{esc(r["classe"] or "Sans classe")}{parent}</span>'
                             f'<div class="actions"><a class="btn primary" href="/message?id={i}">Écrire</a>'
                             f'<a class="btn" href="/fiche?id={i}">Modifier</a></div></li>')
            groups.append(f'<section><h2>{label} ({len(items)})</h2><ul class="list">' +
                          ("".join(items) or '<li class="muted">Aucune fiche.</li>') + '</ul></section>')
        notice = "<p class='notice'>Annuaire mis à jour.</p>" if "ok" in arg else ""
        self.page("Annuaire", notice + '<section><form method="get" action="/"><label for="q">Nom ou classe</label>'
                  f'<input id="q" name="q" value="{esc(q)}"><div class="actions"><button>Rechercher</button></div></form></section>'
                  '<div class="grid">' + "".join(groups) + '</div>')

    def fiche(self, db, arg):
        r = self.one(db, arg["id"]) if "id" in arg else dict.fromkeys(FIELDS, "")
        i = r["id"] if "id" in arg else ""
        fields = [('nom','Nom complet',100),('classe','Classe ou groupe',60),('parent','Nom du parent (obligatoire pour un élève)',100),('courriel','Courriel du parent ou de l’enseignante',254)]
        inputs = "".join(f'<label>{label}<input name="{key}" type="{"email" if key=="courriel" else "text"}" maxlength="{limit}" value="{esc(r[key])}" {"required" if key in ("nom","courriel") else ""}></label>' for key,label,limit in fields)
        self.page("Fiche", '<section><h2>' + ("Modifier la fiche" if i else "Ajouter une fiche") + '</h2>' + self.form("/fiche") +
                  self.hidden("id",i) + '<label>Type de fiche<select name="type">' +
                  f'<option value="enseignante" {"selected" if r["type"]=="enseignante" else ""}>Enseignante</option>'
                  f'<option value="eleve" {"selected" if r["type"]=="eleve" else ""}>Élève et parent</option></select></label>' +
                  inputs + '<div class="actions"><button>Enregistrer</button></div></form></section>' +
                  (f'<section><a class="btn" href="/supprimer?id={i}">Supprimer cette fiche</a></section>' if i else ''))

    def recipient(self, r):
        return r["parent"] if r["type"] == "eleve" else r["nom"]

    def message(self, r, subject="", body=""):
        self.page("Rédiger", '<section><h2>Rédiger un message</h2>' +
                  f'<p><strong>À :</strong> {esc(self.recipient(r))} &lt;{esc(r["courriel"])}&gt;</p>' +
                  (f'<p class="muted">Fiche élève : {esc(r["nom"])}</p>' if r["type"] == "eleve" else "") +
                  self.form("/apercu") + self.hidden("id",r["id"]) +
                  f'<label>Objet<input name="sujet" maxlength="160" value="{esc(subject)}" required></label>'
                  f'<label>Message<textarea name="texte" maxlength="5000" required>{esc(body)}</textarea></label>'
                  '<div class="actions"><button>Vérifier l’aperçu</button></div></form></section>')

    def import_page(self):
        self.page("Importer", '<section><h2>Importer l’annuaire</h2><p>Remplis le modèle CSV fourni '
                  'avec le projet puis enregistre-le en CSV UTF-8. Le traitement se fait sur ce PC.</p>'
                  '<form method="post" action="/import" enctype="multipart/form-data">' +
                  self.hidden("csrf",self.server.token) +
                  '<label>Fichier CSV<input type="file" name="csv" accept=".csv,text/csv" required></label>'
                  '<p class="muted">Les lignes strictement identiques ne sont pas ajoutées deux fois.</p>'
                  '<button>Vérifier et importer</button></form></section>')

    def do_GET(self):
        if not self.guard():
            return
        u = urlsplit(self.path)
        try:
            arg = {k:v[0] for k,v in parse_qs(u.query, max_num_fields=12).items()}
            with closing(self.server.db()) as db:
                if u.path == "/":
                    self.annuaire(db, arg)
                elif u.path == "/fiche":
                    self.fiche(db, arg)
                elif u.path == "/message":
                    self.message(self.one(db, arg.get("id")))
                elif u.path == "/import":
                    self.import_page()
                elif u.path == "/supprimer":
                    r = self.one(db, arg.get("id"))
                    self.page("Supprimer", '<section><h2>Supprimer cette fiche ?</h2><p>' + esc(r["nom"]) + '</p>' +
                              self.form("/supprimer") + self.hidden("id",r["id"]) +
                              '<button class="danger">Confirmer la suppression</button></form></section>')
                elif u.path == "/journal":
                    rows = db.execute("SELECT moment,resultat FROM journal ORDER BY id DESC LIMIT 100").fetchall()
                    lines = "".join(f'<li>{esc(r["moment"])} · {esc(r["resultat"])}</li>' for r in rows)
                    self.page("Journal", '<section><h2>Dernières opérations de messagerie</h2>'
                              '<p class="muted">Seuls la date et le résultat sont conservés.</p><ul>' +
                              (lines or '<li>Aucune opération.</li>') + '</ul></section>')
                else:
                    self.error("Page introuvable.",404)
        except ValueError as exc:
            self.error(str(exc))

    def do_POST(self):
        if not self.guard():
            return
        try:
            media = self.headers.get_content_type()
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n <= MAX_POST:
                raise ValueError("Formulaire vide ou trop volumineux (maximum 512 Ko).")
            raw = self.rfile.read(n)
            if media == "application/x-www-form-urlencoded":
                a = {k:v[0] for k,v in parse_qs(raw.decode(), keep_blank_values=True,max_num_fields=12).items()}
            elif media == "multipart/form-data" and urlsplit(self.path).path == "/import":
                ct = self.headers["Content-Type"]
                if "\r" in ct or "\n" in ct:
                    raise ValueError("Format de formulaire invalide.")
                parts = BytesParser(policy=email_policy).parsebytes(
                    ("Content-Type: " + ct + "\r\nMIME-Version: 1.0\r\n\r\n").encode("ascii") + raw)
                a = {}
                for part in parts.iter_parts():
                    name = part.get_param("name", header="content-disposition")
                    if name not in ("csrf","csv") or name in a or part.is_multipart():
                        raise ValueError("Champs d’import invalides.")
                    try:
                        a[name] = part.get_payload(decode=True).decode("utf-8-sig")
                    except UnicodeDecodeError:
                        raise ValueError("Enregistre le fichier comme CSV UTF-8 avant de l’importer.") from None
            else:
                raise ValueError("Format de formulaire invalide.")
            if not hmac.compare_digest(a.get("csrf","").encode(),self.server.token.encode()):
                self.error("Formulaire expiré. Rouvre la page depuis l’annuaire.",403)
                return
            with closing(self.server.db()) as db, db:
                self.action(db, urlsplit(self.path).path, a)
        except sqlite3.IntegrityError:
            self.error("Cette fiche existe déjà.")
        except ValueError as exc:
            self.error(str(exc))

    def action(self, db, path, a):
        if path == "/fiche":
            values = validated(a)
            if a.get("id"):
                r = self.one(db,a["id"])
                db.execute("UPDATE contacts SET type=?,nom=?,classe=?,parent=?,courriel=? WHERE id=?",(*values,r["id"]))
            else:
                db.execute("INSERT INTO contacts(type,nom,classe,parent,courriel) VALUES(?,?,?,?,?)",values)
            db.commit()
            self.redirect("/?ok=1")
        elif path == "/supprimer":
            r = self.one(db,a.get("id"))
            db.execute("DELETE FROM contacts WHERE id=?",(r["id"],))
            db.commit()
            self.redirect("/?ok=1")
        elif path == "/import":
            values = load_csv(a.get("csv",""))
            changes = db.total_changes
            db.executemany("INSERT OR IGNORE INTO contacts(type,nom,classe,parent,courriel) VALUES(?,?,?,?,?)",values)
            n = db.total_changes - changes
            db.commit()
            self.page("Import", f'<section><h2>Import terminé</h2><p>{n} fiche(s) ajoutée(s), {len(values)-n} doublon(s) ignoré(s).</p>'
                      '<a class="btn" href="/">Retour à l’annuaire</a></section>')
        elif path == "/apercu":
            r = self.one(db,a.get("id"))
            subject = clean(a.get("sujet"),160,"Objet")
            body = clean(a.get("texte"),5000,"Message",multiline=True)
            p = self.server.previews
            now = time.monotonic()
            for k in list(p):
                if p[k][0] <= now: del p[k]
            if len(p) >= 20: del p[next(iter(p))]
            key = secrets.token_urlsafe(24)
            p[key] = (now+600,str(r["id"]),self.recipient(r),r["courriel"],subject,body)
            cfg = self.server.config
            if cfg:
                warning = f'Ce message sera envoyé depuis {esc(cfg.sender)} à cette adresse réelle.'
                button = "Envoyer le courriel réel"
            else:
                warning = "Simulation : aucun message ne quittera cet ordinateur."
                button = "Confirmer la simulation"
            self.page("Aperçu", '<section><h2>Aperçu à vérifier</h2>' +
                      f'<p><strong>À :</strong> {esc(self.recipient(r))} &lt;{esc(r["courriel"])}&gt;</p>'
                      f'<p><strong>Objet :</strong> {esc(subject)}</p><p class="body">{esc(body)}</p>'
                      f'<p class="notice">{warning}</p>' + self.form("/envoyer") + self.hidden("apercu",key) +
                      '<label><input type="checkbox" name="confirme" value="oui" required> J’ai vérifié le destinataire et le message.</label>' +
                      f'<div class="actions"><button>{button}</button></div></form>' +
                      self.form("/modifier-message") + self.hidden("apercu",key) +
                      '<div class="actions"><button>Modifier le message</button></div></form></section>')
        elif path in ("/envoyer","/modifier-message"):
            if path == "/envoyer" and a.get("confirme") != "oui":
                raise ValueError("Coche la case de confirmation avant de continuer.")
            rec = self.server.previews.pop(a.get("apercu",""),None)
            if not rec or rec[0] <= time.monotonic():
                raise ValueError("Aperçu expiré ou déjà confirmé. Recommence depuis l’annuaire.")
            _, ident, name, to, subject, body = rec
            r = self.one(db,ident)
            if path == "/modifier-message":
                self.message(r,subject,body)
                return
            if r["courriel"] != to or self.recipient(r) != name:
                raise ValueError("Le destinataire a changé. Prépare un nouvel aperçu.")
            self.send_mail(db,to,subject,body)
        else:
            self.error("Page introuvable.",404)

    def send_mail(self, db, to, subject, body):
        cfg = self.server.config
        if not cfg:
            result = "Simulation confirmée : aucun envoi."
        elif to.rsplit("@",1)[1].lower().endswith((".invalid",".test",".example",".localhost")):
            result = "Non envoyé : l’adresse est fictive ou réservée aux tests."
        else:
            try:
                self.server.mailer(cfg,to,subject,body)
                result = "Message accepté par le serveur SMTP. Vérifie sa réception dans la boîte destinataire."
            except smtplib.SMTPAuthenticationError:
                result = "Non envoyé : authentification SMTP refusée. Vérifie les paramètres et le mot de passe d’application."
            except (smtplib.SMTPRecipientsRefused,smtplib.SMTPSenderRefused,smtplib.SMTPDataError):
                result = "Non envoyé : le serveur SMTP a refusé le message ou l’une des adresses."
            except (OSError,smtplib.SMTPException):
                result = "Envoi non confirmé : connexion SMTP interrompue. Vérifie la réception avant de réessayer."
        db.execute("INSERT INTO journal(moment,resultat) VALUES(?,?)",
                   (datetime.now().astimezone().isoformat(sep=" ",timespec="seconds"), result))
        db.commit()
        self.page("Résultat", f'<section><h2>Résultat</h2><p class="notice">{esc(result)}</p><a class="btn" href="/">Retour à l’annuaire</a></section>')

def prompt_config():
    print("Utilise une boîte d’envoi dédiée et ton propre courriel pour le premier essai.")
    sender = address(input("Adresse d’envoi : "))
    host = input("Serveur SMTP [smtp.gmail.com] : ").strip() or "smtp.gmail.com"
    if not re.fullmatch(r"[A-Za-z0-9.-]{1,253}",host):
        raise ValueError("Serveur SMTP invalide.")
    tls = input("Sécurité [ssl] ou starttls : ").strip().lower() or "ssl"
    if tls not in ("ssl","starttls"):
        raise ValueError("Choisis ssl ou starttls.")
    default = 465 if tls == "ssl" else 587
    port = int(input(f"Port SMTP [{default}] : ").strip() or default)
    if not 1 <= port <= 65535:
        raise ValueError("Port SMTP invalide.")
    user = input(f"Identifiant SMTP [{sender}] : ").strip() or sender
    pw = getpass("Mot de passe SMTP / d’application (saisie masquée) : ")
    if host.lower() == "smtp.gmail.com": pw = pw.replace(" ","")
    if not pw:
        raise ValueError("Mot de passe vide.")
    return MailConfig(host,port,tls,sender,user,pw)

def main():
    import argparse
    p = argparse.ArgumentParser(description="Intranet local Elbaraa")
    p.add_argument("--port",type=int,default=8765)
    p.add_argument("--mode",choices=["choix","simulation","reel"],default="choix")
    p.add_argument("--sans-navigateur",action="store_true")
    args = p.parse_args()
    mode = args.mode
    if mode == "choix":
        print("ELBARAA — 1 : simulation (recommandé) | 2 : envoi réel")
        choice = input("Mode [1] : ").strip()
        if choice not in ("","1","2"): raise ValueError("Choisis 1 ou 2.")
        mode = "reel" if choice == "2" else "simulation"
    cfg = prompt_config() if mode == "reel" else None
    with App(args.port,config=cfg) as app:
        url = f"http://127.0.0.1:{app.server_port}/"
        print(f"Ouvre {url} si le navigateur ne s’ouvre pas. Ctrl+C pour quitter.",flush=True)
        if not args.sans_navigateur:
            t = threading.Timer(0.3,lambda: webbrowser.open(url)); t.daemon=True; t.start()
        try: app.serve_forever()
        except KeyboardInterrupt: print("\nElbaraa est arrêté.")

if __name__ == "__main__":
    try:
        main()
    except (ValueError,OSError,EOFError) as exc:
        raise SystemExit(f"Démarrage impossible : {exc}") from None
