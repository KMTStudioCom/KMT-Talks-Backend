import io
import random
import requests
from typing import List, Dict, Any
from PIL import Image, ImageDraw, ImageFont
from app.utils.logger import logger

og_banner_logger = logger.getChild("og_banner")

# Tailwind color pairs equivalent in Python
TAILWIND_COLOR_PAIRS = [
    {"name": "slate", "background_hex": "#475569", "text_hex": "#f8fafc"},
    {"name": "gray", "background_hex": "#4b5563", "text_hex": "#f9fafb"},
    {"name": "zinc", "background_hex": "#52525b", "text_hex": "#fafafa"},
    {"name": "neutral", "background_hex": "#525252", "text_hex": "#fafafa"},
    {"name": "stone", "background_hex": "#57534e", "text_hex": "#fafaf9"},
    {"name": "red", "background_hex": "#dc2626", "text_hex": "#fef2f2"},
    {"name": "orange", "background_hex": "#ea580c", "text_hex": "#fff7ed"},
    {"name": "amber", "background_hex": "#d97706", "text_hex": "#fffbeb"},
    {"name": "yellow", "background_hex": "#ca8a04", "text_hex": "#fefce8"},
    {"name": "lime", "background_hex": "#65a30d", "text_hex": "#f7fee7"},
    {"name": "green", "background_hex": "#16a34a", "text_hex": "#f0fdf4"},
    {"name": "emerald", "background_hex": "#059669", "text_hex": "#ecfdf5"},
    {"name": "teal", "background_hex": "#0d9488", "text_hex": "#f0fdfa"},
    {"name": "cyan", "background_hex": "#0891b2", "text_hex": "#ecfeff"},
    {"name": "sky", "background_hex": "#0284c7", "text_hex": "#f0f9ff"},
    {"name": "blue", "background_hex": "#2563eb", "text_hex": "#eff6ff"},
    {"name": "indigo", "background_hex": "#4f46e5", "text_hex": "#eef2ff"},
    {"name": "violet", "background_hex": "#7c3aed", "text_hex": "#f5f3ff"},
    {"name": "purple", "background_hex": "#9333ea", "text_hex": "#faf5ff"},
    {"name": "fuchsia", "background_hex": "#c026d3", "text_hex": "#fdf4ff"},
    {"name": "pink", "background_hex": "#db2777", "text_hex": "#fdf2f8"},
    {"name": "rose", "background_hex": "#e11d48", "text_hex": "#fff1f2"},
]

# Load font paths - using available Noto Sans TC fonts
FONT_PATHS = {
    "regular": "app/assets/fonts/NotoSansTC-Regular.ttf",
    "bold": "app/assets/fonts/NotoSansTC-Bold.ttf",
}

# Logo cache
_logo_image = None


def get_secure_random_index(max_exclusive: int) -> int:
    """
    Get a secure random index, similar to the TypeScript version.
    """
    if max_exclusive <= 1:
        return 0
    return random.randint(0, max_exclusive - 1)


def get_random_tailwind_color_pair() -> Dict[str, str]:
    """
    Get a random color pair from the Tailwind colors.
    """
    index = get_secure_random_index(len(TAILWIND_COLOR_PAIRS))
    return TAILWIND_COLOR_PAIRS[index]


def get_logo_image() -> Image.Image:
    """
    Download and cache the logo image.
    """
    global _logo_image
    if _logo_image is None:
        try:
            og_banner_logger.debug("Downloading logo from kmt.studio")
            response = requests.get("https://kmt.studio/flower.png", timeout=10)
            response.raise_for_status()
            _logo_image = Image.open(io.BytesIO(response.content)).convert("RGBA")
            og_banner_logger.debug("Logo downloaded and cached successfully")
        except Exception as e:
            og_banner_logger.error(f"Failed to download logo: {e}")
            # Create a simple placeholder logo
            _logo_image = Image.new("RGBA", (100, 100), (255, 255, 255, 128))
    return _logo_image


def load_font(font_path: str, size: int) -> ImageFont.FreeTypeFont:
    """
    Load a font or fallback to default.
    """
    try:
        font = ImageFont.truetype(font_path, size)
        og_banner_logger.debug(f"Loaded font {font_path} at size {size}")
        return font
    except IOError as e:
        og_banner_logger.warning(
            f"Font not found at {font_path}: {e}, using default font."
        )
        return ImageFont.load_default()


