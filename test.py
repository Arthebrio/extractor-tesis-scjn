from dotenv import load_dotenv
import os

load_dotenv()

api_key = os.getenv("OPENAI_API_KEY")

print(f"API Key: {api_key[:20]}..." if api_key else "❌ No encontrada")
print(f"Longitud: {len(api_key) if api_key else 0}")