import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "provenance.db"

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
LLM_MODEL = "llama-3.3-70b-versatile"

# Attribution thresholds (higher confidence = more likely AI)
THRESHOLD_LIKELY_AI = 0.72
THRESHOLD_LIKELY_HUMAN = 0.38

# Ensemble weights (with metadata present)
WEIGHT_LLM = 0.45
WEIGHT_STYLO = 0.25
WEIGHT_BURST = 0.20
WEIGHT_META = 0.10

# False-positive bias
LLM_HIGH_THRESHOLD = 0.6
STRUCTURAL_LOW_THRESHOLD = 0.4
BIAS_CAP = 0.65

# Rate limits
RATE_LIMIT_SUBMIT = "10 per minute;100 per day"