def hex_to_rgb(hex_color: str) -> tuple:
    """
    Convert hex color to RGB tuple.
    """
    hex_color = hex_color.lstrip("#")
    return tuple(int(hex_color[i : i + 2], 16) for i in (0, 2, 4))


def is_cjk_character(char: str) -> bool:
    """
    Check if a character is a CJK (Chinese, Japanese, Korean) character.
    """
    if not char:
        return False

    code = ord(char)
    # Unicode ranges for CJK characters
    cjk_ranges = [
        (0x4E00, 0x9FFF),  # CJK Unified Ideographs
        (0x3400, 0x4DBF),  # CJK Extension A
        (0x20000, 0x2A6DF),  # CJK Extension B
        (0x2A700, 0x2B73F),  # CJK Extension C
        (0x2B740, 0x2B81F),  # CJK Extension D
        (0x2B820, 0x2CEAF),  # CJK Extension E
        (0x2CEB0, 0x2EBEF),  # CJK Extension F
        (0x3040, 0x309F),  # Hiragana
        (0x30A0, 0x30FF),  # Katakana
        (0xAC00, 0xD7AF),  # Hangul Syllables
    ]

    return any(start <= code <= end for start, end in cjk_ranges)


def is_fullwidth_character(char: str) -> bool:
    """
    Check if a character is a fullwidth character (including fullwidth punctuation).
    """
    if not char:
        return False

    code = ord(char)
    # Unicode ranges for fullwidth characters
    fullwidth_ranges = [
        (0xFF01, 0xFF5E),  # Fullwidth ASCII variants (！～)
        (0xFF5F, 0xFF9F),  # Fullwidth punctuation and halfwidth katakana
        (0x3000, 0x303F),  # CJK Symbols and Punctuation (including fullwidth space)
        (0x3200, 0x32FF),  # Enclosed CJK Letters and Months
        (0x3300, 0x33FF),  # CJK Compatibility
        (0xFE30, 0xFE4F),  # CJK Compatibility Forms
        (0x2E80, 0x2EFF),  # CJK Radicals Supplement
        (0x31C0, 0x31EF),  # CJK Strokes
    ]

    return any(start <= code <= end for start, end in fullwidth_ranges)


def count_cjk_characters(text: str) -> int:
    """
    Count the number of CJK characters in a text.
    """
    return sum(1 for char in text if is_cjk_character(char))


def count_wide_characters(text: str) -> int:
    """
    Count the number of wide characters (CJK + fullwidth) in a text.
    Wide characters include CJK characters and fullwidth punctuation.
    """
    return sum(
        1 for char in text if is_cjk_character(char) or is_fullwidth_character(char)
    )


def wrap_text_by_cjk_count(
    text: str, max_cjk_per_line: int = 30, max_lines: int = 4
) -> List[str]:
    """
    Wrap text based on CJK character count per line.

    Args:
        text: Text to wrap
        max_cjk_per_line: Maximum CJK characters per line (default: 30)
        max_lines: Maximum number of lines allowed (default: 4)

    Returns:
        List of wrapped text lines
    """
    if not text:
        return []

    lines = []
    current_line = ""
    remaining_text = text

    # Process character by character for precise CJK control
    i = 0
    while i < len(text) and len(lines) < max_lines:
        char = text[i]
        test_line = current_line + char
        cjk_count = count_cjk_characters(test_line)

        # If we would exceed the CJK limit AND we have content on current line, start new line
        if cjk_count > max_cjk_per_line and current_line:
            lines.append(current_line.strip())
            current_line = char
            # Check if we've reached max lines
            if len(lines) >= max_lines:
                break
        else:
            current_line = test_line

        i += 1

    # Handle remaining content after processing
    remaining_chars = text[i:]
    if current_line.strip() and len(lines) < max_lines:
        # We have content and haven't reached max lines yet
        lines.append(current_line.strip())
        remaining_chars = text[i:]
    elif len(lines) >= max_lines:
        # We've reached max lines, need to handle truncation
        remaining_chars = current_line + text[i:]

    # If we have remaining content and we're at max lines, add ellipsis
    if remaining_chars.strip() and len(lines) == max_lines:
        # Need to add ellipsis to the last line, ensuring CJK count doesn't exceed limit
        last_line = lines[-1]
        last_line_cjk_count = count_cjk_characters(last_line)

        # If the last line already has exactly max_cjk_per_line CJK characters,
        # we need to remove some to make room for ellipsis indication
        if last_line_cjk_count >= max_cjk_per_line:
            # Remove characters from the end until we have space
            # We don't need to remove space for ellipsis since they're not CJK
            # but we should ensure we don't exceed the visual limit
            while (
                count_cjk_characters(last_line) >= max_cjk_per_line
                and len(last_line) > 1
            ):
                last_line = last_line[:-1]

        lines[-1] = last_line.strip() + "..."
    elif remaining_chars.strip() and len(lines) < max_lines:
        # We still have content but haven't reached max lines - this shouldn't happen
        # but let's handle it just in case
        lines.append(remaining_chars.strip())

    return lines


