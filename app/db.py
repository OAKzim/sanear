import os
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.errors import PyMongoError

ROOT = Path(__file__).resolve().parents[1]


class BancoIndisponivel(Exception):
    pass


def abrir_mongo():
    load_dotenv(ROOT / ".env")
    uri = os.getenv("MONGODB_URI", "").strip()
    if not uri:
        raise BancoIndisponivel("Configure MONGODB_URI no arquivo .env.")
    client = None
    try:
        client = MongoClient(uri, serverSelectionTimeoutMS=4000, connectTimeoutMS=4000,
                             timeoutMS=10000)
        return client, client[os.getenv("MONGODB_DATABASE") or "sanear"]
    except (PyMongoError, ValueError, TypeError, OSError):
        if client is not None:
            client.close()
        raise BancoIndisponivel("Configuração do Atlas inválida ou conexão indisponível.") from None
