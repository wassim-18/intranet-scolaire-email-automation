import http.client
import re
import smtplib
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlencode

from elbaraa import App, MailConfig, smtp_send, load_csv

class BrowserFlow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.sent = []
        self.app = App(0, self.tmp.name, mailer=lambda *args:self.sent.append(args))
        self.thread = threading.Thread(target=self.app.serve_forever,daemon=True)
        self.thread.start()
    def tearDown(self):
        self.app.shutdown()
        self.app.server_close()
        self.thread.join()
        self.tmp.cleanup()
    def req(self, path, data=None, host=None, raw=None, ct=None):
        c = http.client.HTTPConnection("127.0.0.1",self.app.server_port,timeout=4)
        hdr = {}
        if host: hdr["Host"] = host
        if data is not None or raw is not None:
            hdr["Content-Type"] = ct or "application/x-www-form-urlencoded"
        if raw is None and data is not None: raw=urlencode(data)
        c.request("GET" if raw is None else "POST",path,raw,headers=hdr)
        r=c.getresponse()
        out=(r.status,r.read().decode(),r.getheader("Location"))
        c.close()
        return out
    def post(self,path,**data):
        return self.req(path,{"csrf":self.app.token,**data})
    def import_file(self,content):
        b="elbaraa-test"
        data=(f'--{b}\r\nContent-Disposition: form-data; name="csrf"\r\n\r\n{self.app.token}\r\n'
              f'--{b}\r\nContent-Disposition: form-data; name="csv"; filename="test.csv"\r\n'
              f'Content-Type: text/csv\r\n\r\n{content}\r\n--{b}--\r\n').encode("utf-8")
        return self.req("/import",raw=data,ct=f"multipart/form-data; boundary={b}")
    def fixture(self,email="parent@example.invalid"):
        out=self.post("/fiche",type="eleve",nom="Lina",classe="Étoiles",parent="Karim",courriel=email)
        self.assertEqual(out[0],303)
    def preview(self,body="Bonjour !"):
        s,p,_=self.post("/apercu",id="1",sujet="Test Elbaraa",texte=body)
        self.assertEqual(s,200)
        self.assertIn("Karim",p)
        return re.search(r'name="apercu" value="([^"]+)"',p)[1]
    def real_mode(self):
        self.app.config=MailConfig("localhost",465,"ssl","elbaraa@example.com","elbaraa@example.com","dummy")
    def test_dir_crud(self):
        self.fixture()
        out=self.post("/fiche",type="enseignante",nom="Nadia",classe="Papillons",parent="",courriel="nadia@example.invalid")
        self.assertEqual(out[0],303)
        self.assertIn("Nadia",self.req("/?q=Papillons")[1])
        self.assertNotIn("Lina",self.req("/?q=Papillons")[1])
        self.assertIn("Karim",self.req("/fiche?id=1")[1])
        self.assertEqual(self.post("/fiche",id="1",type="eleve",nom="Lina",classe="Papillons",parent="Karim",courriel="parent@example.invalid")[0],303)
        self.assertIn("Lina",self.req("/?q=Papillons")[1])
        self.assertEqual(self.post("/supprimer",id="1")[0],303)
        self.assertNotIn("Lina",self.req("/")[1])
    def test_csv_and_rollback(self):
        good=(Path(__file__).parent/"exemple-fictif.csv").read_text()
        self.assertIn("3 fiche(s) ajoutée(s)",self.import_file(good)[1])
        self.assertIn("0 fiche(s) ajoutée(s)",self.import_file(good)[1])
        bad="type;nom;classe;parent;courriel\nenseignante;Marie;A;;marie@example.invalid\neleve;Bob;A;Paul;invalide\n"
        self.assertEqual(self.import_file(bad)[0],400)
        self.assertNotIn("Marie",self.req("/")[1])
        self.assertEqual(load_csv("type,nom,classe,parent,courriel\nenseignante,Nadia,A,,x@example.invalid")[0][1],"Nadia")
    def test_preview_confirmation_and_simulation(self):
        self.fixture()
        token=self.preview()
        self.assertEqual(self.post("/envoyer",apercu=token)[0],400)
        self.assertIn("Simulation confirmée",self.post("/envoyer",apercu=token,confirme="oui")[1])
        self.assertEqual(self.post("/envoyer",apercu=token,confirme="oui")[0],400)
        self.assertFalse(self.sent)
        self.assertIn("Simulation confirmée",self.req("/journal")[1])
        self.assertNotIn("Test Elbaraa",self.req("/journal")[1])
    def test_real_mock_confirmed_one_recipient(self):
        self.real_mode()
        self.fixture("parent@example.com")
        token=self.preview()
        self.assertFalse(self.sent)
        self.assertIn("Message accepté",self.post("/envoyer",apercu=token,confirme="oui")[1])
        self.assertEqual(self.sent[0][1:],("parent@example.com","Test Elbaraa","Bonjour !"))
        self.assertEqual(len(self.sent),1)
    def test_real_blocks_demo_contacts(self):
        self.real_mode()
        self.fixture()
        self.assertIn("adresse est fictive",self.post("/envoyer",apercu=self.preview(),confirme="oui")[1])
        self.assertFalse(self.sent)
    def test_recipient_changed(self):
        self.fixture()
        token=self.preview()
        self.post("/fiche",id="1",type="eleve",nom="Lina",classe="A",parent="Karim",courriel="autre@example.com")
        self.assertIn("destinataire a changé",self.post("/envoyer",apercu=token,confirme="oui")[1])
        self.assertFalse(self.sent)
    def test_browser_safety(self):
        self.assertEqual(self.req("/",host="outside.local")[0],403)
        self.assertEqual(self.req("/fiche",{"csrf":"incorrect"})[0],403)
        self.fixture()
        self.assertEqual(self.post("/apercu",id="1",sujet="Hello\nBcc: autre@example.com",texte="x")[0],400)
        body=self.post("/apercu",id="1",sujet="Test",texte="<script>alert(1)</script>")[1]
        self.assertIn("&lt;script&gt;",body)
        self.assertNotIn("<script>",body)
    def test_smtp_errors_no_secrets(self):
        def fail(*_): raise smtplib.SMTPAuthenticationError(535,b"internal_secret")
        self.real_mode()
        self.app.mailer=fail
        self.fixture("parent@example.com")
        out=self.post("/envoyer",apercu=self.preview(),confirme="oui")[1]
        self.assertIn("authentification SMTP refusée",out)
        self.assertNotIn("internal_secret",out)

class SMTPTransport(unittest.TestCase):
    def test_ssl_uses_single_recipient_and_message(self):
        cfg=MailConfig("smtp.example.com",465,"ssl","school@example.com","school@example.com","fixture")
        with patch("elbaraa.smtplib.SMTP_SSL") as client:
            smtp_send(cfg,"parent@example.com","Bonjour","Texte")
            options=client.call_args.kwargs
            self.assertTrue(options["context"].check_hostname)
            conn=client.return_value
            conn.login.assert_called_once_with(cfg.username,cfg.password)
            args=conn.send_message.call_args
            self.assertEqual(args.kwargs["to_addrs"],["parent@example.com"])
            self.assertEqual(args.args[0]["Subject"],"Bonjour")
            conn.close.assert_called_once()
    def test_starttls_before_login(self):
        cfg=MailConfig("smtp.example.com",587,"starttls","school@example.com","school@example.com","fixture")
        with patch("elbaraa.smtplib.SMTP") as client:
            smtp_send(cfg,"parent@example.com","Bonjour","Texte")
            calls=[c[0] for c in client.return_value.mock_calls]
            self.assertEqual(calls,["ehlo","starttls","ehlo","login","send_message","close"])

if __name__=="__main__":
    unittest.main()