def wrap_text_by_wide_count(
    text: str, max_wide_per_line: int = 30, max_lines: int = 4
) -> List[str]:
    """
    Wrap text based on wide character count per line (including CJK and fullwidth characters).
    Improved to handle mixed CJK and Latin script properly.

    Args:
        text: Text to wrap
        max_wide_per_line: Maximum wide characters per line (default: 30)
        max_lines: Maximum number of lines allowed (default: 4)

    Returns:
        List of wrapped text lines
    """
    if not text:
        return []

    lines = []
    current_line = ""

    # Split text into tokens (words and individual CJK characters)
    tokens = []
    i = 0
    while i < len(text):
        char = text[i]
        if is_cjk_character(char) or is_fullwidth_character(char):
            # CJK or fullwidth character - add as individual token
            tokens.append(char)
            i += 1
        elif char.isspace():
            # Space - add to previous token if it exists, or skip
            if tokens and not tokens[-1].endswith(" "):
                tokens[-1] += char
            i += 1
        else:
            # Latin character - collect the whole word
            word = ""
            while i < len(text) and not (
                is_cjk_character(text[i]) or is_fullwidth_character(text[i])
            ):
                word += text[i]
                i += 1
            if word.strip():  # Only add non-empty words
                tokens.append(word)

    # Now process tokens to create lines
    for token in tokens:
        test_line = current_line + token
        wide_count = count_wide_characters(test_line)

        # If we would exceed the wide character limit AND we have content on current line, start new line
        if wide_count > max_wide_per_line and current_line.strip():
            lines.append(current_line.strip())
            current_line = token
            # Check if we've reached max lines
            if len(lines) >= max_lines:
                break
        else:
            current_line = test_line

    # Handle remaining content after processing
    if current_line.strip() and len(lines) < max_lines:
        lines.append(current_line.strip())
    elif len(lines) >= max_lines and current_line.strip():
        # We've reached max lines but still have content
        remaining_content = current_line.strip()
        if remaining_content:
            # Need to add ellipsis to the last line
            last_line = lines[-1] if lines else ""
            last_line_wide_count = count_wide_characters(last_line)

            # If the last line already has close to max wide characters, we need to make room
            if last_line_wide_count >= max_wide_per_line - 1:
                # Remove content from the end until we have space for ellipsis
                while (
                    count_wide_characters(last_line) >= max_wide_per_line - 1
                    and len(last_line) > 1
                ):
                    last_line = last_line[:-1]
                lines[-1] = last_line.strip() + "..."
            else:
                lines[-1] = last_line + "..."

    return lines


