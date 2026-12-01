import os

LIEU = os.getenv("PV_LIEU", "Salé")
SIGNATAIRES = (
    (os.getenv("PV_RESP_NOM", "Adil KAMEL"), os.getenv("PV_RESP_TITRE", "Responsable de la Scolarité")),
    (os.getenv("PV_DIR_NOM", "Lina BENNANI"), os.getenv("PV_DIR_TITRE", "Directrice de la Scolarité")),
)
