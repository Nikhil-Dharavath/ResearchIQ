
import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

API_KEY = os.getenv("OPENAI_API_KEY")
MODEL = os.getenv("OPENAI_MODEL")

if not API_KEY:
    raise ValueError("OPENAI_API_KEY is missing.")

if not MODEL:
    raise ValueError("OPENAI_MODEL is missing.")

client = OpenAI(api_key=API_KEY)