def wrap_text_smart(
    draw,
    text: str,
    font,
    max_width: int,
    max_lines: int = 3,
    use_wide_char_wrapping: bool = False,
    max_wide_per_line: int = 30,
) -> List[str]:
    """
    Smart text wrapping that handles overflow by reducing font size if needed.

    Args:
        draw: ImageDraw object for text measurement
        text: Text to wrap
        font: Font to use
        max_width: Maximum width for each line
        max_lines: Maximum number of lines allowed
        use_wide_char_wrapping: Whether to use wide character count-based wrapping
        max_wide_per_line: Maximum wide characters per line (when use_wide_char_wrapping=True)

    Returns:
        List of wrapped text lines
    """
    if not text:
        return []

    # If using wide character wrapping, prioritize that over pixel-based wrapping
    if use_wide_char_wrapping:
        # First try wide character wrapping
        wide_lines = wrap_text_by_wide_count(text, max_wide_per_line, max_lines)

        # Then verify each line fits within pixel width
        pixel_valid_lines = []
        for line in wide_lines:
            try:
                text_bbox = draw.textbbox((0, 0), line, font=font)
                line_width = text_bbox[2] - text_bbox[0]
                if line_width <= max_width:
                    pixel_valid_lines.append(line)
                else:
                    # If line doesn't fit in pixels, try to break it further
                    # Use word-based splitting within this line
                    words = line.split()
                    if len(words) > 1:
                        # Try to split by words while respecting wide character count
                        current_part = ""
                        for word in words:
                            test_part = (
                                current_part + (" " if current_part else "") + word
                            )
                            try:
                                test_bbox = draw.textbbox((0, 0), test_part, font=font)
                                test_width = test_bbox[2] - test_bbox[0]
                                if (
                                    test_width <= max_width
                                    and count_wide_characters(test_part)
                                    <= max_wide_per_line
                                ):
                                    current_part = test_part
                                else:
                                    if current_part:
                                        pixel_valid_lines.append(current_part)
                                        current_part = word
                                    else:
                                        # Single word too long, just add it
                                        pixel_valid_lines.append(word)
                                        current_part = ""
                            except Exception:
                                # Fallback: just add the part if wide count is ok
                                if (
                                    count_wide_characters(test_part)
                                    <= max_wide_per_line
                                ):
                                    current_part = test_part
                                else:
                                    if current_part:
                                        pixel_valid_lines.append(current_part)
                                        current_part = word
                                    else:
                                        pixel_valid_lines.append(word)
                                        current_part = ""

                        if current_part:
                            pixel_valid_lines.append(current_part)
                    else:
                        # Single word, just add it (might overflow but we tried)
                        pixel_valid_lines.append(line)
            except Exception:
                # Fallback: just add the line if wide count is ok
                if count_wide_characters(line) <= max_wide_per_line:
                    pixel_valid_lines.append(line)
                else:
                    # Try to break by wide characters
                    broken_lines = wrap_text_by_wide_count(line, max_wide_per_line, 2)
                    pixel_valid_lines.extend(broken_lines)

        # Ensure we don't exceed max_lines
        if len(pixel_valid_lines) > max_lines:
            pixel_valid_lines = pixel_valid_lines[:max_lines]
            # Add ellipsis to last line if needed
            if len(pixel_valid_lines) == max_lines and len(pixel_valid_lines) > 0:
                last_line = pixel_valid_lines[-1]
                for attempt in range(10):
                    test_line = last_line + "..."
                    try:
                        text_bbox = draw.textbbox((0, 0), test_line, font=font)
                        text_width = text_bbox[2] - text_bbox[0]
                    except Exception:
                        text_width = len(test_line) * (font.size * 0.5)

                    if text_width <= max_width:
                        pixel_valid_lines[-1] = test_line
                        break
                    else:
                        # Remove characters or words
                        words_in_line = last_line.split()
                        if len(words_in_line) > 1:
                            last_line = " ".join(words_in_line[:-1])
                        else:
                            if len(last_line) > 3:
                                last_line = last_line[:-1]
                            else:
                                pixel_valid_lines[-1] = "..."
                                break

        return pixel_valid_lines

    # Original pixel-based wrapping logic
    # First, check if the entire text fits on one line
    try:
        text_bbox = draw.textbbox((0, 0), text, font=font)
        text_width = text_bbox[2] - text_bbox[0]
        if text_width <= max_width:
            return [text]
    except Exception:
        pass

    # Try word-based wrapping first
    words = text.split()
    lines = []
    current_line = ""

    for word in words:
        test_line = current_line + (" " if current_line else "") + word

        try:
            text_bbox = draw.textbbox((0, 0), test_line, font=font)
            text_width = text_bbox[2] - text_bbox[0]
        except Exception:
            # Better fallback estimation based on font size
            text_width = len(test_line) * (font.size * 0.5)

        if text_width <= max_width:
            current_line = test_line
        else:
            if current_line:
                lines.append(current_line)
                current_line = word

                # Check if this single word is too long for a line
                try:
                    word_bbox = draw.textbbox((0, 0), word, font=font)
                    word_width = word_bbox[2] - word_bbox[0]
                    if word_width > max_width:
                        # Word is too long, need to break it
                        lines.append(word)
                        current_line = ""
                        continue
                except Exception:
                    pass
            else:
                # First word is too long, need to handle this
                lines.append(word)
                current_line = ""

    if current_line:
        lines.append(current_line)

    # If we have too many lines, truncate and add ellipsis
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        if len(lines) == max_lines and len(lines) > 0:
            # Add ellipsis to last line
            last_line = lines[-1]
            # Try to fit ellipsis by removing words/characters
            for attempt in range(10):  # Max 10 attempts
                test_line = last_line + "..."
                try:
                    text_bbox = draw.textbbox((0, 0), test_line, font=font)
                    text_width = text_bbox[2] - text_bbox[0]
                except Exception:
                    text_width = len(test_line) * (font.size * 0.5)

                if text_width <= max_width:
                    lines[-1] = test_line
                    break
                else:
                    # Remove last word or characters
                    words_in_line = last_line.split()
                    if len(words_in_line) > 1:
                        last_line = " ".join(words_in_line[:-1])
                    else:
                        # Single word, truncate characters
                        if len(last_line) > 3:
                            last_line = last_line[:-1]
                        else:
                            lines[-1] = "..."
                            break

    return lines


