import io
from typing import List
from PIL import Image, ImageDraw, ImageFont
from app.utils.logger import logger
from textwrap import wrap

banner_logger = logger.getChild("banner")

FONT_PATH = "app/assets/fonts/NotoSansTC-Black.ttf"


def generate_banner_image(
    text_lines: List[str], output_format: str = "PNG"
) -> io.BytesIO:
    """
    Generates a visually appealing banner image with a professional layout and styling.
    """
    WIDTH, HEIGHT = 1200, 630
    BACKGROUND_COLOR = "#1a1a1a"

    # Create a new image with a dark background
    canvas = Image.new("RGB", (WIDTH, HEIGHT), BACKGROUND_COLOR)
    draw = ImageDraw.Draw(canvas)

    # Load font
    try:
        title_font_size = 80
        tutor_font_size = 40
        title_font = ImageFont.truetype(FONT_PATH, title_font_size)
        tutor_font = ImageFont.truetype(FONT_PATH, tutor_font_size)
    except IOError:
        banner_logger.warning(f"Font not found at {FONT_PATH}, using default font.")
        title_font = ImageFont.load_default()
        tutor_font = ImageFont.load_default()

    # Text Colors
    TITLE_COLOR = "#FFFFFF"
    TUTOR_COLOR = "#cccccc"
    ACCENT_COLOR = "#ffc107"  # A nice gold/yellow accent

    # --- Text Placement ---
    margin = 80
    x = margin
    y = HEIGHT / 2  # Start vertical centering

    # Course Title
    if text_lines:
        course_title = text_lines[0]
        # Wrap title text if it's too long
        max_width = WIDTH - (2 * margin)

        # Estimate character width and max characters per line
        # This is an approximation and might need tuning
        try:
            char_width = title_font.getbbox("A")[2] / 1.5
            max_chars = int(max_width / char_width)
        except Exception:
            max_chars = 30  # Fallback

        wrapped_lines = wrap(course_title, width=max_chars if max_chars > 0 else 1)

        # Calculate total text height to vertically center the block
        total_text_height = 0
        line_spacing = 20
        tutor_line_spacing = 40

        title_height = len(wrapped_lines) * (title_font_size + line_spacing)
        total_text_height += title_height

        if len(text_lines) > 1:
            tutor_text = text_lines[1]
            tutor_height = tutor_font_size
            total_text_height += tutor_height + tutor_line_spacing

        y = (HEIGHT - total_text_height) / 2

        # Draw wrapped title lines
        for line in wrapped_lines:
            draw.text((x, y), line, font=title_font, fill=TITLE_COLOR)
            y += title_font_size + line_spacing

        # Accent line below title
        y += line_spacing
        draw.line([(x, y), (x + 200, y)], fill=ACCENT_COLOR, width=5)
        y += tutor_line_spacing

        # Tutor info
        if len(text_lines) > 1:
            tutor_text = text_lines[1]
            draw.text((x, y), tutor_text, font=tutor_font, fill=TUTOR_COLOR)

    # --- Decorative Elements ---
    # Adding some subtle geometric shapes for visual interest
    # A transparent circle on the right
    circle_center = (WIDTH - 200, HEIGHT / 2)
    circle_radius = 150
    circle_color = (255, 193, 7, 20)  # Very transparent accent color

    # Create a new transparent layer for the circle
    overlay = Image.new("RGBA", (WIDTH, HEIGHT), (255, 255, 255, 0))
    overlay_draw = ImageDraw.Draw(overlay)

    # Bounding box for the circle
    c_x, c_y = circle_center
    r = circle_radius
    overlay_draw.ellipse([(c_x - r, c_y - r), (c_x + r, c_y + r)], fill=circle_color)

    # Composite the overlay onto the main canvas
    canvas = Image.alpha_composite(canvas.convert("RGBA"), overlay).convert("RGB")

    # Save image to a bytes buffer
    img_byte_arr = io.BytesIO()
    canvas.save(img_byte_arr, format=output_format)
    img_byte_arr.seek(0)

    return img_byte_arr
