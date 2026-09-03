"""One-off: generate the Thank-You card background via Gemini Nano Banana.
Saves to /app/frontend/public/thank-you-bg.png.
Run: cd /app/backend && python generate_thankyou_bg.py
"""
import asyncio
import base64
import os
import sys
from dotenv import load_dotenv
from emergentintegrations.llm.chat import LlmChat, UserMessage

load_dotenv()

PROMPT = (
    "A PORTRAIT-orientation watercolor illustration for a princess birthday "
    "thank-you card. Cream/blush pastel background. "
    "TOP THIRD ONLY: an ornate gold baroque cartouche frame in the center "
    "with a golden royal crown on top of it. Soft pink watercolor rose "
    "clusters cascading from the top-left and top-right corners with green "
    "leaves and gold filigree. Long pink silk drapes with gold tassels "
    "hanging on the LEFT and RIGHT edges from top only, ending at 40% down. "
    "MIDDLE HALF: completely BLANK / EMPTY cream space with only tiny "
    "sparse gold sparkles and small pink heart confetti — DO NOT DRAW "
    "anything solid in the middle. Reserve this space for text and photos. "
    "BOTTOM ONE-FIFTH ONLY: a small elegant pink princess castle in the "
    "far bottom-LEFT corner with pointed spires and gold trim, and a small "
    "pink princess carriage with gold wheels + a white unicorn with pink "
    "mane in the far bottom-RIGHT corner. Both bottom illustrations must "
    "be COMPACT and stay within the lower 20 percent of the image. "
    "Delicate gold border frame around the whole image. "
    "Soft watercolor style, dreamy, HD, high detail. "
    "IMPORTANT: keep the MIDDLE 55 percent of the image ENTIRELY BLANK."
)

async def main():
    api_key = os.getenv("EMERGENT_LLM_KEY")
    if not api_key:
        print("EMERGENT_LLM_KEY missing"); sys.exit(1)
    chat = LlmChat(api_key=api_key, session_id="thankyou-bg-1", system_message="You are an illustrator.")
    chat.with_model("gemini", "gemini-3.1-flash-image-preview").with_params(modalities=["image", "text"])
    text, images = await chat.send_message_multimodal_response(UserMessage(text=PROMPT))
    print("Text:", (text or "")[:120])
    if not images:
        print("No image returned"); sys.exit(2)
    out = "/app/frontend/public/thank-you-bg.png"
    with open(out, "wb") as f:
        f.write(base64.b64decode(images[0]["data"]))
    print("Saved:", out, "bytes:", os.path.getsize(out))

if __name__ == "__main__":
    asyncio.run(main())