def get_optimal_font_size(
    draw,
    text: str,
    font_path: str,
    max_width: int,
    max_height: int,
    initial_size: int = 72,
    min_size: int = 24,
    max_lines: int = 3,
    use_wide_char_wrapping: bool = False,
    max_wide_per_line: int = 30,
) -> tuple:
    """
    Find the optimal font size that fits the text within the given constraints.

    Returns:
        tuple: (font, wrapped_lines)
    """
    current_size = initial_size

    while current_size >= min_size:
        try:
            test_font = load_font(font_path, current_size)
            wrapped_lines = wrap_text_smart(
                draw,
                text,
                test_font,
                max_width,
                max_lines,
                use_wide_char_wrapping=use_wide_char_wrapping,
                max_wide_per_line=max_wide_per_line,
            )

            # Calculate total height needed
            line_height = int(current_size * 1.2)  # 20% line spacing
            total_height = len(wrapped_lines) * line_height

            # Check if it fits within constraints
            if total_height <= max_height and len(wrapped_lines) <= max_lines:
                # Additional check: verify no line is too wide
                all_lines_fit = True
                for line in wrapped_lines:
                    try:
                        text_bbox = draw.textbbox((0, 0), line, font=test_font)
                        line_width = text_bbox[2] - text_bbox[0]
                        if line_width > max_width:
                            all_lines_fit = False
                            break
                    except Exception:
                        # Fallback check
                        estimated_width = len(line) * (current_size * 0.5)
                        if estimated_width > max_width:
                            all_lines_fit = False
                            break

                if all_lines_fit:
                    og_banner_logger.debug(
                        f"Optimal font size found: {current_size}px for {len(wrapped_lines)} lines"
                    )
                    return test_font, wrapped_lines

        except Exception as e:
            og_banner_logger.warning(f"Failed to test font size {current_size}: {e}")

        # Reduce font size and try again
        current_size -= 6  # Larger step to find solution faster

    # Fallback: force fit at minimum size with aggressive truncation
    try:
        fallback_font = load_font(font_path, min_size)

        # For fallback, be more aggressive about wrapping
        fallback_lines = wrap_text_smart(
            draw,
            text,
            fallback_font,
            max_width,
            max_lines,
            use_wide_char_wrapping=use_wide_char_wrapping,
            max_wide_per_line=max_wide_per_line,
        )

        # If still too many lines, truncate more aggressively
        if len(fallback_lines) > max_lines:
            fallback_lines = fallback_lines[:max_lines]
            if len(fallback_lines) > 0:
                # Force add ellipsis to last line
                last_line = fallback_lines[-1]
                # Aggressive truncation if needed
                while True:
                    test_line = last_line + "..."
                    try:
                        text_bbox = draw.textbbox((0, 0), test_line, font=fallback_font)
                        line_width = text_bbox[2] - text_bbox[0]
                    except Exception:
                        line_width = len(test_line) * (min_size * 0.5)

                    if line_width <= max_width or len(last_line) <= 3:
                        fallback_lines[-1] = test_line if len(last_line) > 3 else "..."
                        break

                    # Remove more characters
                    words = last_line.split()
                    if len(words) > 1:
                        last_line = " ".join(words[:-1])
                    else:
                        if len(last_line) > 5:
                            last_line = last_line[:-2]
                        else:
                            last_line = last_line[:-1]

                    if not last_line:
                        fallback_lines[-1] = "..."
                        break

        og_banner_logger.warning(
            f"Using fallback font size: {min_size}px with {len(fallback_lines)} lines"
        )
        return fallback_font, fallback_lines

    except Exception as e:
        og_banner_logger.error(f"Failed to create fallback font: {e}")
        # Last resort
        emergency_font = load_font(font_path, min_size)
        return emergency_font, [text[:20] + "..." if len(text) > 20 else text]


