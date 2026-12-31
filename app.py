import re
import os
import html
import io
import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai import types
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable
from reportlab.lib.units import mm

# =========================================
# AI FRIDGE - SMART RECIPE GENERATOR
# =========================================

load_dotenv()

st.set_page_config(
    page_title="AI Fridge | Smart Recipe Generator",
    page_icon="🥗",
    layout="wide"
)

API_KEY = os.getenv("GEMINI_API_KEY")
MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

# =========================================
# SESSION STATE
# =========================================

defaults = {
    "recipe_result": "",
    "ingredients": "",
    "meal": "Breakfast",
    "diet": "Vegetarian",
    "difficulty": "Easy",
    "language": "English",
    "pending_ingredients": None,
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

# Apply detected/transcribed ingredients BEFORE the text_area widget is created.
# Streamlit does not allow changing a widget's keyed state after instantiation.
if st.session_state.pending_ingredients is not None:
    st.session_state.ingredients = st.session_state.pending_ingredients
    st.session_state.pending_ingredients = None

# Reset callback runs before the widgets are instantiated on the rerun.
def reset_inputs():
    st.session_state.ingredients = ""
    st.session_state.meal = "Breakfast"
    st.session_state.diet = "Vegetarian"
    st.session_state.difficulty = "Easy"
    st.session_state.language = "English"
    st.session_state.recipe_result = ""
    st.session_state.pending_ingredients = None

# =========================================
# CUSTOM CSS
# =========================================

st.markdown("""
<style>
.stApp { background-color: #F7F8EF; }
h1, h2, h3 { color: #285C3B; }
.main-title {
    font-size: 48px; font-weight: bold; color: #285C3B;
    text-align: center;
}
.subtitle {
    font-size: 18px; color: #657963; text-align: center;
    margin-bottom: 30px;
}
div.stButton > button {
    background-color: #36794D; color: white; border-radius: 12px;
    border: none; padding: 12px 25px; font-weight: bold; width: 100%;
}
div.stButton > button:hover { background-color: #285C3B; color: white; }
.recipe-title {
    font-size: 30px; font-weight: bold; color: #285C3B;
    margin-bottom: 12px;
}
.recipe-description { color: #657963; font-size: 17px; line-height: 1.6; }
.recipe-meta {
    display: inline-block; background-color: #E5F1E4; color: #285C3B;
    padding: 10px 16px; border-radius: 12px; margin: 5px 5px 5px 0;
    font-weight: bold; font-size: 14px;
}
.zero-waste {
    background-color: #EAF3E8; padding: 18px; border-radius: 12px;
    border-left: 5px solid #36794D; color: #285C3B; margin-top: 15px;
}
.recipe-section { color: #285C3B; font-size: 21px; font-weight: bold; }
div[data-testid="stVerticalBlockBorderWrapper"] { border-radius: 18px; }

/* Keep the right-side food photo visually balanced with the input form. */
div[data-testid="stImage"] img {
    height: 360px !important;
    width: 100% !important;
    object-fit: cover !important;
    border-radius: 16px;
}

/* Make the recipe-generation status easy to notice. */
div[data-testid="stStatus"] {
    border: 1px solid #B8D5B8;
    border-radius: 14px;
    background: #EAF3E8;
}
</style>
</style>
""", unsafe_allow_html=True)

# =========================================
# HEADER
# =========================================

st.markdown('<div class="main-title">🥗 AI Fridge</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="subtitle">Your Fridge. Your Ingredients. Endless Possibilities.'
    '<br>Cook Smart • Eat Fresh • Waste Less</div>',
    unsafe_allow_html=True
)
st.divider()

# =========================================
# INPUT SECTION
# =========================================

left, right = st.columns([1.2, 1])

with left:
    st.subheader("🧺 What's in Your Fridge?")

    ingredients = st.text_area(
        "Enter your leftover ingredients",
        placeholder="Potato, Tomato, Onion, Rice, Paneer...",
        height=150,
        key="ingredients"
    )
    st.caption("Enter ingredients separated by commas.")

    # AI visual ingredient detection: upload an image or take a camera photo.
    st.markdown("### 📸 Detect Ingredients from a Photo")
    image_source = st.radio(
        "Choose image source",
        ["Upload Photo", "Take Photo"],
        horizontal=True,
        key="image_source"
    )
    if image_source == "Upload Photo":
        ingredient_image = st.file_uploader(
            "Upload a fridge or ingredient photo",
            type=["jpg", "jpeg", "png", "webp"],
            key="ingredient_upload"
        )
    else:
        ingredient_image = st.camera_input(
            "Take a photo of your ingredients",
            key="ingredient_camera"
        )

    if ingredient_image is not None:
        st.image(ingredient_image, caption="Image selected for ingredient detection", use_container_width=True)
        if st.button("🔍 Detect Ingredients with AI", key="detect_ingredients"):
            if not API_KEY:
                st.error("Gemini API key not found. Please check your .env file or Streamlit Secrets.")
            else:
                try:
                    with st.spinner("AI is analyzing the image and identifying visible ingredients..."):
                        vision_client = genai.Client(api_key=API_KEY)
                        image_part = types.Part.from_bytes(
                            data=ingredient_image.getvalue(),
                            mime_type=ingredient_image.type or "image/jpeg"
                        )
                        vision_response = vision_client.models.generate_content(
                            model=MODEL_NAME,
                            contents=[
                                "Identify the food ingredients clearly visible in this image. "
                                "Return only a comma-separated list of ingredient names. "
                                "Do not guess hidden ingredients. If uncertain, say 'Unclear'.",
                                image_part
                            ]
                        )
                        detected_text = (vision_response.text or "").strip()
                        if detected_text and "unclear" not in detected_text.lower():
                            st.session_state.pending_ingredients = detected_text
                            st.success("Ingredients detected! Updating the ingredient box...")
                            st.rerun()
                        else:
                            st.warning("The AI could not confidently identify ingredients. Try a clearer photo.")
                except Exception as e:
                    st.error("Image detection failed. Please try another image.")
                    st.caption(f"Technical details: {e}")

    # Voice ingredient entry: record speech and ask Gemini to transcribe it.
    st.markdown("### 🎙️ Speak Your Ingredients")
    st.caption("Record a short voice note listing the ingredients. Gemini will convert your speech into text.")
    voice_recording = st.audio_input("Record ingredients")
    if voice_recording is not None:
        if st.button("📝 Convert Voice to Ingredient Text", key="transcribe_voice"):
            if not API_KEY:
                st.error("Gemini API key not found. Please check your .env file or Streamlit Secrets.")
            else:
                try:
                    with st.spinner("AI is listening and converting your voice to text..."):
                        voice_client = genai.Client(api_key=API_KEY)
                        audio_part = types.Part.from_bytes(
                            data=voice_recording.getvalue(),
                            mime_type=voice_recording.type or "audio/wav"
                        )
                        voice_response = voice_client.models.generate_content(
                            model=MODEL_NAME,
                            contents=[
                                "Transcribe the spoken food ingredient names accurately. "
                                "Return only the ingredient names as a comma-separated list. "
                                "Do not add explanations or invent ingredients.",
                                audio_part
                            ]
                        )
                        transcript = (voice_response.text or "").strip()
                        if transcript:
                            st.session_state.pending_ingredients = transcript
                            st.success("Voice converted to text! Updating the ingredient box...")
                            st.rerun()
                        else:
                            st.warning("No ingredient text was detected. Please record again.")
                except Exception as e:
                    st.error("Voice transcription failed. Please try again.")
                    st.caption(f"Technical details: {e}")

    meal = st.selectbox(
        "🍽️ Select Your Meal",
        ["Breakfast", "Lunch", "Dinner", "Snacks", "Dessert"],
        key="meal"
    )
    diet = st.selectbox(
        "🌱 Dietary Preference",
        ["Vegetarian", "Vegan", "Gluten-Free", "Non-Vegetarian"],
        key="diet"
    )
    language = st.selectbox(
        "🌐 Recipe Language",
        ["English", "Hindi"],
        key="language"
    )
    difficulty = st.selectbox(
        "👨‍🍳 Cooking Difficulty",
        ["Easy", "Medium", "Advanced"],
        key="difficulty"
    )

    generate = st.button("✨ Generate AI Recipes", use_container_width=True)
    reset = st.button("🔄 Reset", use_container_width=True, on_click=reset_inputs)

with right:
    st.subheader("🌿 Smart Cooking")
    st.image(
        "https://images.unsplash.com/photo-1540420773420-3366772f4999"
        "?auto=format&fit=crop&w=900&q=80",
        use_container_width=True
    )
    st.markdown("""
    ### Turn Leftovers into Delicious Meals!

    🥕 Use ingredients already available

    🍲 Discover creative recipe ideas

    🌱 Reduce household food waste

    💚 Cook smarter every day
    """)

# =========================================
# GEMINI AI RECIPE GENERATOR
# =========================================

if generate:
    if not ingredients.strip():
        st.warning("Please enter some ingredients first!")
    elif not API_KEY:
        st.error("Gemini API key not found. Please check your .env file.")
    else:
        prompt = f"""
You are an intelligent cooking assistant for AI Fridge,
a food waste reduction recipe website.

Generate exactly 3 unique and practical recipes.

USER INGREDIENTS:
{ingredients}

MEAL TYPE:
{meal}

DIETARY PREFERENCE:
{diet}

COOKING DIFFICULTY:
{difficulty}

OUTPUT LANGUAGE:
{language}. Write the complete recipe text, headings, ingredient lists, and cooking steps in this language. Keep the exact recipe heading format "## Recipe 1: Recipe Name" but translate the rest of the section labels into the selected language if Hindi is selected.

RULES:
1. Prioritize the ingredients provided by the user.
2. Use available ingredients wherever practical.
3. Minimize extra ingredients.
4. Mention additional pantry ingredients separately.
5. Respect the dietary preference.
6. For vegan recipes, avoid dairy, eggs, honey and all animal-derived ingredients.
7. For gluten-free recipes, avoid wheat, barley, rye and other gluten-containing ingredients.
8. Mention checking packaged ingredient labels.
9. Keep instructions beginner-friendly.
10. Give realistic preparation and cooking times.
11. Never recommend spoiled food.
12. Do not claim food is safe if its condition is unknown.
13. Do not provide a welcome message or introduction.
14. Do not write anything outside the 3 recipes.
15. Do not invent nutrition values.
16. Use the exact section labels below and do not omit any section.
17. Each recipe heading must be exactly like "## Recipe 1: Recipe Name".

FORMAT:

## Recipe 1: Actual Recipe Name

Short description: Brief recipe description.

Preparation Time: 10 minutes

Cooking Time: 20 minutes

Difficulty Level: Easy

Ingredients Required:
- Ingredient 1
- Ingredient 2

Additional Pantry Ingredients:
- Ingredient 1
- Ingredient 2

Step-by-Step Cooking Instructions:
1. First step
2. Second step
3. Third step

Ingredient Substitutions: Useful substitutions.

Zero-Waste Tip: A useful food waste reduction tip.

Repeat the same structure for Recipe 2 and Recipe 3.

Make recipes practical, delicious and suitable for a home kitchen.
"""

        try:
            # A prominent status panel remains visible while Gemini is working.
            with st.status(
                "🥗 Your recipes are generating — please wait...",
                expanded=True
            ) as generation_status:
                st.write("🧺 Checking your ingredients and meal preferences...")
                st.write("🤖 Asking Gemini AI to create 3 recipe ideas...")

                client = genai.Client(api_key=API_KEY)
                response = client.models.generate_content(
                    model=MODEL_NAME,
                    contents=prompt
                )
                recipe_text = response.text

                if not recipe_text:
                    generation_status.update(
                        label="Recipe generation finished, but no recipes were returned.",
                        state="error",
                        expanded=True
                    )
                    st.error("Gemini returned an empty response. Please try again.")
                else:
                    st.session_state.recipe_result = recipe_text
                    generation_status.update(
                        label="✅ Your AI recipes are ready!",
                        state="complete",
                        expanded=False
                    )

        except Exception as e:
            st.error("Unable to generate recipes right now. Please try again later.")
            st.caption(f"Technical details: {e}")

# =========================================
# RECIPE PARSER
# =========================================

def extract_recipes(text):
    """Split Gemini's response into recipe blocks, accepting common heading styles."""
    heading_pattern = re.compile(
        r"(?im)^\s{0,3}#{1,3}\s*(?:recipe\s*)?(\d+)\s*[\.\):\-]\s*(.+?)\s*$"
    )
    matches = list(heading_pattern.finditer(text))
    recipes = []

    if matches:
        for index, match in enumerate(matches):
            title = match.group(2).strip().strip("*#")
            start = match.end()
            end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
            content = text[start:end].strip()
            if title and len(content) > 20:
                recipes.append({"title": title, "content": content})
        return recipes

    # Fallback: Gemini sometimes omits Markdown # signs
    plain_heading = re.compile(
        r"(?im)^\s*(?:recipe\s*)?(\d+)\s*[\.\):\-]\s*(.+?)\s*$"
    )
    matches = list(plain_heading.finditer(text))
    for index, match in enumerate(matches):
        title = match.group(2).strip().strip("*#")
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        content = text[start:end].strip()
        if title and len(content) > 20:
            recipes.append({"title": title, "content": content})

    return recipes

# =========================================
# RECIPE FIELD / SECTION EXTRACTORS
# =========================================

SECTION_LABELS = [
    "Short description", "Preparation Time", "Cooking Time", "Difficulty Level",
    "Ingredients Required", "Additional Pantry Ingredients",
    "Step-by-Step Cooking Instructions", "Ingredient Substitutions", "Zero-Waste Tip"
]


def clean_recipe_text(text):
    """Normalize Gemini Markdown variants before parsing recipe sections."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"(?m)^\s{0,3}#{1,6}\s*", "", text)
    text = re.sub(r"(?m)^\s*>\s*", "", text)
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"__(.*?)__", r"\1", text)
    return text.strip()


def normalize_text(text):
    text = clean_recipe_text(text)
    text = re.sub(r"(?m)^\s*[-*+]\s+", "", text)
    return text.strip()


def find_label_content(text, label):
    """Extract label content even if Gemini adds bullets/bold or varies line breaks."""
    cleaned = clean_recipe_text(text)
    pattern = re.compile(
        r"(?im)^\s*(?:[-*+]\s*)?(?:\*\*)?\s*"
        + re.escape(label)
        + r"\s*(?:\*\*)?\s*:\s*"
    )
    match = pattern.search(cleaned)
    if not match:
        return ""

    value_start = match.end()
    next_labels = [item for item in SECTION_LABELS if item.lower() != label.lower()]
    stop_pattern = re.compile(
        r"(?im)^\s*(?:[-*+]\s*)?(?:\*\*)?\s*(?:"
        + "|".join(re.escape(item) for item in next_labels)
        + r")\s*(?:\*\*)?\s*:"
    )
    next_match = stop_pattern.search(cleaned, value_start)
    value_end = next_match.start() if next_match else len(cleaned)
    return cleaned[value_start:value_end].strip()


def get_recipe_field(text, label):
    value = find_label_content(text, label)
    if not value:
        return ""
    first_line = value.splitlines()[0].strip()
    first_line = re.sub(r"^[-*+]\s*", "", first_line)
    return normalize_text(first_line)


def get_recipe_section(text, start_label, end_labels):
    value = find_label_content(text, start_label)
    if value:
        return value.strip()

    # Fallback for unusual inline/continuous formatting.
    cleaned = clean_recipe_text(text)
    start = re.search(r"(?i)" + re.escape(start_label) + r"\s*:", cleaned)
    if not start:
        return ""
    remainder = cleaned[start.end():]
    stop_positions = [
        match.start() for label in end_labels
        if (match := re.search(r"(?i)" + re.escape(label) + r"\s*:", remainder))
    ]
    return remainder[:min(stop_positions)].strip() if stop_positions else remainder.strip()


def fallback_extract_section(content, section_label):
    """Extract text after a section label until the next known label."""
    value = find_label_content(content, section_label)
    if value:
        return value.strip()
    return ""

# =========================================
# PDF GENERATOR - ONE PDF PER RECIPE
# =========================================

def markdown_to_plain_text(text):
    """Remove basic Markdown syntax so PDF output reads cleanly."""
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    text = re.sub(r"!\[.*?\]\(.*?\)", "", text)
    text = re.sub(r"\[(.*?)\]\(.*?\)", r"\1", text)
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"\*(.*?)\*", r"\1", text)
    text = re.sub(r"__(.*?)__", r"\1", text)
    text = re.sub(r"(?m)^\s*#{1,6}\s*", "", text)
    return html.unescape(text).strip()


def create_recipe_pdf(recipe):
    """Create a nicely formatted PDF in memory for a single recipe."""
    buffer = io.BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=recipe["title"]
    )

    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="RecipeTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=25,
        textColor=colors.HexColor("#285C3B"),
        alignment=TA_CENTER,
        spaceAfter=12
    ))
    styles.add(ParagraphStyle(
        name="RecipeBody",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=10.5,
        leading=15,
        textColor=colors.HexColor("#333333"),
        spaceAfter=7
    ))
    styles.add(ParagraphStyle(
        name="RecipeHeading",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12.5,
        leading=16,
        textColor=colors.HexColor("#285C3B"),
        spaceBefore=10,
        spaceAfter=5
    ))

    story = [
        Paragraph("AI Fridge", styles["RecipeTitle"]),
        Paragraph(html.escape(recipe["title"]), styles["Heading1"]),
        Paragraph("Cook Smart • Eat Fresh • Waste Less", styles["RecipeBody"]),
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#D8E4D4")),
        Spacer(1, 10)
    ]

    content = markdown_to_plain_text(recipe["content"])

    for line in content.splitlines():
        line = line.strip()
        if not line:
            story.append(Spacer(1, 4))
            continue

        # Turn common recipe section labels into PDF headings
        section_match = re.match(
            r"^(Short description|Preparation Time|Cooking Time|Difficulty Level|"
            r"Ingredients Required|Additional Pantry Ingredients|"
            r"Step-by-Step Cooking Instructions|Ingredient Substitutions|"
            r"Zero-Waste Tip)\s*:\s*(.*)$",
            line,
            flags=re.I
        )

        if section_match:
            label = section_match.group(1)
            remainder = section_match.group(2)
            story.append(Paragraph(html.escape(label), styles["RecipeHeading"]))
            if remainder:
                story.append(Paragraph(html.escape(remainder), styles["RecipeBody"]))
        elif re.match(r"^[-*]\s+", line):
            item = re.sub(r"^[-*]\s+", "", line)
            story.append(Paragraph("• " + html.escape(item), styles["RecipeBody"]))
        elif re.match(r"^\d+[\.\)]\s+", line):
            item = re.sub(r"^\d+[\.\)]\s+", "", line)
            story.append(Paragraph(html.escape(line), styles["RecipeBody"]))
        else:
            story.append(Paragraph(html.escape(line), styles["RecipeBody"]))

    story.extend([
        Spacer(1, 12),
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#D8E4D4")),
        Spacer(1, 8),
        Paragraph("🌱 AI Fridge | Smart Cooking for a Better Planet", styles["RecipeBody"])
    ])

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()

# =========================================
# PREMIUM RECIPE CARD
# =========================================

def display_recipe_card(recipe, recipe_number):
    title = html.escape(recipe["title"])
    content = recipe["content"]

    description = get_recipe_field(content, "Short description")
    prep_time = get_recipe_field(content, "Preparation Time")
    cooking_time = get_recipe_field(content, "Cooking Time")
    difficulty = get_recipe_field(content, "Difficulty Level")

    ingredients = get_recipe_section(
        content, "Ingredients Required",
        ["Additional Pantry Ingredients", "Step-by-Step Cooking Instructions",
         "Ingredient Substitutions", "Zero-Waste Tip"]
    )
    pantry = get_recipe_section(
        content, "Additional Pantry Ingredients",
        ["Step-by-Step Cooking Instructions", "Ingredient Substitutions", "Zero-Waste Tip"]
    )
    instructions = get_recipe_section(
        content, "Step-by-Step Cooking Instructions",
        ["Ingredient Substitutions", "Zero-Waste Tip"]
    )
    substitutions = get_recipe_field(content, "Ingredient Substitutions")
    zero_waste = get_recipe_field(content, "Zero-Waste Tip")

    # Fallback parser for responses with slightly inconsistent Markdown formatting.
    if not ingredients:
        ingredients = fallback_extract_section(content, "Ingredients Required")
    if not pantry:
        pantry = fallback_extract_section(content, "Additional Pantry Ingredients")
    if not instructions:
        instructions = fallback_extract_section(content, "Step-by-Step Cooking Instructions")

    with st.container(border=True):
        st.markdown(
            f'<div class="recipe-title">🥗 {title}</div>',
            unsafe_allow_html=True
        )

        if description:
            st.markdown(
                f'<div class="recipe-description">{html.escape(description)}</div>',
                unsafe_allow_html=True
            )

        st.markdown("")

        badges = []
        if prep_time:
            badges.append(f"⏱️ Prep: {html.escape(prep_time)}")
        if cooking_time:
            badges.append(f"🍳 Cook: {html.escape(cooking_time)}")
        if difficulty:
            badges.append(f"⭐ {html.escape(difficulty)}")

        if badges:
            badge_html = "".join(
                f'<span class="recipe-meta">{badge}</span>' for badge in badges
            )
            st.markdown(f"<div>{badge_html}</div>", unsafe_allow_html=True)

        st.markdown("---")
        col1, col2 = st.columns(2)

        with col1:
            st.markdown("### 🧺 Ingredients")
            if ingredients:
                st.markdown(ingredients)
            else:
                st.info("Ingredients not detected in the structured sections. See full recipe below.")

        with col2:
            st.markdown("### 🧂 Pantry Essentials")
            if pantry:
                st.markdown(pantry)
            else:
                st.markdown("Basic pantry ingredients may be used.")

        st.markdown("---")
        st.markdown("### 👨‍🍳 How to Prepare")
        if instructions:
            st.markdown(instructions)
        else:
            st.info("Instructions not detected in the structured sections. See full recipe below.")

        if substitutions:
            st.markdown("---")
            st.markdown("### 🔄 Ingredient Substitutions")
            st.markdown(substitutions)

        if zero_waste:
            st.markdown("---")
            st.markdown(
                f'<div class="zero-waste"><h4 style="color:#285C3B;">🌱 Zero-Waste Tip</h4>'
                f'<p>{html.escape(zero_waste)}</p></div>',
                unsafe_allow_html=True
            )

        # Always show the original recipe text too, so parsing differences don't hide details
        with st.expander("📖 View complete recipe text"):
            st.markdown(content)

        st.markdown("")
        st.caption("🌱 AI Fridge | Cook Smart • Waste Less")

        # Separate download button for this individual recipe
        pdf_bytes = create_recipe_pdf(recipe)
        safe_filename = re.sub(
            r"[^A-Za-z0-9_-]+", "_", recipe["title"]
        ).strip("_") or f"recipe_{recipe_number}"

        st.download_button(
            label=f"📄 Download Recipe {recipe_number} as PDF",
            data=pdf_bytes,
            file_name=f"AI_Fridge_{safe_filename}.pdf",
            mime="application/pdf",
            key=f"download_recipe_pdf_{recipe_number}",
            use_container_width=True
        )

# =========================================
# DISPLAY GENERATED RECIPES
# =========================================

if st.session_state.recipe_result:
    st.divider()
    st.markdown("""
    <h1 style="text-align:center;color:#285C3B;">🍲 Your AI Generated Recipes</h1>
    <p style="text-align:center;color:#657963;">
        Delicious ideas made from ingredients in your fridge
    </p>
    """, unsafe_allow_html=True)

    recipes = extract_recipes(st.session_state.recipe_result)

    if not recipes:
        st.warning("We couldn't identify individual recipes. Please generate recipes again.")
        st.markdown(st.session_state.recipe_result)
    else:
        for index, recipe in enumerate(recipes, start=1):
            display_recipe_card(recipe, index)

    st.success("Enjoy your recipes and help reduce food waste! 💚")

# =========================================
# FOOTER
# =========================================

st.divider()
st.markdown(
    "<center>🌱 AI Fridge | Smart Cooking for a Better Planet</center>",
    unsafe_allow_html=True
)