def create_og_banner(
    title: str,
    subtitle: str = None,
    description: str = None,
    width: int = 1200,
    height: int = 630,
) -> io.BytesIO:
    """
    Create an OG-style banner similar to the TypeScript implementation.

    Args:
        title: Main title text
        subtitle: Optional subtitle text
        description: Optional description text (appears under subtitle)
        width: Image width (default: 1200)
        height: Image height (default: 630)

    Returns:
        BytesIO stream containing the PNG image
    """
    # Get random color pair
    color_pair = get_random_tailwind_color_pair()
    background_color = hex_to_rgb(color_pair["background_hex"])
    text_color = hex_to_rgb(color_pair["text_hex"])

    og_banner_logger.debug(f"Using color pair: {color_pair['name']}")
    og_banner_logger.debug(f"Background: {background_color}, Text: {text_color}")

    # Create canvas
    canvas = Image.new("RGB", (width, height), background_color)
    draw = ImageDraw.Draw(canvas)

    # Load fonts
    title_font = load_font(FONT_PATHS["bold"], 72)
    subtitle_font = load_font(FONT_PATHS["regular"], 36)
    description_font = load_font(
        FONT_PATHS["regular"], 28
    )  # Smaller font for description

    # Set padding similar to the original (50px 150px)
    padding_y = 50
    padding_x = 150
    content_width = width - (2 * padding_x)
    content_height = height - (2 * padding_y)

    og_banner_logger.debug(
        f"Content area: {content_width}x{content_height} with padding {padding_x},{padding_y}"
    )

    # Add logo as background overlay
    try:
        logo = get_logo_image()
        # Resize logo to match the original size (500px height)
        logo_height = 500
        aspect_ratio = logo.width / logo.height
        logo_width = int(logo_height * aspect_ratio)
        logo_resized = logo.resize((logo_width, logo_height), Image.Resampling.LANCZOS)

        # Position: bottom: -100px, right: -25px (converted to absolute positioning)
        logo_x = width - logo_width + 25  # right: -25px
        logo_y = height - logo_height + 100  # bottom: -100px

        og_banner_logger.debug(
            f"Logo positioned at ({logo_x}, {logo_y}), size {logo_width}x{logo_height}"
        )

        # Apply opacity (0.125), invert, and brightness effects
        # Create a copy for manipulation
        logo_overlay = logo_resized.copy()

        # Ensure it's in RGBA format to preserve transparency
        if logo_overlay.mode != "RGBA":
            logo_overlay = logo_overlay.convert("RGBA")

        # Split into color channels and alpha
        r, g, b, alpha = logo_overlay.split()

        # Apply invert effect to RGB channels only (preserve alpha)
        r = Image.eval(r, lambda x: 255 - x)
        g = Image.eval(g, lambda x: 255 - x)
        b = Image.eval(b, lambda x: 255 - x)

        # Apply brightness (1.5) to RGB channels
        r = Image.eval(r, lambda x: min(255, int(x * 1.5)))
        g = Image.eval(g, lambda x: min(255, int(x * 1.5)))
        b = Image.eval(b, lambda x: min(255, int(x * 1.5)))

        # Apply low opacity (0.125) to alpha channel
        alpha = Image.eval(alpha, lambda x: int(x * 0.125))

        # Recombine channels
        logo_overlay = Image.merge("RGBA", (r, g, b, alpha))

        # First draw text, then add logo overlay
        # This way text won't be covered by logo processing artifacts

    except Exception as e:
        og_banner_logger.error(f"Failed to prepare logo overlay: {e}")
        logo_overlay = None
        logo_x = logo_y = 0

    # Calculate text positioning (centered vertically in content area)
    y_start = padding_y

    # Enhanced text processing with dynamic sizing and full display guarantee
    title_lines = []
    subtitle_lines = []
    description_lines = []
    actual_title_font = title_font

    # Calculate space needed for each text element
    subtitle_space = 50 if subtitle else 0  # Estimate for subtitle
    description_space = 35 if description else 0  # Estimate for description
    gaps_space = 0
    if title and subtitle:
        gaps_space += 14  # Gap between title and subtitle
    if subtitle and description:
        gaps_space += 10  # Gap between subtitle and description
    elif title and description and not subtitle:
        gaps_space += 14  # Gap between title and description if no subtitle

    reserved_space = subtitle_space + description_space + gaps_space
    available_title_height = content_height - reserved_space

    # Process title with aggressive font size reduction to ensure full display
    if title:
        og_banner_logger.debug(f"Processing title: '{title}' (length: {len(title)})")
        og_banner_logger.debug(
            f"Title CJK character count: {count_cjk_characters(title)}"
        )
        og_banner_logger.debug(
            f"Title wide character count: {count_wide_characters(title)}"
        )

        # For very long titles, start with a smaller font size
        initial_title_size = 72
        if len(title) > 30:
            initial_title_size = 60
        if len(title) > 50:
            initial_title_size = 48
        if len(title) > 80:
            initial_title_size = 36

        # Get optimal font size with wide character wrapping
        actual_title_font, title_lines = get_optimal_font_size(
            draw,
            title,
            FONT_PATHS["bold"],
            content_width,
            available_title_height,
            initial_size=initial_title_size,
            min_size=20,
            max_lines=4,
            use_wide_char_wrapping=True,
            max_wide_per_line=30,
        )

        # If still doesn't fit, force smaller font
        while len(title_lines) > 4 or (
            title_lines
            and not all(
                draw.textbbox((0, 0), line, font=actual_title_font)[2]
                - draw.textbbox((0, 0), line, font=actual_title_font)[0]
                <= content_width
                for line in title_lines
            )
        ):
            current_size = actual_title_font.size - 4
            if current_size < 16:
                break
            actual_title_font = load_font(FONT_PATHS["bold"], current_size)
            title_lines = wrap_text_smart(
                draw,
                title,
                actual_title_font,
                content_width,
                max_lines=4,
                use_wide_char_wrapping=True,
                max_wide_per_line=30,
            )

        og_banner_logger.debug(
            f"Title final: {len(title_lines)} lines at {actual_title_font.size}px: {title_lines}"
        )
        og_banner_logger.debug(
            f"Title line CJK counts: {[count_cjk_characters(line) for line in title_lines]}"
        )
        og_banner_logger.debug(
            f"Title line wide counts: {[count_wide_characters(line) for line in title_lines]}"
        )

    # Process subtitle
    if subtitle:
        og_banner_logger.debug(f"Processing subtitle: '{subtitle}'")
        subtitle_lines = wrap_text_smart(
            draw, subtitle, subtitle_font, content_width, max_lines=2
        )

        # If subtitle is too long, try smaller font
        if len(subtitle_lines) > 2:
            smaller_subtitle_font = load_font(FONT_PATHS["regular"], 30)
            subtitle_lines = wrap_text_smart(
                draw, subtitle, smaller_subtitle_font, content_width, max_lines=2
            )
            if len(subtitle_lines) <= 2:
                subtitle_font = smaller_subtitle_font
            else:
                subtitle_lines = subtitle_lines[:2]  # Force truncate as last resort

        og_banner_logger.debug(
            f"Subtitle final: {len(subtitle_lines)} lines: {subtitle_lines}"
        )

    # Process description
    if description:
        og_banner_logger.debug(f"Processing description: '{description}'")
        og_banner_logger.debug(
            f"Description CJK character count: {count_cjk_characters(description)}"
        )
        og_banner_logger.debug(
            f"Description wide character count: {count_wide_characters(description)}"
        )

        # Use smart wrapping for description that handles both wide characters and regular text
        # This ensures proper line breaking for all languages including English
        # Reduced max lines to 3 and slightly reduced max_wide_per_line for better layout
        description_lines = wrap_text_smart(
            draw,
            description,
            description_font,
            content_width,
            max_lines=3,
            use_wide_char_wrapping=True,
            max_wide_per_line=28,
        )

        og_banner_logger.debug(
            f"Description final: {len(description_lines)} lines: {description_lines}"
        )
        og_banner_logger.debug(
            f"Description line CJK counts: {[count_cjk_characters(line) for line in description_lines]}"
        )
        og_banner_logger.debug(
            f"Description line wide counts: {[count_wide_characters(line) for line in description_lines]}"
        )

    # Calculate actual text heights and positioning
    title_line_height = int(actual_title_font.size * 1.2) if title_lines else 0
    subtitle_line_height = int(subtitle_font.size * 1.2) if subtitle_lines else 0
    description_line_height = (
        int(description_font.size * 1.2) if description_lines else 0
    )

    total_title_height = len(title_lines) * title_line_height
    total_subtitle_height = len(subtitle_lines) * subtitle_line_height
    total_description_height = len(description_lines) * description_line_height

    # Calculate gaps
    actual_gaps = 0
    if title_lines and subtitle_lines:
        actual_gaps += 14
    if subtitle_lines and description_lines:
        actual_gaps += 10
    elif title_lines and description_lines and not subtitle_lines:
        actual_gaps += 14

    total_text_height = (
        total_title_height
        + total_subtitle_height
        + total_description_height
        + actual_gaps
    )

    # Center vertically
    y_offset = y_start + (content_height - total_text_height) // 2

    og_banner_logger.debug(
        f"Text positioning: y_offset={y_offset}, total_height={total_text_height}"
    )
    og_banner_logger.debug(
        f"Title: {len(title_lines)} lines at {title_line_height}px each"
    )
    og_banner_logger.debug(
        f"Subtitle: {len(subtitle_lines)} lines at {subtitle_line_height}px each"
    )
    og_banner_logger.debug(
        f"Description: {len(description_lines)} lines at {description_line_height}px each"
    )

    # Draw all text elements
    current_y = y_offset

    # Draw title lines
    for i, line in enumerate(title_lines):
        og_banner_logger.debug(
            f"Drawing title line {i+1} at ({padding_x}, {current_y}): '{line}'"
        )
        # Add character spacing for title text to improve readability
        draw.text(
            (padding_x, current_y),
            line,
            fill=text_color,
            font=actual_title_font,
            spacing=1,
        )
        current_y += title_line_height

    # Draw subtitle lines
    if subtitle_lines:
        current_y += 14  # Gap between title and subtitle
        for i, line in enumerate(subtitle_lines):
            og_banner_logger.debug(
                f"Drawing subtitle line {i+1} at ({padding_x}, {current_y}): '{line}'"
            )
            # Add character spacing for subtitle text to improve readability
            draw.text(
                (padding_x, current_y),
                line,
                fill=text_color,
                font=subtitle_font,
                spacing=1,
            )
            current_y += subtitle_line_height

    # Draw description lines
    if description_lines:
        if subtitle_lines:
            current_y += 10  # Gap between subtitle and description
        else:
            current_y += 14  # Gap between title and description (if no subtitle)

        for i, line in enumerate(description_lines):
            og_banner_logger.debug(
                f"Drawing description line {i+1} at ({padding_x}, {current_y}): '{line}'"
            )
            # Add character spacing for description text to improve readability
            draw.text(
                (padding_x, current_y),
                line,
                fill=text_color,
                font=description_font,
                spacing=3,
            )
            current_y += description_line_height

    # Apply logo overlay after text is drawn
    try:
        if "logo_overlay" in locals() and logo_overlay is not None:
            # Paste onto canvas
            canvas_rgba = canvas.convert("RGBA")
            canvas_rgba.paste(logo_overlay, (logo_x, logo_y), logo_overlay)
            canvas = canvas_rgba.convert("RGB")
            og_banner_logger.debug("Logo overlay applied successfully after text")
    except Exception as e:
        og_banner_logger.error(f"Failed to apply logo overlay after text: {e}")

    # Save to BytesIO
    img_byte_arr = io.BytesIO()
    canvas.save(img_byte_arr, format="PNG")
    img_byte_arr.seek(0)

    og_banner_logger.debug(
        f"Banner completed, final size: {len(img_byte_arr.getvalue())} bytes"
    )

    return img_byte_arr


def generate_course_og_banner(
    course_name: str, tutors: List[str] = None, description: str = None
) -> io.BytesIO:
    """
    Generate an OG-style banner for a course.

    Args:
        course_name: The name of the course
        tutors: Optional list of tutor names

    Returns:
        BytesIO stream containing the PNG image
    """
    subtitle = None
    if tutors:
        tutor_names = ", ".join(tutors)
        subtitle = f"{tutor_names}"

    return create_og_banner(course_name, subtitle, description)
